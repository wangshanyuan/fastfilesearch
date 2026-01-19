import sys
import os
import time
import subprocess
from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLineEdit, 
    QFrame, QSizeGrip, QHBoxLayout, QLabel, 
    QGraphicsDropShadowEffect, QTreeWidgetItem
)
from PyQt5.QtCore import Qt, QTimer, QThread, pyqtSignal, QEvent
from PyQt5.QtGui import QColor

# 导入自定义模块
from window_behavior import FramelessWindowMixin
from ui_widgets import SearchResultWidget, SearchResultItem
from search_manager import SearchManager
from global_hotkey import GlobalHotKey
from status_bar import StatusBar

class SearchWorker(QThread):
    """异步搜索线程：负责扫描文件系统"""
    res_signal = pyqtSignal(list)

    def __init__(self, paths, mgr):
        super().__init__()
        self.paths = paths
        self.mgr = mgr
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        for p in self.paths:
            if self._stop: break
            for root, dirs, files in os.walk(p):
                if self._stop: break
                batch = []
                for f in files:
                    if self.mgr.is_match(f):
                        fp = os.path.join(root, f)
                        try:
                            st = os.stat(fp)
                            batch.append({
                                "name": f, 
                                "path": fp, 
                                "mtime": st.st_mtime, 
                                "size": st.st_size
                            })
                        except:
                            continue
                if batch:
                    self.res_signal.emit(batch)

class SearchApp(QWidget, FramelessWindowMixin):
    def __init__(self):
        super().__init__()
        
        # 1. 窗口基础属性
        self.setMinimumSize(500, 400)
        self.resize(850, 520)
        # Tool 窗口不在 Dock 显示，Frameless 无边框，StaysOnTop 置顶
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        # 2. 初始化功能逻辑
        self._init_window_behavior()  # 八向缩放
        self.mgr = SearchManager()    # 高级搜索匹配
        self.worker = None
        self.paths = [
            os.path.expanduser("~/Documents"), 
            os.path.expanduser("~/Downloads"), 
            os.path.expanduser("~/Desktop")
        ]
        
        # 3. 构建界面
        self._setup_ui()
        
        # 4. 初始化全局热键 (Option + Space)
        self._init_hotkey()

        # 5. 搜索防抖
        self.search_timer = QTimer()
        self.search_timer.setSingleShot(True)
        self.search_timer.timeout.connect(self._start_search)

    def _init_hotkey(self):
        try:
            self.hotkey_thread = GlobalHotKey("option+space", self.toggle_window)
            self.hotkey_thread.start()
        except Exception as e:
            print(f"热键初始化失败: {e}")

    def toggle_window(self):
        """显示或隐藏窗口"""
        if self.isVisible() and self.isActiveWindow():
            self.hide()
        else:
            self.show()
            self.raise_()
            self.activateWindow()
            self.input.setFocus()
            self.input.selectAll()

    def _setup_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(15, 15, 15, 15)
        
        # 外层圆角容器
        self.container = QFrame()
        self.container.setStyleSheet("QFrame { background: white; border-radius: 12px; border: 1px solid #d0d0d0; }")
        
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(35)
        shadow.setColor(QColor(0, 0, 0, 70))
        shadow.setYOffset(8)
        self.container.setGraphicsEffect(shadow)
        main_layout.addWidget(self.container)
        
        v = QVBoxLayout(self.container)
        
        # 搜索输入框
        self.input = QLineEdit()
        self.input.setPlaceholderText("搜索文件名...")
        self.input.setStyleSheet("QLineEdit { font-size: 20px; border: none; padding: 12px; background: transparent; }")
        self.input.textChanged.connect(lambda: self.search_timer.start(300))
        self.input.installEventFilter(self) # 拦截 Cmd+C
        v.addWidget(self.input)
        
        # 搜索结果列表
        self.results = SearchResultWidget()
        self.results.open_signal.connect(lambda p: subprocess.run(["open", p]))
        self.results.finder_signal.connect(lambda p: subprocess.run(["open", "-R", p]))
        v.addWidget(self.results)
        
        # 底部栏
        b = QHBoxLayout()
        self.status_label = QLabel("Option + Space 呼出")
        self.status_label.setStyleSheet("color: #999; font-size: 11px; padding-left: 10px; border: none;")
        b.addWidget(self.status_label)
        b.addStretch()
        
        # 缩放手柄
        self.grip = QSizeGrip(self.container)
        b.addWidget(self.grip)
        v.addLayout(b)

    def _start_search(self):
        query = self.input.text().strip()
        if self.worker: self.worker.stop()
        
        self.results.clear()
        if not query: 
            self.status_label.setText("Ready")
            return
        
        # ✅ 关键点 1：开启自动排序
        self.results.setSortingEnabled(True)
        # ✅ 关键点 2：指定按第 2 列（修改时间）降序
        self.results.sortItems(2, Qt.DescendingOrder)
        
        self.status_label.setText(f"Searching for: {query}...")
        
        self.mgr.set_query(query)
        self.worker = SearchWorker(self.paths, self.mgr)
        self.worker.res_signal.connect(self._add_res_batch)
        self.worker.start()

    def _add_res_batch(self, items):
        for i in items:
            sz = self._fmt_size(i['size'])
            tm = time.strftime("%Y-%m-%d", time.localtime(i['mtime']))
            pd = os.path.dirname(i['path']).replace(os.path.expanduser("~"), "~")
            item = SearchResultItem(i['name'], sz, tm, pd, i['path'], i['mtime'])
            self.results.addTopLevelItem(item)

    def _fmt_size(self, s):
        for u in ['B','K','M','G']:
            if s < 1024: return f"{s:.0f}{u}"
            s /= 1024
        return f"{s:.1f}T"

    def eventFilter(self, obj, event):
        if obj == self.input and event.type() == QEvent.KeyPress:
            key = event.key()
            mods = event.modifiers()
            is_cmd = mods & Qt.MetaModifier
            
            # 1. 处理复制 (Cmd+C)
            if key == Qt.Key_C and is_cmd:
                if self.results.selectedItems():
                    self.results._copy_batch_to_clipboard()
                    self.status_label.setText(f"已复制 {len(self.results.selectedItems())} 个文件")
                    return True
            
            # 2. 处理删除 (Cmd+Backspace)
            if key == Qt.Key_Backspace and is_cmd:
                if self.results.selectedItems():
                    self.results._trash_batch()
                    return True
            
            # 3. 处理方向键下移
            if key == Qt.Key_Down:
                self.results.setFocus()
                if self.results.topLevelItemCount() > 0 and not self.results.selectedItems():
                    self.results.setCurrentItem(self.results.topLevelItem(0))
                return True
                
        return super().eventFilter(obj, event)

    def changeEvent(self, event):
        """窗口失去焦点自动隐藏"""
        if event.type() == QEvent.ActivationChange and not self.isActiveWindow():
            self.hide()
        super().changeEvent(event)

    def trigger_rebuild(self):
        """响应状态栏点击"""
        self.status_label.setText("正在扫描...")
        self._start_search()

# ================= 入口程序 =================
def main():
    app = QApplication(sys.argv)
    
    # 核心：确保隐藏窗口时不退出 App
    app.setQuitOnLastWindowClosed(False)
    
    if sys.platform == 'darwin':
        # 解决 macOS 快捷键冲突
        app.setAttribute(Qt.AA_DontUseNativeMenuBar)

    # 1. 启动搜索主窗口
    window = SearchApp()
    window.hide()

    # 2. 启动原生状态栏并建立信号连接
    # 必须持有 status_bar_manager 的引用防止被垃圾回收
    status_bar_manager = StatusBar()
    status_bar_manager.show_window.connect(window.toggle_window)
    status_bar_manager.rebuild_index.connect(window.trigger_rebuild)
    status_bar_manager.quit_app.connect(app.quit)

    sys.exit(app.exec_())

if __name__ == "__main__":
    main()