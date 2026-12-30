"""Opt-in cursor translation. All coordinates except the cropped image are in Qt logical pixels."""
import math
import time

from PySide6.QtCore import Qt, QPoint, QRect, QSize, QTimer
from PySide6.QtGui import QColor, QCursor, QFont, QFontMetrics, QPainter, QPen, QTextLayout, QTextOption
from PySide6.QtWidgets import QApplication, QWidget, QToolTip

from design import TEAL, MID, render
from desktop import palette, theme_is_dark
from engines import Line, detect, normal, read_screen
from overlays import TOP, exclude
from packs import LANG
from win32 import latest_input, held, copy_modifiers


def heading(text, src, dst, ai_on):
    if src=="auto" and ai_on:
        return "AI 自动检测 → "+LANG[dst]
    language=detect(text) if src=="auto" else src
    if language==dst and src=="auto":
        return None
    return LANG[language]+" → "+LANG[dst] if language!=dst else "同语种 · 原文"


PROBE_WIDTH, PROBE_HEIGHT = 1200, 240
TARGET_GLYPH_HEIGHT = 32


def _bounded(center_x, center_y, width, height, size):
    width, height = min(int(width), size.width()), min(int(height), size.height())
    x = max(0, min(round(center_x - width / 2), size.width() - width))
    y = max(0, min(round(center_y - height / 2), size.height() - height))
    return QRect(int(x), int(y), width, height)


def around(point, size):
    """Generous discovery window around the pointer, shifted inside the screen."""
    return _bounded(point.x(), point.y(), PROBE_WIDTH, PROBE_HEIGHT, size)


def zoom_factor(font_height, pixel_ratio=1.0):
    """Upscale small logical text until its captured glyphs reach a readable pixel height."""
    captured = max(1.0, font_height * pixel_ratio)
    return max(1, min(4, math.ceil(TARGET_GLYPH_HEIGHT / captured - 1e-6)))


def focus_rect(line, scope, size):
    """Second-pass capture sized from the measured height of the hovered text."""
    x, y, width, height = line.box
    height = max(1, height)
    if scope == "word":
        wanted_w = max(320, min(900, round(height * 28)))
        wanted_h = max(88, min(360, round(height * 4.8 + 16)))
    else:
        wanted_w = max(PROBE_WIDTH, min(2400, round(height * 44)))
        wanted_h = max(150, min(520, round(height * 3.4 + 28)))
    return _bounded(x + width / 2, y + height / 2, wanted_w, wanted_h, size)


def zoom_window(point, size):
    """Compact retry window used when the discovery pass finds no text under the pointer."""
    return _bounded(point.x(), point.y(), 440, 128, size)


def needs_refine(line, probe, zoom):
    if zoom > 1:
        return True
    x, y, width, height = line.box
    margin = max(8, min(32, height // 2))
    return (x - probe.x() <= margin or probe.x() + probe.width() - (x + width) <= margin
            or y - probe.y() <= margin or probe.y() + probe.height() - (y + height) <= margin)


def pick(lines, point, scope):
    # Require actual ink bounds, not just a line spanning two columns.
    hits=[]
    for row in lines:
        for i,part in enumerate(row.words):
            box=QRect(*part.box)
            dx=max(box.left()-point.x(),point.x()-box.right(),0)
            dy=max(box.top()-point.y(),point.y()-box.bottom(),0)
            if dx<=3 and dy<=3:
                hits.append(((dx*dx+dy*dy,abs(box.center().y()-point.y())),row,i))
    if not hits:
        return None
    _,row,index=min(hits,key=lambda item:item[0])
    parts=row.words
    word=parts[index]
    if scope=="word" and detect(word.text)=="en":
        text=word.text.strip(".,:;!?()[]{}<>\"'“”‘’…，。！？：；、")
        if any(ch.isalpha() for ch in text):
            return Line(text,word.box)
    left=right=index
    def joined(a,b):
        ax,_,aw,ah=a.box
        bx,_,_,bh=b.box
        return bx-(ax+aw)<=max(24,1.7*max(ah,bh))
    while left and joined(parts[left-1],parts[left]):
        left-=1
    while right+1<len(parts) and joined(parts[right],parts[right+1]):
        right+=1
    if left==0 and right==len(parts)-1:
        text=row.text
        box=row.box
    else:
        segment=parts[left:right+1]
        text=normal(" ".join(x.text for x in segment))
        region=QRect()
        for part in segment:
            region=region.united(QRect(*part.box))
        box=region.getRect()
    return Line(text,box) if any(ch.isalpha() for ch in text) else None


def placement(point, line, size, available):
    """Try below the line first, then above it, including monitors with negative origins."""
    x=point.x()-min(46,size.width()//3)
    y=max(line.bottom()+10,point.y()+23)
    if y+size.height()>available.bottom()+1:
        y=min(line.top()-10,point.y()-12)-size.height()
    return QPoint(max(available.left(),min(x,available.right()+1-size.width())),
                  max(available.top(),min(y,available.bottom()+1-size.height())))


class HoverTip(QWidget):
    def __init__(self):
        super().__init__(None,TOP|Qt.WindowTransparentForInput|Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.NoFocus)
        self.rows=[]

    def clear(self):
        self.hide()
        self.rows=[]
        self.original=self.title=self.hint=""

    def present(self,screen,point,box,p,original,body,title,hint=""):
        space=screen.availableGeometry().adjusted(8,8,-8,-8)
        self.small=QFont("Microsoft YaHei UI")
        self.small.setPixelSize(12)
        self.font_body=QFont(p["font"])
        self.font_body.setPixelSize(p["size"])
        self.font_body.setBold(p["weight"]=="bold")
        self.font_body.setItalic(p["weight"]=="italic")
        small=QFontMetrics(self.small)
        large=QFontMetrics(self.font_body)
        self.title=title
        self.hint=hint
        self.ink,self.paper=map(QColor,palette(p))
        self.ink.setAlphaF(p["text_alpha"]/100)
        self.paper.setAlphaF(p["back_alpha"]/100)
        self.dark=theme_is_dark(p["theme"])
        width=min(space.width()-32,460,max(188,small.horizontalAdvance(title+hint)+52,
                    min(360,small.horizontalAdvance(original)+4),large.horizontalAdvance(body)+4))
        self.original=small.elidedText(original,Qt.ElideRight,width)
        layout=QTextLayout(body,self.font_body)
        options=QTextOption()
        options.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        layout.setTextOption(options)
        layout.beginLayout()
        self.rows=[]
        self.step=large.height()+2
        self.start=57 if self.original else 34
        max_lines=max(1,min(8,(space.height()//2-self.start-20)//self.step))
        while (line:=layout.createLine()).isValid():
            line.setLineWidth(width)
            start=line.textStart()
            if len(self.rows)==max_lines-1:
                self.rows.append(large.elidedText(body[start:],Qt.ElideRight,width))
                break
            self.rows.append(body[start:start+line.textLength()].strip())
        layout.endLayout()
        size=QSize(width+32,self.start+self.step*len(self.rows)+12)
        self.setFixedSize(size)
        self.move(placement(point,box,size,space))
        self.update()
        self.show()

    def paintEvent(self,event):
        if not self.rows:
            return
        painter=QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(self.paper)
        painter.setPen(QPen(QColor("#627b83" if self.dark else "#9bbfba"),1))
        painter.drawRoundedRect(self.rect().adjusted(0,0,-1,-1),11,11)
        green="#7ee6cf" if self.dark else TEAL
        render(painter,"cursor",green,QRect(13,10,17,17))
        painter.setFont(self.small)
        painter.setPen(QColor(green))
        painter.drawText(35,23,self.title)
        painter.setPen(QColor("#c5d8dc" if self.dark else MID))
        painter.drawText(QRect(15,9,self.width()-30,19),Qt.AlignRight|Qt.AlignVCenter,self.hint)
        if self.original:
            painter.drawText(16,46,self.original)
        painter.setPen(self.ink)
        painter.setFont(self.font_body)
        for i,row in enumerate(self.rows):
            painter.drawText(QRect(16,self.start+i*self.step,self.width()-32,self.step),Qt.AlignLeft|Qt.AlignVCenter,row)
        painter.end()


class Hover:
    """One local OCR job per dwell. Never cache a bitmap or replay an obsolete result."""
    def __init__(self,c):
        self.c=c
        self.tip=HoverTip()
        self.timer=QTimer(c,interval=55)
        self.timer.timeout.connect(self.tick)
        self.hotkey=False
        self.screen=self.point=self.line=None
        self.result=""
        self.stamp=None
        self.sent=False
        self.copied_until=0
        self.refined=False
        self.candidate=None
        self.probe_rect=None
        self.pixel_ratio=1.0

    def reset(self):
        if self.point is not None:
            self.c.invalidate()
        self.tip.clear()
        if self.hotkey and self.c.native:
            self.c.native.enable_copy(False)
        self.hotkey=False
        self.screen=self.point=self.line=None
        self.result=""
        self.stamp=None
        self.sent=False
        self.copied_until=0
        self.refined=False
        self.candidate=None
        self.probe_rect=None
        self.pixel_ratio=1.0

    def pause(self):
        self.timer.stop()
        self.reset()

    def resume(self):
        self.reset()
        if not self.c.testing:
            exclude(self.c.ball)
            self.timer.start()

    def pointer(self):
        pos=QCursor.pos()
        screen=QApplication.screenAt(pos)
        stamp=latest_input()
        if (not screen or stamp is None or held() or self.c.dialog or QApplication.activeModalWidget()
            or QApplication.activePopupWidget() or self.c.menu.isVisible() or QToolTip.isVisible()
            or (self.c.ball.isVisible() and self.c.ball.geometry().adjusted(-4,-4,4,4).contains(pos))):
            return None
        return screen,pos,stamp

    def valid(self,sample):
        if sample is None or self.point is None:
            return False
        screen,pos,stamp=sample
        if screen!=self.screen or (pos-self.point).manhattanLength()>2:
            return False
        if stamp==self.stamp:
            return True
        # Allow a slight hand tremor. Input without movement may be scrolling or typing.
        if pos!=self.last_pos:
            self.last_pos=pos
            self.stamp=stamp
            return True
        if self.result and self.hotkey and (copy_modifiers() or time.monotonic()<self.copied_until):
            self.stamp=stamp
            return True
        return False

    def capture(self,rect):
        if self.c.testing:
            raise AssertionError("Real screen capture is disabled in self-tests")
        image=self.screen.grabWindow(0,*rect.getRect()).toImage()
        image.setDevicePixelRatio(1)
        return image

    def tick(self):
        if self.c.kind!="hover" or self.c.paused:
            return
        sample=self.pointer()
        if not self.valid(sample):
            if self.point is not None:
                self.reset()
            if sample:
                self.screen,self.point,self.stamp=sample
                self.last_pos=self.point
                self.since=time.monotonic()
            return
        if self.sent or (time.monotonic()-self.since)*1000<self.c.cfg["hover_ms"]:
            return
        self.sent=True
        local=self.point-self.screen.geometry().topLeft()
        rect=around(local,self.screen.size())
        image=self.capture(rect)
        if image.isNull():
            self.show("当前画面无法读取","悬停翻译")
            return
        source=self.c.pair()[0]
        self.refined=False
        self.candidate=None
        self.probe_rect=rect
        self.pixel_ratio=image.width()/max(1,rect.width())
        self.c.busy=True
        self.c.submit("hover_ocr",self.c.task,lambda:read_screen(image,source,rect.getRect(),True))

    def refine(self,job,rect,zoom):
        image=self.capture(rect)
        if image.isNull():
            return False
        if zoom>1:
            image=image.scaled(image.width()*zoom,image.height()*zoom,Qt.IgnoreAspectRatio,Qt.SmoothTransformation)
            image.setDevicePixelRatio(1)
        source=self.c.pair()[0]
        self.c.busy=True
        self.c.submit("hover_context",job,lambda:read_screen(image,source,rect.getRect(),True))
        return True

    def show(self,body,title,hint=""):
        original=self.line.text if self.line else ""
        rect=QRect(*self.line.box).translated(self.screen.geometry().topLeft()) if self.line else QRect(self.point,QSize(1,1))
        self.tip.present(self.screen,self.point,rect,self.c.cfg,original,body,title,hint)

    def handle(self,what,job,payload):
        if self.c.kind!="hover" or self.c.paused or job!=self.c.task:
            return
        self.c.busy=False
        if not self.valid(self.pointer()):
            self.reset()
            return
        if isinstance(payload,Exception):
            self.show(self.c.describe(payload),"悬停翻译")
            return
        src,dst=self.c.pair()
        if what in ("hover_ocr","hover_context"):
            local=self.point-self.screen.geometry().topLeft()
            scope=self.c.cfg["hover_scope"]
            line=pick(payload,local,scope)
            if what=="hover_ocr":
                self.candidate=line
                if not self.refined:
                    self.refined=True
                    if line is None:
                        if self.refine(job,zoom_window(local,self.screen.size()),3):
                            return
                    else:
                        zoom=zoom_factor(line.box[3],self.pixel_ratio)
                        if needs_refine(line,self.probe_rect,zoom):
                            if self.refine(job,focus_rect(line,scope,self.screen.size()),zoom):
                                return
            elif line is None:
                line=self.candidate
            if line is None:
                return
            self.line=line
            self.candidate=None
            title=heading(line.text,src,dst,self.c.cfg["ai_on"])
            if title is None:
                return
            self.title=title
            self.c.busy=True
            self.c.submit("hover_translation",job,lambda:self.c.translate_lines([line],src,dst,lambda:self.c.task==job))
            QTimer.singleShot(320,lambda:self.progress(job))
        elif payload:
            if self.c.native:
                self.hotkey=self.c.native.enable_copy(True)
            self.result=payload[0]
            self.show(self.result,self.title,self.c.hotkey_text("hover_copy")+" 复制" if self.hotkey else "")

    def progress(self,job):
        if (job==self.c.task and self.c.busy and self.c.kind=="hover" and not self.c.paused
                and self.line and self.valid(self.pointer())):
            self.show("正在翻译…",self.title)

    def copy(self):
        if self.result and self.tip.isVisible() and self.c.kind=="hover" and not self.c.paused:
            sample=self.pointer()
            if sample is None or sample[0]!=self.screen or (sample[1]-self.point).manhattanLength()>2:
                return
            self.c.app.clipboard().setText(self.result)
            self.copied_until=time.monotonic()+1.1
            self.show(self.result,self.title,"已复制")
