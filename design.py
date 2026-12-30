"""Shared desktop visual language. All icons are local vector paths."""
from PySide6.QtCore import Qt, QRectF, QSize, QPoint, QSignalBlocker, Signal
from PySide6.QtGui import QIcon, QPainter, QColor, QPixmap, QFont, QLinearGradient, QRadialGradient, QPainterPath, QPen
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (QWidget, QFrame, QLabel, QPushButton, QHBoxLayout, QVBoxLayout,
    QComboBox, QSlider, QAbstractItemView, QApplication, QSizePolicy)
from packs import LANG
from i18n import tr

TEAL = "#007c71"
INK = "#172e33"
MID = "#52686d"
ICONS = {
    "cursor":"M4 3L20 12L13 13L10 20Z M13 13L20 21",
    "area":"M9 3H5Q3 3 3 5V9 M15 3H19Q21 3 21 5V9 M21 15V19Q21 21 19 21H15 M9 21H5Q3 21 3 19V15 M7 9H17 M12 9V16 M10 16H14",
    "refresh":"M4 11A8 8 0 0 1 18 6L20 9 M20 4V9H15 M20 13A8 8 0 0 1 6 18L4 15 M4 20V15H9 M11 10L14 12L11 14Z",
    "voice":"M3 10V14 M7 6V18 M12 3V21 M17 7V17 M21 10V14",
    "home":"M3 4H10V12H3Z M14 4H21V8H14Z M3 16H10V20H3Z M14 12H21V20H14Z",
    "brush":"M8 14L18 3Q21 1 22 5L11 17 M11 17C11 21 7 22 2 21C6 19 2 14 8 14Z",
    "pack":"M12 2L21 7V17L12 22L3 17V7Z M3 7L12 12L21 7 M12 12V22 M7.5 4.5L16.5 9.5",
    "swap":"M3 8H20L16 4 M21 16H4L8 20",
    "check":"M4 12L9 17L20 6",
    "arrow":"M5 12H19 M13 6L19 12L13 18",
    "down":"M7 10L12 15L17 10",
    "shield":"M12 2L20 5V12Q19 19 12 22Q5 19 4 12V5Z M8 12L11 15L16 9",
    "copy":"M8 8H21V21H8Z M4 16H3V3H16V4",
    "close":"M6 6L18 18 M6 18L18 6",
    "minus":"M5 12H19",
    "pause":"M8 5V19 M16 5V19",
    "play":"M7 4L20 12L7 20Z",
    "gear":"M10 3H14L15 5L18 5L20 8L19 11L21 13L19 17L16 17L14 21H10L8 17L5 17L3 13L5 11L4 8L6 5L9 5Z M15 12A3 3 0 1 0 9 12A3 3 0 1 0 15 12Z",
    "spark":"M10 4Q11 12 19 13Q11 14 10 22Q9 14 1 13Q9 12 10 4Z M19 2V8 M16 5H22",
    "box":"M3 5H21V19H3Z",
    "eye":"M2 12Q12 -2 22 12Q12 26 2 12Z M15 12A3 3 0 1 0 9 12A3 3 0 1 0 15 12Z",
    "pin":"M8 3H16L15 10L19 14V15H5V14L9 10Z M12 15V22",
    "trash":"M4 6H20 M9 6V3H15V6 M6 6L7 21H17L18 6 M10 10V17 M14 10V17",
    "star":"M12 2L15 9L22 9.3L16.5 14L18.5 21L12 17L5.5 21L7.5 14L2 9.3L9 9Z",
    "heart":"M12 21C4 15 2 9 6 5C9 2 12 5 12 7C12 5 15 2 18 5C22 9 20 15 12 21Z",
    "bolt":"M13 2L4 14H11L10 22L20 9H13Z",
    "chat":"M4 5H20V17H11L6 21V17H4Z"
}


def render(p, name, color, rect):
    path = ICONS[name]
    data = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{path}" stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>'
    QSvgRenderer(data.encode()).render(p, QRectF(rect))


def icon(name, color=MID, size=20):
    m = QPixmap(size*3,size*3)
    m.fill(Qt.transparent)
    p = QPainter(m)
    render(p,name,color,m.rect())
    p.end()
    return QIcon(m)


def orb_pix(shape="area", side=128, base=TEAL, badge=False, style="gradient", secondary=None, glyph_color="#ffffff", text="译", scale=1):
    scale=max(1,int(scale))
    m = QPixmap(side*scale,side*scale)
    m.fill(Qt.transparent)
    p = QPainter(m)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.scale(side*scale/100,side*scale/100)
    color = QColor(base)
    if not color.isValid():
        color = QColor(TEAL)
    other = QColor(secondary) if secondary else None
    if not other or not other.isValid():
        other = QColor(color).lighter(150) if style not in ("gradient",) else None
    if not QColor(glyph_color).isValid():
        glyph_color = "#ffffff"
    if style == "glass":
        halo = QColor(color); halo.setAlpha(55)
        p.setPen(Qt.NoPen); p.setBrush(halo); p.drawEllipse(QRectF(1,1,98,98))
        grad = QRadialGradient(34,25,88)
        c1 = QColor(color).lighter(150); c1.setAlpha(228)
        c2 = QColor(other).darker(118); c2.setAlpha(185)
        grad.setColorAt(0,c1); grad.setColorAt(1,c2)
        p.setBrush(grad); p.setPen(QPen(QColor(255,255,255,205),2.6)); p.drawEllipse(QRectF(7,7,86,86))
        p.setPen(QPen(QColor(255,255,255,105),1.6)); p.setBrush(Qt.NoBrush); p.drawEllipse(QRectF(12,12,76,76))
    elif style == "neon":
        glow = QColor(color); glow.setAlpha(75)
        p.setPen(Qt.NoPen); p.setBrush(glow); p.drawEllipse(QRectF(0,0,100,100))
        core = QLinearGradient(0,0,85,100)
        core.setColorAt(0,_mix(color.name(),"#0d1a22",.72)); core.setColorAt(1,_mix(other.name(),"#050b10",.76))
        p.setBrush(core); p.setPen(QPen(color.lighter(135),3.4)); p.drawEllipse(QRectF(7,7,86,86))
        inner = QColor(other); inner.setAlpha(170)
        p.setPen(QPen(inner,1.5)); p.setBrush(Qt.NoBrush); p.drawEllipse(QRectF(13,13,74,74))
    elif style == "minimal":
        grad = QLinearGradient(0,0,100,100)
        grad.setColorAt(0,color); grad.setColorAt(1,other if other else color.darker(107))
        p.setBrush(grad); p.setPen(QPen(QColor(glyph_color),2.2)); p.drawEllipse(QRectF(5,5,90,90))
    else:
        grad = QLinearGradient(0,0,92,98)
        grad.setColorAt(0,color.lighter(118)); grad.setColorAt(1,other.darker(110) if other else color.darker(114))
        p.setBrush(grad); p.setPen(QPen(QColor(glyph_color),3)); p.drawEllipse(QRectF(3,3,94,94))
    if shape == "word":
        label=str(text or "译")[:4]
        size=32 if len(label)==1 else 25 if len(label)==2 else 19 if len(label)==3 else 15
        p.setFont(QFont("Microsoft YaHei UI",size,QFont.Bold))
        p.setPen(QColor(glyph_color))
        p.drawText(QRectF(3,-2,94,100), Qt.AlignCenter, label)
    else:
        render(p,shape if shape in ICONS else "area",glyph_color,QRectF(18,18,64,64))
    if badge:
        p.setBrush(QColor("#a55220" if badge=="pause" else INK))
        p.setPen(QPen(QColor("#ffffff"),1.4))
        p.drawEllipse(QRectF(59,59,39,39))
        render(p,badge if isinstance(badge,str) else "arrow","white",QRectF(65,65,27,27))
    p.end()
    if scale>1:
        m.setDevicePixelRatio(float(scale))
    return m


def box(parent=None, vertical=True, space=10, pad=0):
    layout = QVBoxLayout(parent) if vertical else QHBoxLayout(parent)
    layout.setSpacing(space)
    layout.setContentsMargins(*((pad,)*4 if isinstance(pad,int) else pad))
    return layout


def card(name="card"):
    q = QFrame()
    q.setObjectName(name)
    return q


def label(text, style="", wrap=False):
    q = QLabel(tr(text))
    q.setTextFormat(Qt.PlainText)
    q.setWordWrap(wrap)
    if style:
        q.setObjectName(style)
    return q


def button(text, callback, style="soft", glyph="", tip=""):
    b = QPushButton(tr(text))
    tip = tr(tip)
    b.setObjectName(style)
    b.setCursor(Qt.PointingHandCursor)
    if glyph:
        b.setIcon(icon(glyph,"#ffffff" if style=="primary" else TEAL if style=="soft" else MID))
        b.setIconSize(QSize(18,18))
    if tip:
        b.setToolTip(tip)
        b.setAccessibleName(tip)
    if not text:
        b.setFixedSize(32,32)
    if callback is not None:
        b.clicked.connect(lambda checked=False: callback())
    return b


class Picker(QComboBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self)
        render(p,"down",MID,QRectF(self.width()-24,(self.height()-16)/2,16,16))
        p.end()


def combo(options, value, callback=None):
    w = Picker()
    w.setCursor(Qt.PointingHandCursor)
    for code,name in options.items():
        w.addItem(tr(name),code)
    w.setCurrentIndex(max(0,w.findData(value)))
    w.view().setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    if callback:
        w.currentIndexChanged.connect(lambda _: callback(w.currentData()))
    return w


def set_value(widget,value):
    with QSignalBlocker(widget):
        widget.setCurrentIndex(widget.findData(value))


class Direction(QWidget):
    changed = Signal(str,str)
    exchange = Signal()

    def __init__(self, small=False):
        super().__init__()
        row = box(self,False,5 if small else 12)
        self.left = combo(LANG,"auto")
        self.right = combo({k:v for k,v in LANG.items() if k!="auto"},"zh")
        for w,t in ((self.left,"原文语言"),(self.right,"目标语言")):
            w.setAccessibleName(t)
            w.setMinimumWidth(100 if small else 134)
            w.currentIndexChanged.connect(self.pick)
        self.swap = button("", self.exchange.emit, "flat","swap","交换语言")
        row.addWidget(self.left,1)
        row.addWidget(self.swap)
        row.addWidget(self.right,1)

    def pick(self):
        self.changed.emit(self.left.currentData(),self.right.currentData())

    def update_pair(self,a,b):
        set_value(self.left,a)
        set_value(self.right,b)


class Landscape(QFrame):
    """Paint a little mountain lake behind the quick capture entry."""
    def paintEvent(self, event):
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.scale(self.width()/740,self.height()/124)
        path=QPainterPath()
        path.addRoundedRect(0,0,740,124,17,17)
        p.setClipPath(path)
        grad=QLinearGradient(0,20,720,110)
        grad.setColorAt(0,QColor("#046e67"))
        grad.setColorAt(.45,QColor("#09897e"))
        grad.setColorAt(1,QColor("#8ccfc2"))
        p.fillPath(path,grad)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#ffe9be"))
        p.drawEllipse(QRectF(590,16,47,47))
        for shade,pts in [
            ("#69b4a8",[(303,90),(370,66),(411,70),(490,42),(527,66),(591,52),(640,67),(735,29),(760,35)]),
            ("#398f8a",[(335,88),(430,67),(493,72),(561,37),(619,65),(651,54),(734,78),(740,76)]),
            ("#236e6c",[(336,98),(405,77),(476,91),(510,77),(585,84),(673,56),(696,62),(743,39)]),
            ("#155654",[(571,110),(645,90),(669,91),(708,72),(762,55)])]:
            shape=QPainterPath()
            shape.moveTo(*pts[0])
            for x,y in pts[1:]:
                shape.lineTo(x,y)
            shape.lineTo(755,124)
            shape.lineTo(pts[0][0],124)
            p.fillPath(shape,QColor(shade))
        for x,y,w in [(460,93,95),(585,99,32),(402,105,88),(518,109,56),(561,116,87),(624,88,34),(660,110,83)]:
            p.fillRect(x,y,w,1,QColor("#6cb9ad"))
        p.setPen(QPen(QColor("#125955"),1.6))
        for x,y in [(475,33),(505,20),(516,35)]:
            p.drawLine(x-5,y-2,x,y+1)
            p.drawLine(x,y+1,x+5,y-3)
        fade=QLinearGradient(300,0,445,0)
        fade.setColorAt(0,QColor("#09867a"))
        fade.setColorAt(1,QColor("#0009897e"))
        p.fillRect(QRectF(300,0,145,124),fade)
        p.end()


STYLE="""
* {font-family: 'Microsoft YaHei UI'; font-size:14px; color:#172e33; outline:0; }
QMainWindow, QWidget#page {background:#f4f7f8;}
QFrame#rail {background:white; border-right:1px solid #e3ebeb;}
QFrame#card {background:white; border:1px solid #dee8e8; border-radius:15px;}
QFrame#sheet {background:white; border:1px solid #bfd6d4; border-radius:14px;}
QFrame#rule {background:#e6eeef;}
QWidget#pale {background:#ecf6f4; border-radius:11px;}
QLabel, QCheckBox, QRadioButton {background:transparent;}
QLabel#title {font-size:24px;font-weight:700;letter-spacing:1px;}
QLabel#brand {font-size:21px;font-weight:700;}
QLabel#section {font-size:16px;font-weight:600;}
QLabel#muted {color:#64787d;font-size:13px;}
QLabel#caption {color:#72868b;font-size:12px;}
QLabel#status {color:#00766a; font-size:13px;}
QLabel#hero {color:white; font-size:19px; font-weight:600;}
QLabel#heroHint {color:#def6f1;font-size:13px;}
QLabel#pill {color:#006e63;font-size:12px;font-weight:600;background:#e0f3ed;border-radius:13px;padding:5px 12px;}
QPushButton {padding:8px 14px; border:0; border-radius:8px; font-weight:500;background:#edf3f3; color:#2e5051;}
QPushButton:hover {background:#deebea;}
QPushButton#nav {padding:12px 15px;text-align:left;color:#4f656a;background:transparent;}
QPushButton#nav:hover,QPushButton#flat:hover {background:#eef5f4;}
QPushButton#nav:checked,QPushButton#soft {background:#e2f4ef;color:#007368;font-weight:600;}
QPushButton#soft:hover {background:#cceee4;}
QPushButton#primary {background:#007b70;color:white;padding:9px 18px;font-weight:600;}
QPushButton#primary:hover {background:#00665c;}
QPushButton#white {background:white;color:#00685e;font-weight:600;padding:9px 15px;}
QPushButton#white:hover {background:#e0f8f0;}
QPushButton#flat {padding:4px 6px;color:#486168;background:transparent;}
QPushButton#tiny {padding:5px 8px;font-size:13px;}
QPushButton#tiny:checked {background:#007c71;color:white;}
QPushButton:disabled, QPushButton#primary:disabled {background:#edf1f2;color:#93a3a8;}
QComboBox {background:#f1f6f6; padding:7px 10px; border:1px solid transparent; border-radius:8px; font-weight:500;}
QComboBox:hover,QComboBox:focus {border:1px solid #7ac4b7;}
QComboBox::drop-down {border:none;width:22px;}
QComboBox::down-arrow {image:none;}
QLineEdit {background:#f1f6f6; padding:7px 10px; border:1px solid transparent; border-radius:8px; font-weight:500;}
QLineEdit:hover,QLineEdit:focus {border:1px solid #7ac4b7;}
QAbstractItemView,QMenu {background:white;border:1px solid #d9e6e5;border-radius:8px;padding:4px;selection-background-color:#deefe9;selection-color:#007267;}
QAbstractItemView::item, QMenu::item {min-height:25px;padding:6px 14px;border-radius:5px;}
QMenu::item:selected {background:#def2ed;color:#006d62;}
QMenu::separator {height:1px;background:#e1ebeb;margin:5px 8px;}
QPlainTextEdit, QTextEdit {background:transparent; border:none;font-size:17px;selection-background-color:#007c71;}
QScrollArea {background:transparent;border:none;}
QScrollBar:vertical {width:7px;background:transparent;}
QScrollBar::handle:vertical {background:#c6d6d7;border-radius:3px;min-height:26px;}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0;}
QSlider::groove:horizontal {height:5px;background:#d9e6e7;border-radius:2px;}
QSlider::sub-page:horizontal {background:#169383;border-radius:2px;}
QSlider::handle:horizontal {width:15px;background:#007c71;margin:-5px 0;border-radius:7px;}
QToolTip {background:#173d3c;color:white;border:none;padding:6px;}
"""

UI_THEMES = {
    "mint":("薄荷", "#007c71", "#f4f7f8", "#ffffff", "#172e33"),
    "ocean":("海蓝", "#2563eb", "#eef4ff", "#ffffff", "#16243a"),
    "sunset":("日落", "#c2410c", "#fff6ed", "#ffffff", "#352116"),
    "rose":("玫瑰", "#be185d", "#fff1f5", "#ffffff", "#3b1725"),
    "midnight":("午夜", "#4db6ac", "#0f1820", "#182630", "#e8f2f5"),
    "graphite":("石墨", "#d0d5dd", "#111315", "#1c1f22", "#f2f4f7"),
}


def _hex_color(value, fallback):
    color=QColor(value)
    return "#"+color.name()[1:] if color.isValid() else fallback


def _mix(a, b, amount):
    a,b=QColor(a),QColor(b)
    return "#%02x%02x%02x"%(round(a.red()*(1-amount)+b.red()*amount),
                           round(a.green()*(1-amount)+b.green()*amount),
                           round(a.blue()*(1-amount)+b.blue()*amount))


def interface_colors(cfg):
    base=UI_THEMES["mint"]
    accent=_hex_color(cfg.get("ui_accent"),base[1])
    bg=_hex_color(cfg.get("ui_bg"),base[2])
    surface=_hex_color(cfg.get("ui_surface"),base[3])
    text=_hex_color(cfg.get("ui_text"),base[4])
    dark=QColor(bg).lightness()<128
    border=_mix(surface,text,.17 if dark else .13)
    muted=_mix(text,bg,.38)
    surface2=_mix(surface,bg,.35)
    input_bg=_mix(surface,border,.3)
    soft=_mix(accent,surface,.82)
    soft_hover=_mix(accent,surface,.69)
    accent_hover=_mix(accent,"#ffffff" if dark else "#000000",.18)
    on_accent="#0c1b1f" if QColor(accent).lightness()>155 else "#ffffff"
    return dict(accent=accent,bg=bg,surface=surface,text=text,dark=dark,border=border,muted=muted,
                surface2=surface2,input=input_bg,soft=soft,soft_hover=soft_hover,
                accent_hover=accent_hover,on_accent=on_accent,disabled=_mix(text,surface,.58))


def style_sheet(cfg=None):
    c=interface_colors(cfg or {})
    override="""
QMainWindow, QWidget#page {background:%(bg)s; color:%(text)s;}
QFrame#rail {background:%(surface)s;border-right:1px solid %(border)s;}
QFrame#card {background:%(surface)s;border:1px solid %(border)s;}
QFrame#sheet {background:%(surface)s;border:1px solid %(border)s;}
QFrame#rule {background:%(border)s;}
QWidget#pale {background:%(soft)s;}
* {color:%(text)s;}
QLabel#muted {color:%(muted)s;}
QLabel#caption {color:%(muted)s;}
QLabel#status {color:%(accent)s;}
QLabel#pill {color:%(accent)s;background:%(soft)s;}
QPushButton {background:%(surface2)s;color:%(text)s;}
QPushButton:hover {background:%(soft_hover)s;}
QPushButton#nav {color:%(muted)s;background:transparent;}
QPushButton#nav:hover,QPushButton#flat:hover {background:%(soft)s;}
QPushButton#nav:checked,QPushButton#soft {background:%(soft)s;color:%(accent)s;}
QPushButton#soft:hover {background:%(soft_hover)s;}
QPushButton#primary {background:%(accent)s;color:%(on_accent)s;}
QPushButton#primary:hover {background:%(accent_hover)s;}
QPushButton#white {background:%(surface)s;color:%(accent)s;}
QPushButton#white:hover {background:%(soft)s;}
QPushButton#flat {color:%(muted)s;}
QPushButton#tiny:checked {background:%(accent)s;color:%(on_accent)s;}
QPushButton:disabled, QPushButton#primary:disabled {background:%(surface2)s;color:%(disabled)s;}
QComboBox,QLineEdit {background:%(input)s;color:%(text)s;}
QComboBox:hover,QComboBox:focus,QLineEdit:hover,QLineEdit:focus {border:1px solid %(accent)s;}
QAbstractItemView,QMenu {background:%(surface)s;border:1px solid %(border)s;color:%(text)s;selection-background-color:%(soft)s;selection-color:%(accent)s;}
QMenu::item:selected {background:%(soft)s;color:%(accent)s;}
QMenu::separator {background:%(border)s;}
QPlainTextEdit,QTextEdit {color:%(text)s;selection-background-color:%(accent)s;selection-color:%(on_accent)s;}
QScrollBar::handle:vertical {background:%(border)s;}
QSlider::groove:horizontal {background:%(border)s;}
QSlider::sub-page:horizontal {background:%(accent)s;}
QSlider::handle:horizontal {background:%(accent)s;}
QCheckBox,QRadioButton {color:%(text)s;}
QToolTip {background:%(text)s;color:%(bg)s;}
"""%c
    return STYLE+override
