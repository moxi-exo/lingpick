import ctypes
from PySide6.QtCore import Qt, QRect, QRectF, QPoint, QSize, QTimer
from PySide6.QtGui import (QColor, QPixmap, QPainter, QPen, QFont, QFontMetrics, QCursor, QPainterPath,
                           QRegion, QImage)
from PySide6.QtWidgets import QWidget, QLabel, QPlainTextEdit, QApplication, QComboBox
from design import box, label, card, button, Direction, combo, TEAL
from desktop import style_text, palette
from packs import LANG
from quick import BALL_CLICKS
from pet_frames import frame_files, frame_pixmap
from collections import deque
FRAME_CACHE_LIMIT = 384 * 1024 * 1024

TOP = Qt.Tool | Qt.WindowStaysOnTopHint | Qt.FramelessWindowHint


def exclude(w):
    """Ask DWM to omit our control surfaces from the screen capture."""
    fn = ctypes.windll.user32.SetWindowDisplayAffinity
    return bool(fn(ctypes.c_void_p(int(w.winId())),0x11))


def limited(pos,size,screen=None):
    screen = screen or QApplication.screenAt(pos + QPoint(size.width()//2,size.height()//2)) or QApplication.primaryScreen()
    g = screen.availableGeometry()
    return QPoint(max(g.x(), min(pos.x(),g.right()-size.width()+1)),
                  max(g.y(), min(pos.y(),g.bottom()-size.height()+1)))


class Ball(QWidget):
    def __init__(self,c):
        super().__init__(None,TOP | Qt.WindowDoesNotAcceptFocus)
        self.c=c
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setCursor(Qt.PointingHandCursor)
        self.anchor=None
        self.frames=[]
        self.frame_paths=[]
        self.frame_order=deque()
        self.frame_index=0
        self.frame_assets=None
        self.frame_render_side=None
        self.warm_queue=deque()
        self.anim_timer=QTimer(self)
        self.anim_timer.timeout.connect(self.advance_frame)
        self.warm_timer=QTimer(self)
        self.warm_timer.setInterval(10)
        self.warm_timer.timeout.connect(self.warm_next_frame)
        self.reload_timer=QTimer(self)
        self.reload_timer.setSingleShot(True)
        self.reload_timer.timeout.connect(self.reload_pet_frames)
        self.refresh()
        g = QApplication.primaryScreen().availableGeometry()
        x,y = c.cfg.get("ball_xy") or (g.right()-self.width()-18,g.center().y())
        self.move(limited(QPoint(x,y),self.size()))

    def frame_cache_size(self):
        side=max(16,int(self.frame_render_side or self.c.cfg["diameter"]))
        per_frame=max(1,(side*3)**2*4)
        return max(2,min(len(self.frame_paths),FRAME_CACHE_LIMIT//per_frame))

    def ensure_frame(self,index):
        if not self.frame_paths:
            return None
        index=index%len(self.frame_paths)
        pix=self.frames[index]
        if pix is None:
            pix=frame_pixmap(self.frame_paths[index],self.frame_render_side or self.c.cfg["diameter"])
            if pix is None:
                return None
            self.frames[index]=pix
        if index in self.frame_order:
            self.frame_order.remove(index)
        self.frame_order.append(index)
        limit=self.frame_cache_size()
        while len(self.frame_order)>limit:
            old=self.frame_order.popleft()
            if old!=index:
                self.frames[old]=None
        return pix

    def warm_next_frame(self):
        while self.warm_queue:
            index=self.warm_queue.popleft()
            if self.frames[index] is None:
                self.ensure_frame(index)
                break
        if not self.warm_queue:
            self.warm_timer.stop()

    def start_warm_cache(self,skip):
        self.warm_timer.stop()
        self.warm_queue=deque(i for i in range(len(self.frame_paths)) if i not in skip)
        if self.warm_queue:
            self.warm_timer.start()

    def advance_frame(self):
        if len(self.frame_paths)>1:
            self.frame_index=(self.frame_index+1)%len(self.frame_paths)
            pix=self.ensure_frame(self.frame_index)
            if pix is not None:
                self.pix=pix
            self.update()

    def reset_frame_cache(self,side):
        self.warm_timer.stop()
        self.warm_queue.clear()
        self.frame_render_side=side
        self.frames=[None]*len(self.frame_paths)
        self.frame_order.clear()
        if not self.frame_paths:
            return None
        index=self.frame_index%len(self.frame_paths)
        pix=self.ensure_frame(index)
        self.start_warm_cache({index})
        return pix

    def reload_pet_frames(self):
        cfg=self.c.cfg
        if cfg.get("ball_mode")!="png":
            return
        pix=self.reset_frame_cache(cfg["diameter"])
        if pix is not None:
            self.pix=pix
        else:
            self.pix=self.c.ball_image()
            self.setFixedSize(self.pix.deviceIndependentSize().toSize())
        self.sync_pet_timer()
        self.update()
        if hasattr(self.c,"desk") and hasattr(self.c.desk,"preview"):
            self.c.desk.preview()

    def sync_pet_timer(self):
        fps=max(1,self.c.cfg.get("pet_fps",12))
        self.anim_timer.setInterval(max(16,round(1000/fps)))
        if len(self.frame_paths)>1 and not self.anim_timer.isActive():
            self.anim_timer.start()
        elif len(self.frame_paths)<=1:
            self.anim_timer.stop()

    def load_pet_frames(self):
        cfg=self.c.cfg
        assets=cfg.get("pet_dir","")
        if assets!=self.frame_assets:
            self.frame_assets=assets
            self.frame_paths=frame_files(assets)
            self.frame_index=0
            self.warm_timer.stop()
            self.reload_timer.stop()
            pix=self.reset_frame_cache(cfg["diameter"])
            if pix is not None:
                self.pix=pix
        elif self.frame_render_side!=cfg["diameter"] and self.frame_paths:
            self.warm_timer.stop()
            self.warm_queue.clear()
            self.reload_timer.start(160)
        self.sync_pet_timer()

    def refresh(self):
        badge=("pause" if self.c.paused else "cursor") if self.c.kind=="hover" else self.c.minimized
        if self.c.kind=="hover":
            action="悬停已暂停，点击继续" if self.c.paused else "悬停翻译中，点击暂停"
        elif self.c.minimized:
            action="点击恢复窗口"
        elif self.c.folded:
            action="点击展开工具栏"
        elif self.c.kind:
            action="点击最小化到悬浮球"
        else:
            click=self.c.cfg.get("ball_click","quick")
            if click=="quick":
                action="点击打开快捷功能"
            elif click=="none":
                action="拖动移动悬浮球"
            else:
                action="点击"+BALL_CLICKS.get(click,"打开快捷功能")
        self.setToolTip(action+"  ·  右键打开快捷面板")
        cfg=self.c.cfg
        if cfg.get("ball_mode")=="png":
            self.load_pet_frames()
            if self.frame_paths:
                pix=self.frames[self.frame_index%len(self.frame_paths)]
                if pix is None:
                    pix=self.ensure_frame(self.frame_index)
                if pix is not None:
                    self.pix=pix
                    self.setFixedSize(cfg["diameter"],cfg["diameter"])
                    self.setWindowOpacity(cfg["opacity"]/100)
                    self.update()
                    return
            self.frame_assets=None
        else:
            self.anim_timer.stop()
            self.warm_timer.stop()
            self.reload_timer.stop()
            self.warm_queue.clear()
            self.frames=[]
            self.frame_paths=[]
            self.frame_order.clear()
            self.frame_assets=None
            self.frame_render_side=None
        self.pix=self.c.ball_image(badge)
        self.setFixedSize(self.pix.deviceIndependentSize().toSize())
        self.setWindowOpacity(cfg["opacity"]/100)
        self.update()

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        if self.c.cfg.get("ball_mode")=="png" and self.frame_paths:
            pix=self.frames[self.frame_index%len(self.frame_paths)]
            if pix is None:
                pix=self.ensure_frame(self.frame_index)
            if pix is not None:
                size=pix.deviceIndependentSize()
                scale=min(self.width()/max(1,size.width()),self.height()/max(1,size.height()))
                w,h=size.width()*scale,size.height()*scale
                p.drawPixmap(round((self.width()-w)/2),round((self.height()-h)/2),round(w),round(h),pix)
            else:
                p.drawPixmap(0,0,self.pix)
        else:
            p.drawPixmap(0,0,self.pix)
        p.end()

    def mousePressEvent(self,event):
        if event.button()==Qt.RightButton:
            self.c.show_quick()
        elif event.button()==Qt.LeftButton:
            self.anchor=event.globalPosition().toPoint()
            self.start=self.pos()
            self.drag=False

    def mouseMoveEvent(self,event):
        if self.anchor is None:
            return
        delta=event.globalPosition().toPoint()-self.anchor
        if self.drag or delta.manhattanLength()>=5:
            self.drag=True
            self.move(limited(self.start+delta,self.size()))

    def mouseReleaseEvent(self,event):
        if event.button()!=Qt.LeftButton or self.anchor is None:
            return
        self.anchor=None
        if self.drag:
            self.c.set_option("ball_xy",[self.x(),self.y()])
        else:
            self.c.ball_tap()


def points(r):
    return [r.topLeft(),QPoint(r.center().x(),r.top()),r.topRight(),QPoint(r.right(),r.center().y()),
            r.bottomRight(),QPoint(r.center().x(),r.bottom()),r.bottomLeft(),QPoint(r.left(),r.center().y())]


def adjusted(start, pos, handle, bounds):
    """Move or resize an existing rect. Keep its opposite corner fixed."""
    r=QRect(start)
    x,y=pos.x(),pos.y()
    if handle in [0,6,7]:
        r.setLeft(min(x,r.right()-11))
    if handle in [2,3,4]:
        r.setRight(max(x,r.left()+11))
    if handle in [0,1,2]:
        r.setTop(min(y,r.bottom()-11))
    if handle in [4,5,6]:
        r.setBottom(max(y,r.top()+11))
    return r.intersected(bounds)


class Selector(QWidget):
    def __init__(self,c):
        super().__init__(None,TOP)
        self.c=c
        self.image=QImage()
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)
        self.panel=card("sheet")
        self.panel.setParent(self)
        row=box(self.panel,False,5,8)
        self.hint=label("","muted")
        self.accept=button("翻译  ↵",self.confirm,"primary")
        row.addWidget(self.hint)
        row.addWidget(self.accept)
        row.addWidget(button("",c.stop,"flat","close","取消  Esc"))

    def begin(self,screen,img,mode,initial=None):
        self.image=img
        self.mode=mode
        self.rect_sel=QRect(initial) if initial is not None else QRect()
        self.anchor=None
        self.setGeometry(screen.geometry())
        self.panel.setVisible(True)
        self.place()
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()
        self.update()

    def closeEvent(self,event):
        self.c.stop()
        event.accept()

    def valid(self):
        return self.rect_sel.width()>=12 and self.rect_sel.height()>=12

    def place(self):
        self.accept.setEnabled(self.valid())
        if self.valid():
            self.hint.setText("拖动选区或边角")
        else:
            self.hint.setText(("框选连续翻译区域" if self.mode=="region" else "拖动鼠标框选文字")+"   ·   Esc 取消")
        self.panel.adjustSize()
        h=self.panel.height()
        r=self.rect_sel
        x=(r.center().x() if self.valid() else self.width()//2)-self.panel.width()//2
        y=r.bottom()+14 if self.valid() else 38
        if y+h>self.height()-8:
            y=r.top()-h-14
        self.panel.move(max(6,min(self.width()-self.panel.width()-6,x)),max(6,y))
        self.panel.show()

    def boundary(self):
        path=QPainterPath()
        if self.rect_sel.isValid():
            path.addRect(QRectF(self.rect_sel))
        return path

    def paintEvent(self,event):
        p=QPainter(self)
        p.drawImage(self.rect(),self.image)
        p.setRenderHint(QPainter.Antialiasing)
        outside=QPainterPath()
        outside.addRect(QRectF(self.rect()))
        edge=self.boundary()
        p.fillPath(outside.subtracted(edge),QColor(8,24,33,110))
        p.setPen(QPen(QColor("#37edca"),2))
        p.drawPath(edge)
        if self.valid():
            p.setBrush(QColor("white"))
            p.setPen(QPen(QColor(TEAL),1.5))
            for point in points(self.rect_sel):
                p.drawEllipse(point,5,5)
        p.end()

    def hit(self,pos):
        if not self.valid():
            return -1
        for i,p in enumerate(points(self.rect_sel)):
            if (pos-p).manhattanLength()<=12:
                return i
        return 8 if self.rect_sel.contains(pos) else -1

    def mousePressEvent(self,event):
        if event.button()==Qt.RightButton:
            self.c.stop()
            return
        self.anchor=event.position().toPoint()
        self.handle=self.hit(self.anchor)
        self.original=QRect(self.rect_sel)
        self.panel.hide()
        if self.handle==-1:
            self.rect_sel=QRect()
        self.update()

    def mouseMoveEvent(self,event):
        p=event.position().toPoint()
        p=QPoint(max(0,min(self.width()-1,p.x())),max(0,min(self.height()-1,p.y())))
        if self.anchor is None:
            h=self.hit(p)
            self.setCursor(Qt.CrossCursor if h<0 else Qt.SizeAllCursor if h==8 else
                [Qt.SizeFDiagCursor,Qt.SizeVerCursor,Qt.SizeBDiagCursor,Qt.SizeHorCursor][h%4])
            return
        if self.handle==8:
            r=self.original.translated(p-self.anchor)
            r.moveTo(max(0,min(self.width()-r.width(),r.left())), max(0,min(self.height()-r.height(),r.top())))
            self.rect_sel=r
        elif self.handle!=-1:
            self.rect_sel=adjusted(self.original,p,self.handle,self.rect())
        else:
            self.rect_sel=QRect(self.anchor,p).normalized()
        self.update()

    def mouseReleaseEvent(self,event):
        if self.anchor is None:
            return
        self.mouseMoveEvent(event)
        self.anchor=None
        self.place()
        self.update()

    def keyPressEvent(self,event):
        if event.key()==Qt.Key_Escape:
            self.c.stop()
        elif event.key() in [Qt.Key_Return,Qt.Key_Enter]:
            self.confirm()

    def confirm(self):
        if self.valid():
            self.hide()
            frame=self.image
            self.image=QImage()
            self.c.selected(frame,self.rect_sel)


class InPlace(QWidget):
    def __init__(self):
        super().__init__(None, TOP|Qt.WindowTransparentForInput|Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.segments=[]

    def display(self,screen,lines,words,prefs):
        self.setGeometry(screen.geometry())
        self.segments=[(QRect(*line.box),out) for line,out in zip(lines,words) if line.box and out!=line.text]
        self.p=prefs
        if not self.segments:
            self.hide()
            return
        self.show()
        self.update()

    def paintEvent(self,event):
        painter=QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        p=self.p
        ink,paper=map(QColor,palette(p))
        ink.setAlphaF(p["text_alpha"]/100)
        paper.setAlphaF(p["back_alpha"]/100)
        font=QFont(p["font"])
        font.setBold(p["weight"]=="bold")
        font.setItalic(p["weight"]=="italic")
        for rect,text in self.segments:
            w=min(self.width()-rect.x(),max(42,rect.width()+6))
            font.setPixelSize(max(10,min(p["size"],int(rect.height()*1.04))))
            metrics=QFontMetrics(font)
            while metrics.horizontalAdvance(text)>w-4 and font.pixelSize()>10:
                font.setPixelSize(font.pixelSize()-1)
                metrics=QFontMetrics(font)
            painter.setFont(font)
            r=QRect(max(0,rect.x()-3),rect.center().y()-max(metrics.height(),rect.height())//2,w,max(rect.height()+3,metrics.height()+1))
            painter.setPen(Qt.NoPen)
            painter.setBrush(paper)
            painter.drawRoundedRect(r,3,3)
            painter.setPen(ink)
            painter.drawText(r.adjusted(2,0,-1,0),Qt.AlignLeft | Qt.AlignVCenter,metrics.elidedText(text,Qt.ElideRight,w-3))
        painter.end()


class Grip(QLabel):
    def __init__(self):
        super().__init__("  圈译")
        self.setObjectName("section")
        self.setCursor(Qt.SizeAllCursor)
        self.setToolTip("按住这里拖动窗口")
        self.delta=None

    def mousePressEvent(self,event):
        self.delta=event.globalPosition().toPoint()-self.window().pos()

    def mouseMoveEvent(self,event):
        if self.delta is not None:
            self.window().move(limited(event.globalPosition().toPoint()-self.delta,self.window().size()))

    def mouseReleaseEvent(self,event):
        self.delta=None


class Panel(QWidget):
    def __init__(self,c):
        super().__init__(None,TOP)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.c=c
        stack=box(self,True,0,0)
        shell=card("sheet")
        stack.addWidget(shell)
        area=box(shell,True,8,12)
        top=box(None,False,3)
        self.grip=Grip()
        top.addWidget(self.grip,1)
        self.gear=button("",lambda:c.open_desk(2),"flat","gear","更多设置和语言包")
        top.addWidget(self.gear)
        top.addWidget(button("",c.minimize,"flat","minus","最小化到悬浮球"))
        self.close_button=button("",c.stop,"flat","close","结束并关闭  "+c.hotkey_text("stop"))
        top.addWidget(self.close_button)
        area.addLayout(top)
        self.direction=Direction(True)
        self.direction.changed.connect(c.languages)
        self.direction.exchange.connect(c.swap)
        area.addWidget(self.direction)
        self.status=label("","status",True)
        area.addWidget(self.status)
        self.original=QPlainTextEdit()
        self.original.setReadOnly(True)
        self.original.setFixedHeight(64)
        self.original.setStyleSheet("font-size:14px;color:#5f7178;")
        self.original.setPlaceholderText("等待原文…")
        area.addWidget(self.original)
        self.result=QPlainTextEdit()
        self.result.setReadOnly(True)
        self.result.setPlaceholderText("等待译文…")
        area.addWidget(self.result)
        footer=box(None,False,5)
        self.change=button("原位显示",c.toggle_mode,"tiny")
        self.compare=button("原文",c.compare,"tiny")
        self.compare.setCheckable(True)
        self.refresh=button("",c.retry,"flat","refresh","重试或刷新")
        self.adjust=button("",c.adjust,"flat","area","调整选区")
        self.play=button("暂停",c.pause_toggle,"tiny")
        self.copy=button("  复制",lambda:c.copy(self.result),"soft","copy")
        for w in [self.change,self.compare,self.refresh,self.adjust,self.play]:
            footer.addWidget(w)
        footer.addStretch()
        footer.addWidget(self.copy)
        area.addLayout(footer)
        self.setFixedWidth(430)
        self.autofold=QTimer(self,singleShot=True,interval=4500)
        self.autofold.timeout.connect(c.auto_fold)
        self.setMouseTracking(True)

    def closeEvent(self,event):
        self.c.stop()
        event.accept()

    def setup(self):
        c=self.c
        audio=c.kind=="audio"
        src=self.direction.left
        for i in range(src.count()):
            src.model().item(i).setEnabled(not audio or src.itemData(i) in ["en","zh"])
        self.grip.setText("  "+{"box":"框选翻译","region":"固定区域","audio":"音频字幕"}[c.kind])
        self.compare.setVisible(not audio)
        self.change.setVisible(not audio)
        self.play.setVisible(c.is_live())
        self.adjust.setVisible(c.kind in ("box","region"))
        self.refresh.setVisible(not audio)
        self.compare.setChecked(False)
        self.result.clear()
        self.original.clear()
        self.copy.setEnabled(False)
        self.layout_mode()

    def layout_mode(self):
        c=self.c
        compact=c.inline()
        self.change.setText("悬浮窗口" if compact else "原位显示")
        self.play.setText("继续" if c.paused else "暂停")
        self.result.setVisible(not compact)
        self.original.setVisible(not compact and (c.kind=="audio" or self.compare.isChecked()))
        self.result.setFixedHeight(92 if c.kind=="audio" else 146)
        style_text(self.result,c.cfg)
        self.adjustSize()
        if self.isVisible():
            self.move(limited(self.pos(),self.size()))
        self.autofold.stop()
        if compact and not c.paused and c.words and not self.compare.isChecked():
            self.autofold.start()

    def reveal(self,place=False):
        self.layout_mode()
        if place:
            g=self.c.screen.availableGeometry()
            point=QPoint(g.right()-self.width()-24,g.bottom()-self.height()-28)
            if self.c.kind=="audio":
                point.setX(g.center().x()-self.width()//2)
            elif self.c.area is not None and self.c.kind in ("box","region"):
                r=self.c.area.translated(self.c.screen.geometry().topLeft())
                point=QPoint(r.left(),r.bottom()+15)
                if point.y()+self.height()>g.bottom():
                    point.setY(r.top()-self.height()-15)
            self.move(limited(point,self.size(),self.c.screen))
        self.show()
        self.raise_()

    def keyPressEvent(self,event):
        if event.key()==Qt.Key_Escape:
            self.c.stop()
        else:
            super().keyPressEvent(event)
