import sys
import os
import fnmatch
import time
import subprocess
import warnings
from datetime import datetime
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                            QHBoxLayout, QLineEdit, QLabel, QPushButton, 
                            QFileDialog, QProgressBar, QComboBox, QHeaderView, 
                            QTreeWidget, QTreeWidgetItem)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QMutex, QWaitCondition, QUrl, QTimer, QObject
from PyQt5.QtGui import QIcon, QFont, QDesktopServices, QBrush, QColor

# 引入全局快捷键库（改用 pynput，兼容性更强）
try:
    from pynput.keyboard import GlobalHotKeys, Key
except ImportError:
    print("⚠️  缺少 pynput 库，正在自动安装...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pynput"])
    from pynput.keyboard import GlobalHotKeys, Key

# 抑制冗余警告
warnings.filterwarnings("ignore", category=UserWarning, module="PyQt5")

# 系统级搜索工具
SYSTEM_SEARCH_TOOL = {
    "darwin": "/usr/bin/mdfind",
    "linux": "/usr/bin/find",
    "win32": "where.exe"
}

# 排除目录
EXCLUDED_DIRS = {
    ".git", ".svn", ".venv", "env", "__pycache__",
    "node_modules", "Library", "System", "bin", "sbin",
    ".Trash", ".cache", ".config", ".local", ".ssh",
    "Downloads", "Movies", "Music", "Pictures",
    "Virtual Machines", "ISO", "备份", "Archive"
}

# 支持的文件类型（用于筛选）
SUPPORTED_TYPES = {
    "全部类型": "",
    "文本文件": ".txt,.md,.rtf",
    "文档文件": ".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx",
    "代码文件": ".py,.java,.cpp,.html,.css,.js,.json,.xml",
    "图片文件": ".jpg,.jpeg,.png,.gif",
    "压缩包": ".zip,.tar,.gz,.rar",
    "视频文件": ".mp4,.mov,.avi,.mkv",
    "音频文件": ".mp3,.wav,.flac"
}

# 日期筛选选项
DATE_OPTIONS = {
    "全部日期": 0,
    "最近7天": 7*24*3600,
    "最近30天": 30*24*3600,
    "今年以内": int(time.mktime(datetime(datetime.now().year, 1, 1).timetuple())),
    "去年及以前": -1
}

class SearchManager:
    """管理搜索阶段、结果缓存和筛选状态"""
    def __init__(self):
        self.search_phases = [3, 5, 10, 20]  # 阶梯深度
        self.current_phase = 0
        self.total_phases = len(self.search_phases)
        self.results = []  # 原始结果（所有阶段合并）
        self.filtered_results = []  # 筛选后结果
        self.mutex = QMutex()
        self.condition = QWaitCondition()
        # 筛选状态
        self.current_type = "全部类型"
        self.current_date = "全部日期"
    
    def add_result(self, path, is_filename, size_str, mtime_str, file_type, mtime_ts, size_bytes, ext):
        """线程安全添加结果"""
        self.mutex.lock()
        if path not in [r[0] for r in self.results]:
            self.results.append((path, is_filename, size_str, mtime_str, file_type, mtime_ts, size_bytes, ext))
        self.condition.wakeAll()
        self.mutex.unlock()
    
    def update_filter(self, file_type, date_type):
        """更新筛选条件并重新计算筛选结果"""
        self.mutex.lock()
        self.current_type = file_type
        self.current_date = date_type
        self.filtered_results = self._filter_results()
        self.mutex.unlock()
        return self.filtered_results
    
    def _filter_results(self):
        """根据当前筛选条件过滤结果"""
        target_exts = SUPPORTED_TYPES[self.current_type].split(',') if self.current_type != "全部类型" else []
        date_param = DATE_OPTIONS[self.current_date]
        current_ts = time.time()
        
        filtered = []
        for item in self.results:
            path, is_filename, size_str, mtime_str, file_type, mtime_ts, size_bytes, ext = item
            # 类型筛选
            if target_exts and ext not in target_exts:
                continue
            # 日期筛选
            if date_param == 0:
                filtered.append(item)
            elif date_param == -1:  # 去年及以前
                if mtime_ts < DATE_OPTIONS["今年以内"]:
                    filtered.append(item)
            else:  # 最近N天或今年以内
                if mtime_ts >= current_ts - date_param:
                    filtered.append(item)
        # 始终按修改时间倒序排序
        return sorted(filtered, key=lambda x: x[5], reverse=True)
    
    def get_filtered_results(self):
        """获取当前筛选后的结果"""
        self.mutex.lock()
        res = self.filtered_results.copy()
        self.mutex.unlock()
        return res
    
    def clear(self):
        """清空结果和筛选状态"""
        self.mutex.lock()
        self.results = []
        self.filtered_results = []
        self.current_phase = 0
        self.current_type = "全部类型"
        self.current_date = "全部日期"
        self.condition.wakeAll()
        self.mutex.unlock()

class SearchThread(QThread):
    progress_updated = pyqtSignal(int)
    phase_completed = pyqtSignal(int)
    
    def __init__(self, query, scope_paths, search_manager):
        super().__init__()
        self.query = query.strip().lower()
        self.scope_paths = scope_paths
        self.search_manager = search_manager
        self.running = True
        self.system_tool = SYSTEM_SEARCH_TOOL.get(sys.platform, None)
        self.use_system_tool = self.system_tool and os.path.exists(self.system_tool)
    
    def run(self):
        try:
            for phase in range(self.search_manager.total_phases):
                if not self.running:
                    break
                max_depth = self.search_manager.search_phases[phase]
                filename_matches = set()
                content_matches = set()
                
                # 系统工具搜索（优先）
                if self.use_system_tool:
                    self._system_search(filename_matches, max_depth)
                
                # 遍历搜索（补充）
                self._walk_search(filename_matches, max_depth)
                
                # 内容搜索（阶段1后执行）
                if phase > 0:
                    self._content_search(content_matches, filename_matches, max_depth)
                
                # 合并结果
                all_paths = filename_matches.union(content_matches)
                self._add_file_info(all_paths, filename_matches)
                
                # 通知阶段完成
                self.phase_completed.emit(phase + 1)
                self.progress_updated.emit(int((phase + 1) / self.search_manager.total_phases * 100))
            
        except Exception as e:
            print(f"搜索异常: {str(e)}")
    
    def _system_search(self, result_set, max_depth):
        try:
            if sys.platform == "darwin":
                cmd = [
                    self.system_tool,
                    f'kMDItemFSName CONTAINS[c] "{self.query}"',
                    "-onlyin", " ".join(self.scope_paths),
                    "-maxdepth", str(max_depth)
                ]
                result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=3)
                for path in result.stdout.splitlines():
                    if self._check_path_valid(path):
                        result_set.add(path)
        except Exception as e:
            print(f"系统工具搜索失败: {str(e)}")
    
    def _walk_search(self, result_set, max_depth):
        pattern = self.query if '*' in self.query else f'*{self.query}*'
        for base_path in self.scope_paths:
            if not os.path.exists(base_path):
                continue
            for root, dirs, files in self._walk_with_depth(base_path, max_depth):
                if not self.running:
                    break
                dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS and not d.startswith('.')]
                matched_files = fnmatch.filter(files, pattern)
                for file in matched_files:
                    full_path = os.path.join(root, file)
                    if self._check_path_valid(full_path):
                        result_set.add(full_path)
    
    def _content_search(self, result_set, exclude_paths, max_depth):
        if len(self.query) < 2:
            return
        core_text_exts = {'.txt', '.md', '.py', '.html', '.css', '.js'}
        max_file_size = 256 * 1024
        for base_path in self.scope_paths:
            if not os.path.exists(base_path):
                continue
            for root, dirs, files in self._walk_with_depth(base_path, max_depth):
                if not self.running:
                    break
                dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS and not d.startswith('.')]
                text_files = [os.path.join(root, f) for f in files if os.path.splitext(f)[1].lower() in core_text_exts]
                for path in text_files:
                    if path in exclude_paths:
                        continue
                    try:
                        if os.path.getsize(path) <= max_file_size:
                            with open(path, 'rb') as f:
                                content = f.read(2048).decode('utf-8', errors='ignore').lower()
                                if self.query in content:
                                    result_set.add(path)
                    except:
                        pass
    
    def _add_file_info(self, paths, filename_matches):
        ext_map = {
            '.txt': '文本', '.md': 'Markdown', '.rtf': '富文本',
            '.pdf': 'PDF', '.doc': 'Word', '.docx': 'Word',
            '.xls': 'Excel', '.xlsx': 'Excel', '.ppt': 'PPT', '.pptx': 'PPT',
            '.py': 'Python', '.java': 'Java', '.cpp': 'C++',
            '.html': 'HTML', '.css': 'CSS', '.js': 'JS',
            '.json': 'JSON', '.xml': 'XML',
            '.jpg': '图片', '.jpeg': '图片', '.png': '图片', '.gif': '图片',
            '.zip': '压缩包', '.tar': '压缩包', '.gz': '压缩包', '.rar': '压缩包',
            '.mp4': '视频', '.mov': '视频', '.avi': '视频', '.mkv': '视频',
            '.mp3': '音频', '.wav': '音频', '.flac': '音频'
        }
        for path in paths:
            if not self.running:
                break
            try:
                stat = os.stat(path)
                size_bytes = stat.st_size
                mtime_ts = stat.st_mtime
                mtime_str = time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime_ts))
                ext = os.path.splitext(path)[1].lower()
                file_type = ext_map.get(ext, f"{ext[1:].upper()}文件" if ext else "文件")
                is_filename = path in filename_matches
                size_str = f"{size_bytes // (1024*1024)} MB" if size_bytes >= 1024*1024 else f"{size_bytes // 1024} KB"
                self.search_manager.add_result(path, is_filename, size_str, mtime_str, file_type, mtime_ts, size_bytes, ext)
            except:
                pass
    
    def _walk_with_depth(self, base_path, max_depth):
        base_depth = len(os.path.abspath(base_path).split(os.sep))
        for root, dirs, files in os.walk(base_path, followlinks=False):
            current_depth = len(os.path.abspath(root).split(os.sep)) - base_depth
            if current_depth > max_depth:
                dirs[:] = []
                continue
            yield root, dirs, files
    
    def _check_path_valid(self, path):
        try:
            if os.path.basename(path).startswith('.'):
                return False
            for part in path.split(os.sep):
                if part in EXCLUDED_DIRS:
                    return False
            return os.path.exists(path) and os.access(path, os.R_OK)
        except:
            return False
    
    def stop(self):
        self.running = False
        self.wait(1000)

class GlobalHotkeyWorker(QObject):
    """全局快捷键工作线程（避免阻塞UI）"""
    wake_signal = pyqtSignal()  # 唤醒窗口的信号
    
    def __init__(self):
        super().__init__()
        self.hotkey_listener = None
    
    def start_listen(self):
        """启动全局快捷键监听（Control + 空格）"""
        # 定义快捷键映射：Control + 空格 触发唤醒
        hotkey_map = {
            '<ctrl>+<space>': self.on_hotkey_triggered
        }
        self.hotkey_listener = GlobalHotKeys(hotkey_map)
        self.hotkey_listener.start()
        print("✅ 全局快捷键已注册：Control + 空格（无需额外权限）")
    
    def on_hotkey_triggered(self):
        """快捷键触发时发送信号（跨线程安全）"""
        self.wake_signal.emit()
    
    def stop_listen(self):
        """停止监听"""
        if self.hotkey_listener:
            self.hotkey_listener.stop()

class GeneralFileSearch(QMainWindow):
    def __init__(self):
        super().__init__()
        self.custom_paths = []
        self.current_query = ""
        self.search_manager = SearchManager()
        self.current_thread = None
        self.hotkey_worker = None  # 全局快捷键工作线程
        self.init_ui()
        self.init_global_hotkey()  # 初始化全局快捷键
    
    def init_ui(self):
        self.setWindowTitle("极速文件搜索（全局唤醒：Control + 空格）")
        self.setGeometry(100, 100, 1200, 700)
        
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        
        # 1. 搜索区
        search_layout = QHBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setFont(QFont("Arial", 14, QFont.Bold))
        self.search_input.setPlaceholderText("输入关键词，按回车开始阶梯搜索（全局唤醒：Control + 空格）")
        self.search_input.returnPressed.connect(self.start_search)
        
        self.scope_combo = QComboBox()
        self.scope_combo.addItems(["用户目录", "桌面", "文档", "自定义路径"])
        self.scope_combo.setCurrentIndex(0)
        
        self.add_path_btn = QPushButton("添加路径")
        self.add_path_btn.clicked.connect(self.add_custom_path)
        
        self.stop_btn = QPushButton("停止")
        self.stop_btn.clicked.connect(self.stop_search)
        
        search_layout.addWidget(QLabel("搜索:"), 1)
        search_layout.addWidget(self.search_input, 7)
        search_layout.addWidget(QLabel("范围:"), 1)
        search_layout.addWidget(self.scope_combo, 2)
        search_layout.addWidget(self.add_path_btn, 1)
        search_layout.addWidget(self.stop_btn, 1)
        
        # 2. 筛选区
        filter_layout = QHBoxLayout()
        filter_layout.setContentsMargins(0, 5, 0, 5)
        
        self.type_combo = QComboBox()
        self.type_combo.addItems(list(SUPPORTED_TYPES.keys()))
        self.type_combo.setCurrentIndex(0)
        self.type_combo.currentIndexChanged.connect(self.on_filter_changed)
        
        self.date_combo = QComboBox()
        self.date_combo.addItems(list(DATE_OPTIONS.keys()))
        self.date_combo.setCurrentIndex(0)
        self.date_combo.currentIndexChanged.connect(self.on_filter_changed)
        
        filter_layout.addWidget(QLabel("筛选:"), 1)
        filter_layout.addWidget(QLabel("文件类型:"), 1)
        filter_layout.addWidget(self.type_combo, 2)
        filter_layout.addWidget(QLabel("修改日期:"), 1)
        filter_layout.addWidget(self.date_combo, 2)
        filter_layout.addStretch(1)
        
        # 3. 状态区
        self.status_label = QLabel("就绪（全局唤醒：Control + 空格 | 阶梯模式：3→5→10→20层）")
        self.status_label.setAlignment(Qt.AlignRight)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(True)
        
        # 4. 结果区
        self.result_tree = QTreeWidget()
        self.result_tree.setColumnCount(5)
        self.result_tree.setHeaderLabels(["文件名", "类型", "大小", "修改日期", "路径"])
        self.result_tree.header().setSectionResizeMode(0, QHeaderView.Stretch)
        self.result_tree.header().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.result_tree.header().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.result_tree.header().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.result_tree.header().setSectionResizeMode(4, QHeaderView.Stretch)
        self.result_tree.setSortingEnabled(True)
        self.result_tree.itemDoubleClicked.connect(self.open_item)
        
        # 组装布局
        main_layout.addLayout(search_layout)
        main_layout.addLayout(filter_layout)
        main_layout.addWidget(self.status_label)
        main_layout.addWidget(self.progress_bar)
        main_layout.addWidget(self.result_tree)
        
        self.search_input.setFocus()
    
    def init_global_hotkey(self):
        """初始化全局快捷键（基于 pynput，跨平台兼容）"""
        self.hotkey_worker = GlobalHotkeyWorker()
        # 连接快捷键信号到唤醒函数（跨线程安全）
        self.hotkey_worker.wake_signal.connect(self.wake_window)
        # 在新线程中启动监听，避免阻塞UI
        self.hotkey_thread = QThread()
        self.hotkey_worker.moveToThread(self.hotkey_thread)
        self.hotkey_thread.started.connect(self.hotkey_worker.start_listen)
        self.hotkey_thread.start()
    
    def wake_window(self):
        """唤醒并前置主窗口（UI操作必须在主线程）"""
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()
        self.search_input.setFocus()
    
    def get_scope_paths(self):
        scope_idx = self.scope_combo.currentIndex()
        if scope_idx == 0:
            return [os.path.expanduser("~")]
        elif scope_idx == 1:
            return [os.path.expanduser("~/Desktop")]
        elif scope_idx == 2:
            return [os.path.expanduser("~/Documents")]
        else:
            return self.custom_paths if self.custom_paths else [os.path.expanduser("~")]
    
    def add_custom_path(self):
        path = QFileDialog.getExistingDirectory(
            self, "选择目录", 
            os.path.expanduser("~"),
            QFileDialog.ShowDirsOnly | QFileDialog.DontResolveSymlinks
        )
        if path and path not in self.custom_paths:
            self.custom_paths.append(path)
            self.scope_combo.setCurrentIndex(3)
            self.status_label.setText(f"已添加自定义路径: {os.path.basename(path)}")
    
    def start_search(self):
        self.current_query = self.search_input.text().strip()
        if not self.current_query:
            self.status_label.setText("请输入关键词")
            return
        
        self.search_manager.clear()
        self.type_combo.setCurrentIndex(0)
        self.date_combo.setCurrentIndex(0)
        self.result_tree.clear()
        self.progress_bar.setValue(0)
        self.status_label.setText("开始阶梯搜索...")
        
        scope_paths = self.get_scope_paths()
        self.current_thread = SearchThread(self.current_query, scope_paths, self.search_manager)
        self.current_thread.progress_updated.connect(self.progress_bar.setValue)
        self.current_thread.phase_completed.connect(self.update_phase_status)
        self.current_thread.finished.connect(self.search_completed)
        self.current_thread.start()
    
    def update_phase_status(self, phase):
        current_depth = self.search_manager.search_phases[phase-1]
        filtered = self.search_manager.update_filter(
            self.type_combo.currentText(),
            self.date_combo.currentText()
        )
        self.update_results_display(filtered)
        self.status_label.setText(
            f"完成阶段 {phase}/{self.search_manager.total_phases}（深度: {current_depth}层）| "
            f"筛选：{self.type_combo.currentText()} | {self.date_combo.currentText()}"
        )
    
    def on_filter_changed(self):
        if not self.search_manager.results:
            return
        filtered = self.search_manager.update_filter(
            self.type_combo.currentText(),
            self.date_combo.currentText()
        )
        self.update_results_display(filtered)
        self.status_label.setText(
            f"已筛选 | 类型：{self.type_combo.currentText()} | 日期：{self.date_combo.currentText()} | "
            f"共 {len(filtered)} 个结果"
        )
    
    def update_results_display(self, results):
        self.result_tree.clear()
        for item in results:
            path, is_filename, size_str, mtime_str, file_type, _, _, ext = item
            filename = os.path.basename(path)
            tree_item = QTreeWidgetItem([filename, file_type, size_str, mtime_str, path])
            tree_item.setData(0, Qt.UserRole, path)
            
            # 图标设置
            if os.path.isdir(path):
                tree_item.setIcon(0, QIcon.fromTheme("folder"))
            elif ext in ['.txt', '.md', '.py']:
                tree_item.setIcon(0, QIcon.fromTheme("text-plain"))
            elif ext == '.pdf':
                tree_item.setIcon(0, QIcon.fromTheme("application-pdf"))
            elif ext in ['.jpg', '.jpeg', '.png']:
                tree_item.setIcon(0, QIcon.fromTheme("image-x-generic"))
            
            # 高亮文件名匹配结果
            if is_filename:
                tree_item.setBackground(0, QBrush(QColor(255, 255, 153)))
                tree_item.setFont(0, QFont("Arial", 10, QFont.Bold))
            
            self.result_tree.addTopLevelItem(tree_item)
    
    def search_completed(self):
        filtered = self.search_manager.get_filtered_results()
        self.status_label.setText(
            f"搜索完成 | 总结果：{len(self.search_manager.results)} | "
            f"筛选后：{len(filtered)} | {self.type_combo.currentText()} | {self.date_combo.currentText()}"
        )
    
    def stop_search(self):
        if self.current_thread and self.current_thread.isRunning():
            self.current_thread.stop()
            self.status_label.setText("搜索已停止")
    
    def open_item(self, item, column):
        path = item.data(0, Qt.UserRole)
        if path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
    
    def closeEvent(self, event):
        """关闭时停止搜索和快捷键监听"""
        self.stop_search()
        if self.hotkey_thread and self.hotkey_thread.isRunning():
            self.hotkey_worker.stop_listen()
            self.hotkey_thread.quit()
            self.hotkey_thread.wait()
        event.accept()

if __name__ == "__main__":
    if sys.platform == "darwin":
        os.environ["QT_MAC_WANTS_LAYER"] = "1"
    app = QApplication(sys.argv)
    app.setAttribute(Qt.AA_UseHighDpiPixmaps)
    window = GeneralFileSearch()
    window.show()
    sys.exit(app.exec_())
