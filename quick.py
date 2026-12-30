"""Floating-ball quick panel with a customizable action catalog."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget, QGridLayout, QApplication

from design import box, label, card, button


TOP = Qt.Tool | Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint

QUICK_ACTIONS = {
    "box": ("框选翻译", "area"),
    "region": ("固定区域连续翻译", "pin"),
    "hover": ("悬停翻译", "cursor"),
    "audio": ("音频字幕", "voice"),
    "workbench": ("文字翻译", "home"),
    "ai": ("AI 翻译", "spark"),
    "appearance": ("外观设置", "brush"),
    "languages": ("语言包", "pack"),
    "help": ("使用与隐私", "shield"),
    "hide": ("隐藏悬浮球", "eye"),
    "quit": ("退出圈译", "close"),
}

BALL_CLICKS = {
    "quick": "打开全部功能快捷按钮",
    "box": "框选翻译",
    "hover": "悬停翻译",
    "region": "固定区域连续翻译",
    "audio": "音频字幕",
    "workbench": "打开文字翻译",
    "none": "不执行操作",
}

DEFAULT_QUICK = tuple(QUICK_ACTIONS)


class QuickPanel(QWidget):
    def __init__(self, c):
        super().__init__(None, TOP | Qt.Popup)
        self.c = c
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("圈译快捷功能")
        self.setFixedWidth(380)
        outer = box(self, True, 0, 0)
        shell = card("sheet")
        outer.addWidget(shell)
        area = box(shell, True, 9, 12)
        head = box(None, False, 8)
        head.addWidget(label("圈译快捷功能", "section"), 1)
        head.addWidget(button("", self.hide, "flat", "close", "关闭  Esc"))
        area.addLayout(head)
        self.state = label("", "muted", True)
        area.addWidget(self.state)
        self.grid = QGridLayout()
        self.grid.setSpacing(7)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)
        area.addLayout(self.grid)
        footer = box(None, False, 8)
        footer.addWidget(button("  自定义快捷按钮", self.customize, "flat", "gear"))
        footer.addStretch()
        footer.addWidget(label("右键悬浮球也可打开快捷面板", "caption"))
        area.addLayout(footer)
        self.buttons = {}
        self.rebuild()

    def rebuild(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        c = self.c
        chosen = [key for key in c.cfg["ball_buttons"] if key in QUICK_ACTIONS]
        items = []
        if c.kind == "hover":
            chosen = [key for key in chosen if key != "hover"]
            items.append(("pause", "继续悬停翻译" if c.paused else "暂停悬停翻译",
                          "play" if c.paused else "pause", c.hover_pause))
            items.append(("stop", "结束悬停翻译", "close", c.stop))
            self.state.setText("悬停翻译中" + ("，已暂停" if c.paused else "") + "。")
        elif c.kind:
            restore = c.minimized or c.folded
            items.append(("restore", "恢复翻译" if restore else "最小化到球",
                          "play" if restore else "minus",
                          c.ball_tap if restore else c.minimize))
            items.append(("stop", "结束当前任务", "close", c.stop))
            self.state.setText("当前有正在进行的翻译任务。")
        else:
            self.state.setText("选择要使用的功能：")
        for key in chosen:
            title, glyph = QUICK_ACTIONS[key]
            items.append((key, title, glyph, lambda k=key: self.run(k)))
        self.buttons = {}
        for index, (key, title, glyph, call) in enumerate(items):
            widget = button("  " + title, lambda cb=call: self.invoke(cb), "soft", glyph)
            widget.setMinimumHeight(34)
            widget.setAccessibleName(title)
            self.grid.addWidget(widget, index // 2, index % 2)
            self.buttons[key] = widget
        if not chosen and not c.kind:
            hint = label("未选择快捷按钮，可在「自定义快捷按钮」中开启。", "muted", True)
            self.grid.addWidget(hint, 0, 0, 1, 2)
        self.adjustSize()

    def invoke(self, call):
        self.hide()
        call()

    def run(self, key):
        self.hide()
        self.c.run_quick(key)

    def customize(self):
        self.hide()
        self.c.open_desk(2)
        self.c.desk.scroll_to_quick()

    def show_panel(self):
        self.rebuild()
        self.adjustSize()
        self.place()
        self.show()
        self.raise_()
        self.setFocus()

    def place(self):
        b = self.c.ball
        screen = QApplication.screenAt(b.frameGeometry().center()) or QApplication.primaryScreen()
        g = screen.availableGeometry()
        x = b.x() + b.width() + 10
        if x + self.width() > g.right() + 1:
            x = b.x() - self.width() - 10
        y = b.y() + b.height() // 2 - self.height() // 2
        x = max(g.left() + 6, min(x, g.right() - self.width() + 1 - 6))
        y = max(g.top() + 6, min(y, g.bottom() - self.height() + 1 - 6))
        self.move(x, y)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(event)
