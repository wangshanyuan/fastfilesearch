# status_bar.py
from AppKit import NSStatusBar, NSVariableStatusItemLength, NSMenu, NSMenuItem
from PyQt5.QtCore import QObject, pyqtSignal

class StatusBar(QObject):
    show_window = pyqtSignal()
    rebuild_index = pyqtSignal()
    quit_app = pyqtSignal()

    def __init__(self):
        super().__init__()
        # 1. 获取系统状态栏并创建图标项
        self.statusbar = NSStatusBar.systemStatusBar()
        self.item = self.statusbar.statusItemWithLength_(NSVariableStatusItemLength)
        
        # 2. 设置状态栏显示的文字（也可以设为图标）
        self.item.button().setTitle_("( º﹃º )") 
        
        # 3. 创建原生 macOS 菜单
        menu = NSMenu.alloc().init()

        # 定义一个简单的辅助函数来添加菜单项
        def add_item(title, action_selector):
            # action_selector 必须对应类中定义的带有 "_" 结尾的方法名
            item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                title, action_selector, ""
            )
            item.setTarget_(self)
            menu.addItem_(item)

        add_item("显示搜索窗口 (Option+Space)", "onShow:")
        menu.addItem_(NSMenuItem.separatorItem())
        add_item("重新构建索引", "onRebuild:")
        menu.addItem_(NSMenuItem.separatorItem())
        add_item("退出程序", "onQuit:")

        self.item.setMenu_(menu)

    # --- 下面是 Objective-C 的回调方法 ---
    # 注意：方法名结尾的 "_" 是 PyObjC 的规范，对应 selector 中的 ":"
    
    def onShow_(self, sender):
        self.show_window.emit()

    def onRebuild_(self, sender):
        self.rebuild_index.emit()

    def onQuit_(self, sender):
        self.quit_app.emit()