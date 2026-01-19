# global_hotkey.py
from AppKit import NSEvent, NSKeyDownMask
from PyQt5.QtCore import QThread, pyqtSignal

class GlobalHotKey(QThread):
    # 定义一个信号，用于安全地跨线程通知 UI
    triggered = pyqtSignal()

    def __init__(self, hotkey: str, callback):
        super().__init__()
        self.hotkey = hotkey.lower()
        self.running = True
        # 将传入的 callback 连接到信号
        self.triggered.connect(callback)

    def run(self):
        mask = NSKeyDownMask

        def handler(event):
            if not self.running:
                return event

            if self._match(event):
                # ✅ 发射信号，而不是直接调用 callback
                self.triggered.emit()
                return None  # 吞掉事件，防止触发系统默认行为

            return event

        # 注册全局监听器
        NSEvent.addGlobalMonitorForEventsMatchingMask_handler_(
            mask, handler
        )

        # 开启事件循环，保持线程运行
        self.exec_()

    def stop(self):
        self.running = False
        self.quit()

    def _match(self, event) -> bool:
        flags = event.modifierFlags()
        key = event.charactersIgnoringModifiers().lower()
        
        # 匹配 Option + Space
        is_option = flags & 0x00080000
        is_space = (key == " " or key == "\x10" or key == "\0") # 兼容某些情况下的空格标识
        
        return "option" in self.hotkey and is_option and is_space