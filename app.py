"""圈译 for Windows. GUI thread owns all windows, capture requests and session state."""
import json
import os
import sys
import re
import threading
import traceback
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QObject, Signal, QRect, QSignalBlocker
from PySide6.QtGui import QCursor, QIcon, QImage
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu, QMessageBox, QFileDialog
from design import STYLE, UI_THEMES, orb_pix, set_value, style_sheet
from desktop import Desk, SHAPES, COLORS, BALL_STYLES, BALL_MODES, THEMES, HOVER_SCOPES, HOVER_DELAYS
from pet_frames import frame_files, frame_pixmap
from i18n import set_language, tr, LANGUAGES
from hover import Hover
from overlays import Panel, Ball, InPlace, Selector, exclude, limited
from packs import ROOT, DATA, LANG, Notice, install_pair
from engines import (Line, read_screen, translate, detect, swapped, listen, ocr_label, custom_ocr_entries,
                     install_ocr_model, set_custom_ocr, remove_custom_ocr)
from ai import translate_ai, ping as ai_ping
from quick import QuickPanel, QUICK_ACTIONS, BALL_CLICKS
from win32 import Native, latest_input, held
from hotkeys import DEFAULTS as DEFAULT_HOTKEYS, ACTIONS as HOTKEY_ACTIONS, LABELS as HOTKEY_LABELS, normalize as normalize_hotkey, normalize_hotkeys, display as hotkey_display

DEFAULT = dict(src="auto",dst="zh",voice_src="en",voice_dst="zh",mode="popup",
               theme="light",font="Microsoft YaHei UI",weight="normal",size=19,text_alpha=100,
               back_alpha=94,shape="area",ball_style="gradient",diameter=54,opacity=92,ball=True,ball_xy=None,
               color="#007c71",ball_color2="#44c7b8",ball_glyph="#ffffff",ball_text="译",
               ball_mode="icon",pet_dir="",pet_fps=12,
               ui_theme="mint",ui_accent="#007c71",ui_bg="#f4f7f8",ui_surface="#ffffff",ui_text="#172e33",
               language="system",consent=False,hover_consent=False,hover_scope="line",hover_ms=500,
               ai_on=False,ai_url="https://api.openai.com/v1",ai_model="gpt-4o-mini",ai_key="",
               ball_click="quick",ball_buttons=list(QUICK_ACTIONS),hotkeys=dict(DEFAULT_HOTKEYS))


def configuration():
    result=DEFAULT.copy()
    try:
        saved=json.loads((DATA/"prefs.json").read_text("utf8"))
        if not isinstance(saved,dict):
            return result
        for key,value in saved.items():
            if key in result and type(value)==type(DEFAULT[key]):
                result[key]=value
        if isinstance(saved.get("ball_xy"),list) and len(saved["ball_xy"])==2 and all(type(x)==int and abs(x)<100000 for x in saved["ball_xy"]):
            result["ball_xy"]=saved["ball_xy"]
        for key,valid in dict(src=LANG,dst=list(LANG)[1:],voice_src=["en","zh"],voice_dst=list(LANG)[1:],
                              hover_scope=HOVER_SCOPES,hover_ms=HOVER_DELAYS,
                              mode=["popup","inline"],shape=SHAPES,ball_style=BALL_STYLES,ball_mode=BALL_MODES,theme=THEMES,
                              ui_theme=[*UI_THEMES,"custom"],language=LANGUAGES,ball_click=BALL_CLICKS).items():
            if result[key] not in valid:
                result[key]=DEFAULT[key]
        for key in ("color","ball_color2","ball_glyph","ui_accent","ui_bg","ui_surface","ui_text"):
            if not isinstance(result.get(key),str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",result[key]):
                result[key]=DEFAULT[key]
        if not isinstance(result.get("ball_text"),str) or not 1<=len(result["ball_text"].strip())<=4:
            result["ball_text"]=DEFAULT["ball_text"]
        else:
            result["ball_text"]=result["ball_text"].strip()
        result["pet_fps"]=min(30,max(1,result.get("pet_fps",12)))
        if not isinstance(result.get("pet_dir"),str):
            result["pet_dir"]=""
        buttons=result.get("ball_buttons")
        if (not isinstance(buttons,list) or
                any(not isinstance(key,str) or key not in QUICK_ACTIONS for key in buttons)):
            result["ball_buttons"]=list(QUICK_ACTIONS)
        else:
            result["ball_buttons"]=list(dict.fromkeys(buttons))
        for key,low,high in [("diameter",36,480),("opacity",20,100),("size",12,36),("text_alpha",25,100),("back_alpha",0,100)]:
            result[key]=min(high,max(low,result[key]))
        result["hotkeys"]=normalize_hotkeys(result.get("hotkeys"))
    except (OSError,ValueError):
        pass
    return result


def crop(img,rect,screen_size):
    sx=img.width()/screen_size.width()
    sy=img.height()/screen_size.height()
    r=QRect(round(rect.x()*sx),round(rect.y()*sy),round(rect.width()*sx),round(rect.height()*sy))
    return img.copy(r)


def signature(image):
    q=image.scaled(160,96,Qt.IgnoreAspectRatio,Qt.SmoothTransformation).convertToFormat(QImage.Format_Grayscale8)
    return bytes(q.constBits())


class Control(QObject):
    event=Signal(str,int,object)
    def __init__(self,app,testing=False):
        super().__init__()
        self.app=app
        self.testing=testing
        self.cfg=DEFAULT.copy() if testing else configuration()
        set_language("zh" if testing else self.cfg.get("language","system"))
        self.work=ThreadPoolExecutor(max_workers=1,thread_name_prefix="local")
        self.event.connect(self.handle, Qt.QueuedConnection)
        self.installing=False
        self.ai_testing=False
        self.kind=""
        self.folded=self.minimized=self.paused=self.dialog=False
        self.task=self.manual_id=self.ear_id=self.session=0
        self.lines=[]
        self.words=[]
        self.area=self.screen=None
        self.voice_stop=None
        self.last_input=None
        self.wait_since=None
        self.last_frame=None
        self.next_check=0
        self.pending_audio=None
        self.busy=False
        self.settings_timer=QTimer(self,singleShot=True,interval=240)
        self.settings_timer.timeout.connect(self.save)
        self.poll=QTimer(self,interval=120)
        self.poll.timeout.connect(self.tick)
        self._ball_icon_cache=(None,None)
        self.ball=Ball(self)
        self.panel=Panel(self)
        self.overlay=InPlace()
        self.selector=Selector(self)
        self.hover=Hover(self)
        self.desk=Desk(self)
        self.quick=QuickPanel(self)
        self.menu=QMenu()
        self.menu.aboutToShow.connect(self.build_menu)
        self.tray=None
        self.native=None
        self.sync_languages()
        self.input_changed()
        if not testing:
            self.tray=QSystemTrayIcon(app.windowIcon(),self)
            self.tray.setToolTip("圈译  ·  单击打开工作台")
            self.tray.setContextMenu(self.menu)
            self.tray.activated.connect(self.tray_clicked)
            self.tray.show()
            self.native=Native(self)
            app.installNativeEventFilter(self.native)
            self.desk.hover_key.setVisible("hover" in self.native.registered.values())
            app.screenRemoved.connect(lambda _:self.stop())
            for screen in app.screens():
                screen.geometryChanged.connect(lambda _:self.stop())
            self.open_desk(0)
            self.sync_ball()
        self.refresh_hotkey_labels()

    def tray_clicked(self,why):
        if why==QSystemTrayIcon.Trigger:
            self.open_desk(0)

    def hotkey_text(self,action):
        return hotkey_display(self.cfg["hotkeys"].get(action,DEFAULT_HOTKEYS[action]))

    def hotkey_compact(self,action):
        return self.hotkey_text(action).replace(" ","")

    def build_menu(self):
        self.menu.clear()
        def item(title,call):
            self.menu.addAction(tr(title)).triggered.connect(lambda checked=False:call())
        item("全部功能快捷按钮",self.show_quick)
        self.menu.addSeparator()
        if self.kind=="hover":
            item("继续悬停翻译" if self.paused else "暂停悬停翻译",self.hover_pause)
            item("结束悬停翻译\t"+self.hotkey_compact("hover"),self.stop)
            item("悬停设置与语种",lambda:self.open_desk(0))
            self.menu.addSeparator()
        elif self.kind:
            item("恢复翻译" if self.minimized or self.folded else "最小化到球",
                 self.ball_tap if self.minimized or self.folded else self.minimize)
            item("结束当前任务\t"+self.hotkey_compact("stop"),self.stop)
            self.menu.addSeparator()
        if self.kind!="hover":
            item("悬停翻译\t"+self.hotkey_compact("hover"),lambda:self.start("hover"))
        for mode,desc in [("box","框选翻译\t"+self.hotkey_compact("box")),("region","固定区域连续翻译"),("audio","音频字幕")]:
            item(desc,lambda m=mode:self.start(m))
        self.menu.addSeparator()
        item("翻译工作台",lambda:self.open_desk(0))
        item("外观与显示",lambda:self.open_desk(2))
        item("语言包",lambda:self.open_desk(3))
        item("AI 翻译",lambda:self.open_desk(5))
        item("隐藏悬浮球" if self.cfg["ball"] else "显示悬浮球",lambda:self.set_option("ball",not self.cfg["ball"]))
        item("退出圈译",self.quit)

    def show_quick(self):
        if self.quick.isVisible():
            self.quick.hide()
        else:
            self.quick.show_panel()

    def open_desk(self,index):
        self.quick.hide()
        if self.kind=="hover":
            if not self.paused:
                self.hover_pause()
        elif self.kind and not self.minimized:
            if self.selector.isVisible():
                self.stop()
            else:
                self.minimize()
        self.desk.select(index)
        self.desk.showNormal()
        self.desk.raise_()
        self.desk.activateWindow()

    def begin_hotkey_capture(self):
        if self.native:
            self.native.suspend()

    def end_hotkey_capture(self):
        if self.native:
            self.native.resume()

    def apply_hotkeys(self,proposed,message):
        failures=[]
        if self.native:
            accepted,failures,_=self.native.apply_hotkeys(proposed)
        else:
            accepted=normalize_hotkeys(proposed)
        self.cfg["hotkeys"]=accepted
        self.settings_timer.start()
        self.refresh_hotkey_labels()
        if failures:
            detail="、".join(f"{HOTKEY_LABELS[action]}（{hotkey_display(combo)}）" for action,combo in failures)
            self.desk.hotkey_state.setText("无法注册 "+detail+"，可能已被其他程序占用，已保留原快捷键。")
            return False
        self.desk.hotkey_state.setText(message)
        return True

    def set_hotkey(self,action,combo):
        if action not in HOTKEY_ACTIONS:
            return False
        try:
            target=normalize_hotkey(combo)
        except ValueError as exc:
            self.desk.hotkey_state.setText(str(exc))
            return False
        current=normalize_hotkeys(self.cfg.get("hotkeys"))
        for other in HOTKEY_ACTIONS:
            if other!=action and current[other]==target:
                self.desk.hotkey_state.setText(f"该组合已用于「{HOTKEY_LABELS[other]}」，请先为它设置其他快捷键。")
                self.desk.refresh_hotkeys()
                return False
        proposed=dict(current)
        proposed[action]=target
        return self.apply_hotkeys(proposed,f"{HOTKEY_LABELS[action]} 已设为 {hotkey_display(target)}。")

    def reset_hotkeys(self):
        return self.apply_hotkeys(dict(DEFAULT_HOTKEYS),"快捷键已恢复为默认设置。")

    def refresh_hotkey_labels(self):
        self.desk.refresh_hotkeys()
        stop=self.hotkey_text("stop")
        self.panel.close_button.setToolTip("结束并关闭  "+stop)
        self.panel.close_button.setAccessibleName("结束并关闭  "+stop)
        if self.native:
            self.desk.hover_key.setVisible("hover" in self.native.registered.values())
        else:
            self.desk.hover_key.setVisible(True)

    def save(self):
        if self.testing:
            return
        try:
            DATA.mkdir(parents=True,exist_ok=True)
            tmp=DATA/"prefs.tmp"
            tmp.write_text(json.dumps(self.cfg,ensure_ascii=False),"utf8")
            tmp.replace(DATA/"prefs.json")
        except OSError:
            self.desk.message.setText("当前设置无法保存，请检查用户文件夹权限。")

    def apply_interface_theme(self):
        self.app.setStyleSheet(style_sheet(self.cfg))
        if hasattr(self.desk,"refresh_ui_theme"):
            self.desk.refresh_ui_theme()

    def set_ui_preset(self,code):
        if code in UI_THEMES:
            _,accent,bg,surface,text=UI_THEMES[code]
            self.cfg.update(ui_theme=code,ui_accent=accent,ui_bg=bg,ui_surface=surface,ui_text=text)
        else:
            self.cfg["ui_theme"]="custom"
        self.settings_timer.start()
        self.apply_interface_theme()

    def set_ui_color(self,key,name):
        if key not in ("ui_accent","ui_bg","ui_surface","ui_text"):
            return
        self.cfg[key]=name
        self.cfg["ui_theme"]="custom"
        self.settings_timer.start()
        self.apply_interface_theme()

    def set_option(self,key,value):
        self.cfg[key]=value
        self.settings_timer.start()
        if key.startswith("ui_"):
            self.apply_interface_theme()
        if key=="ball":
            with QSignalBlocker(self.desk.ball_toggle):
                self.desk.ball_toggle.setChecked(value)
            self.sync_ball()
        elif key=="ball_click":
            set_value(self.desk.ball_click,value)
            self.ball.refresh()
        elif key=="ball_buttons":
            self.desk.sync_quick_checks()
            if self.quick.isVisible():
                self.quick.rebuild()
        elif key=="mode":
            set_value(self.desk.mode,value)
            self.panel.compare.setChecked(False)
            self.render()
        elif key in ("hover_scope","hover_ms"):
            self.hover.reset()
        elif key.startswith("ai_"):
            if key!="ai_on" and not self.ai_testing:
                self.desk.ai_status.setText("")
            self.desk.refresh_ai()
            if key=="ai_on":
                self.input_changed()
        elif key not in ("ball_xy","consent","hover_consent"):
            self.desk.preview()
            self.ball.refresh()
            self.ball.move(limited(self.ball.pos(),self.ball.size()))
            if hasattr(self.desk,"update_pet_note"):
                self.desk.update_pet_note()
            self.render()

    def ball_image(self,badge=False):
        p=self.cfg
        if p.get("ball_mode")=="png":
            ball=getattr(self,"ball",None)
            if ball is not None:
                for frame in getattr(ball,"frames",[]):
                    if frame is not None:
                        return frame
            files=frame_files(p.get("pet_dir",""))
            if files:
                frame=frame_pixmap(files[0],p["diameter"])
                if frame is not None:
                    return frame
        key=(p["shape"],p["diameter"],p["color"],badge,p.get("ball_style","gradient"),
             p.get("ball_color2"),p.get("ball_glyph","#ffffff"),p.get("ball_text","译"))
        if self._ball_icon_cache[0]==key:
            return self._ball_icon_cache[1]
        pix=orb_pix(*key[:4],style=key[4],secondary=key[5],glyph_color=key[6],text=key[7],scale=3)
        self._ball_icon_cache=(key,pix)
        return pix

    def sync_ball(self):
        self.ball.refresh()
        hovering=self.kind=="hover"
        if self.tray:
            self.tray.setIcon(QIcon(self.ball.pix) if hovering else self.app.windowIcon())
            status=("悬停已暂停" if self.paused else "悬停翻译中") if hovering else "圈译"
            self.tray.setToolTip(status+"  ·  单击打开工作台")
        self.desk.hover_button.setText(tr("继续悬停" if hovering and self.paused else "开启悬停"))
        visible=self.folded or self.minimized or ((not self.kind or hovering) and self.cfg["ball"])
        # If Explorer is unavailable, leave a way back into the application.
        if (not self.kind or hovering) and not self.desk.isVisible() and not QSystemTrayIcon.isSystemTrayAvailable():
            visible=True
        self.ball.setVisible(visible)
        if visible:
            self.ball.raise_()

    def hover_button(self):
        if self.kind=="hover" and self.paused:
            self.hover_pause()
        else:
            self.start("hover")

    def hover_pause(self):
        if self.kind!="hover":
            return
        self.paused=not self.paused
        if self.paused:
            self.hover.pause()
        else:
            self.desk.hide()
            self.hover.resume()
        self.sync_ball()

    def ball_tap(self):
        if self.kind=="hover":
            self.hover_pause()
        elif self.minimized or self.folded:
            resume=self.minimized and self.was_running
            self.minimized=self.folded=False
            self.sync_ball()
            if self.desk.isVisible():
                self.desk.hide()
            self.panel.reveal()
            self.render()
            if resume:
                self.resume()
        elif not self.kind:
            action=self.cfg.get("ball_click","quick")
            if action=="quick":
                self.show_quick()
            elif action in ("box","region","hover","audio"):
                self.start(action)
            elif action=="workbench":
                self.open_desk(0)

    def run_quick(self,key):
        if key in ("box","region","hover","audio"):
            self.start(key)
        elif key=="workbench":
            self.open_desk(0)
        elif key=="ai":
            self.open_desk(5)
        elif key=="appearance":
            self.open_desk(2)
        elif key=="languages":
            self.open_desk(3)
        elif key=="help":
            self.open_desk(4)
        elif key=="hide":
            self.set_option("ball",False)
        elif key=="quit":
            self.quit()

    def toggle_quick(self,key,enabled):
        if key not in QUICK_ACTIONS:
            return
        buttons=[item for item in self.cfg["ball_buttons"] if item!=key]
        if enabled:
            buttons.append(key)
            buttons.sort(key=list(QUICK_ACTIONS).index)
        self.set_option("ball_buttons",buttons)

    def reset_quick(self):
        self.set_option("ball_buttons",list(QUICK_ACTIONS))

    def auto_fold(self):
        if self.inline() and self.words and not self.minimized and not self.paused and not self.panel.compare.isChecked():
            if self.panel.underMouse() or QApplication.activePopupWidget():
                self.panel.autofold.start()
                return
            self.folded=True
            self.panel.hide()
            self.sync_ball()

    def minimize(self):
        if self.minimized or not self.kind:
            return
        if self.selector.isVisible():
            self.stop()
            return
        self.was_running=self.is_live() and not self.paused
        if self.was_running:
            self.pause_toggle()
        self.minimized=True
        self.folded=False
        self.panel.autofold.stop()
        self.panel.hide()
        self.overlay.hide()
        self.sync_ball()

    def pair(self):
        p=self.cfg
        return (p["voice_src"],p["voice_dst"]) if self.kind=="audio" else (p["src"],p["dst"])

    def sync_languages(self):
        p=self.cfg
        self.desk.direction.update_pair(p["src"],p["dst"])
        self.panel.direction.update_pair(*self.pair())
        set_value(self.desk.voice_from,p["voice_src"])
        set_value(self.desk.voice_to,p["voice_dst"])

    def languages(self,a,b):
        if self.sender()==self.panel.direction and self.kind=="audio":
            self.voice_languages(a,b)
            return
        p=self.cfg
        prior=p["src"],p["dst"]
        p["src"],p["dst"]=a,b
        self.sync_languages()
        self.settings_timer.start()
        if prior==(a,b):
            return
        self.input_changed()
        if self.kind=="hover":
            self.hover.reset()
        elif self.kind and self.kind!="audio" and not self.selector.isVisible():
            self.panel.compare.setChecked(False)
            if prior[0]!=a and not self.paused and not self.minimized:
                self.retry()
            elif self.lines:
                self.translate_now()
            elif self.paused:
                self.status("已切换语种，点继续后识别新画面")
        if self.desk.isVisible() and self.desk.input.toPlainText().strip():
            self.manual()

    def swap(self):
        floating=self.sender()==self.panel.direction
        if floating and self.kind=="audio":
            a,b=self.pair()
            if b not in ("zh","en"):
                self.status("原声只支持中英文，请直接更改目标语言。")
                return
            self.voice_languages(b,a)
        else:
            sample=self.lines if floating else [Line(self.desk.input.toPlainText())]
            hint=detect(" ".join(l.text for l in sample)) if sample else "en"
            self.languages(*swapped(self.cfg["src"],self.cfg["dst"],hint))

    def change_voice(self,code):
        self.voice_languages(code,self.cfg["voice_dst"])

    def change_voice_target(self,code):
        self.voice_languages(self.cfg["voice_src"],code)

    def voice_languages(self,a,b):
        if a not in ("zh","en"):
            self.sync_languages()
            return
        changed=self.cfg["voice_src"]!=a
        self.cfg["voice_src"],self.cfg["voice_dst"]=a,b
        self.settings_timer.start()
        self.sync_languages()
        if self.kind!="audio":
            return
        self.pending_audio=None
        self.invalidate()
        if changed:
            self.end_voice()
            self.clear_text()
            if not self.paused:
                self.start_voice()
            else:
                self.status("已切换原声，点继续开始识别。")
        elif self.lines:
            self.words=[]
            self.translate_now()

    def input_changed(self):
        self.manual_id+=1
        n=len(self.desk.input.toPlainText())
        self.desk.count.setText(f"{n} / 5000")
        note="文字将发送到已配置的 AI 接口" if self.cfg["ai_on"] else "文字仅在本机处理"
        self.desk.message.setText(note if n<=5000 else "请把文字分成每段不超过 5000 字的小段。")
        self.desk.output.clear()
        self.desk.copy.setEnabled(False)
        self.desk.go.setEnabled(n<=5000)

    def manual(self):
        if self.desk.stack.currentIndex()!=0:
            return
        raw=self.desk.input.toPlainText().strip()
        if not raw or len(raw)>5000:
            self.desk.message.setText("请输入 1 至 5000 字的原文。")
            self.desk.input.setFocus()
            return
        self.manual_id+=1
        job=self.manual_id
        self.desk.message.setText("正在通过 AI 翻译…" if self.cfg["ai_on"] else "正在本机翻译…")
        self.desk.go.setEnabled(False)
        a,b=self.cfg["src"],self.cfg["dst"]
        lines=[Line(line) for line in raw.splitlines()]
        self.submit("manual",job,lambda: self.translate_lines(lines,a,b,lambda:self.manual_id==job))

    def test_ai(self):
        if self.ai_testing:
            return
        self.ai_testing=True
        self.desk.ai_test.setEnabled(False)
        self.desk.ai_status.setText("正在测试 AI 接口…")
        cfg=self.cfg.copy()
        def execute():
            try:
                payload=ai_ping(cfg)
            except Exception as exc:
                payload=exc
            self.event.emit("ai_test",0,payload)
        self.work.submit(execute)

    def submit(self,what,job,fn):
        def execute():
            try:
                if (what=="manual" and job!=self.manual_id) or (what!="manual" and job!=self.task):
                    return
                payload=fn()
            except Exception as exc:
                payload=exc
            self.event.emit(what,job,payload)
        self.work.submit(execute)

    def handle(self,what,job,payload):
        if what=="ai_test":
            self.ai_testing=False
            self.desk.ai_test.setEnabled(True)
            if isinstance(payload,Exception):
                self.desk.ai_status.setText(self.describe(payload))
            else:
                self.desk.ai_status.setText("AI 接口连接成功，模型已响应" + ("：" + payload if payload else "。"))
            return
        if what.startswith("hover_"):
            self.hover.handle(what,job,payload)
            return
        if what.startswith("pack"):
            self.desk.install_note.setText(payload)
            if what=="pack_done":
                self.installing=False
                self.desk.refresh_packs()
            return
        if what.startswith("voice"):
            if job!=self.ear_id or self.kind!="audio":
                return
            if what=="voice_error":
                self.pause_toggle()
                self.status(payload)
            elif what=="voice_note":
                if not self.busy:
                    self.status(payload)
            elif self.busy:
                self.pending_audio=payload
            else:
                self.heard(payload)
            return
        if what=="manual":
            if job!=self.manual_id:
                return
            self.desk.go.setEnabled(True)
            if isinstance(payload,Exception):
                self.desk.message.setText(self.describe(payload))
            else:
                out="\n".join(payload)
                self.desk.output.setPlainText(out)
                self.desk.copy.setEnabled(bool(out))
                done="翻译完成  ·  AI 模型" if self.cfg["ai_on"] else "翻译完成  ·  本机离线"
                self.desk.message.setText("与原文相同，请核对语种。" if out==self.desk.input.toPlainText().strip() else done)
            return
        if job!=self.task or not self.kind:
            return
        self.busy=False
        if isinstance(payload,Exception):
            self.failure(self.describe(payload))
            return
        if what=="ocr":
            self.lines=payload
            self.translate_now()
            return
        self.words=payload
        self.panel.result.setPlainText("\n".join(self.words))
        self.panel.copy.setEnabled(bool(self.words))
        same=self.words==[l.text for l in self.lines]
        if self.paused:
            message="已暂停  ·  仅重译保留的文字"
        elif self.kind=="audio":
            message="正在听取系统音频"
        elif self.is_live():
            message="连续翻译  ·  正在监测选区"
        else:
            message=("翻译完成  ·  AI  ·  " if self.cfg["ai_on"] else "翻译完成  ·  ")+f"{len(self.lines)} 行"
        self.status("与原文相同，请核对语种。" if same and self.kind!="audio" else message)
        self.render()
        if self.pending_audio is not None:
            nxt,self.pending_audio=self.pending_audio,None
            self.heard(nxt)

    @staticmethod
    def describe(exc):
        if isinstance(exc,Notice):
            return str(exc)
        return "处理失败，请检查识别组件或离线包后重试。("+type(exc).__name__+")"

    def invalidate(self):
        self.task+=1
        self.busy=False

    def is_live(self):
        return self.kind in ("region","audio")

    def inline(self):
        return bool(self.kind and self.kind not in ("audio","hover") and self.cfg["mode"]=="inline")

    def toggle_mode(self):
        self.set_option("mode","popup" if self.inline() else "inline")

    def compare(self):
        self.render()

    def render(self):
        if not self.kind or self.kind=="hover":
            return
        p=self.panel
        p.layout_mode()
        if self.inline() and self.words and not p.compare.isChecked() and not self.minimized:
            self.overlay.display(self.screen,self.lines,self.words,self.cfg)
            if p.isVisible():
                p.raise_()
        else:
            self.overlay.hide()

    def status(self,text):
        self.panel.status.setText(text)
        self.panel.adjustSize()
        if self.panel.isVisible():
            self.panel.move(limited(self.panel.pos(),self.panel.size()))

    def clear_text(self):
        self.lines=[]
        self.words=[]
        self.overlay.hide()
        self.overlay.segments=[]
        self.panel.result.clear()
        self.panel.original.clear()
        self.panel.copy.setEnabled(False)
        self.panel.autofold.stop()

    def copy(self,widget):
        text=widget.toPlainText()
        if text:
            QApplication.clipboard().setText(text)
            if widget==self.desk.output:
                self.desk.message.setText("译文已复制")
            else:
                self.status("已复制到剪贴板")

    def start(self,kind):
        if self.dialog:
            return
        if kind not in ("box","region","audio","hover"):
            return
        if self.kind==kind=="hover":
            self.stop()
            return
        screen=QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        if kind=="hover" and not self.cfg["hover_consent"]:
            self.dialog=True
            answer=QMessageBox.question(None,"开启鼠标悬停翻译？",
                "鼠标停稳后，圈译会读取指针附近一小块画面，在本机识别；若已开启 AI 翻译，识别出的文字会发送到你在「AI 翻译」配置的接口。图片不会保存或上传。\n\n"
                "跨应用时也会生效，请避开密码和支付页面。单击悬浮球暂停，右键打开快捷面板。下次使用不再询问。",
                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)
            self.dialog=False
            if answer!=QMessageBox.Yes:
                return
            self.set_option("hover_consent",True)
        if kind not in ("hover","audio") and not self.cfg["consent"]:
            self.dialog=True
            answer=QMessageBox.question(None,"允许本机识别屏幕文字？",
                "框选时会冻结鼠标所在屏幕，只识别选中部分。固定区域连续翻译会在停止操作后继续读取选区。\n\n截图不保存、不上传。开启 AI 翻译后，识别出的文字会发送到所配置的接口。请避开密码和支付页面。按 "+self.hotkey_text("stop")+" 可随时停止。",
                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)
            self.dialog=False
            if answer!=QMessageBox.Yes:
                return
            self.set_option("consent",True)
        if kind=="audio":
            self.dialog=True
            answer=QMessageBox.question(None,"开始系统音频翻译？",
                "将读取默认播放设备上所有应用的声音，并在本机转写成字幕。不会使用麦克风或保存录音。开启 AI 翻译后，转写文字会发送到所配置的接口。暂停、最小化或关闭可停止采集。",
                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)
            self.dialog=False
            if answer!=QMessageBox.Yes:
                return
        self.stop()
        self.kind=kind
        self.screen=screen
        self.sync_ball()
        self.desk.hide()
        if kind=="hover":
            self.hover.resume()
            return
        self.panel.setup()
        self.sync_languages()
        token=self.session
        QTimer.singleShot(185,lambda:self.begin(token))

    def begin(self,token):
        if self.session!=token or self.minimized:
            return
        if self.kind=="audio":
            self.status("准备识别…")
            self.panel.reveal(True)
            self.start_voice()
            return
        if self.kind in ("box","region"):
            image=self.grab()
            if image is not None:
                self.selector.begin(self.screen,image,self.kind,self.area if self.kind=="region" else None)

    def grab(self):
        if not self.kind or self.paused or self.minimized:
            return None
        if self.testing:
            raise AssertionError("Desktop capture disabled in self-test")
        img=self.screen.grabWindow(0).toImage()
        if img.isNull():
            self.failure("无法读取此屏幕，请检查活动桌面或屏幕保护限制。")
            return None
        img.setDevicePixelRatio(1)
        return img

    def selected(self,image,area):
        self.area=QRect(area)
        self.panel.setup()
        self.status("识别中…")
        self.panel.reveal(True)
        if self.kind=="region":
            self.follow()
        else:
            self.ocr(self.extract(image))

    def extract(self,image):
        return crop(image,self.area,self.screen.size())

    def adjust(self):
        self.poll.stop()
        self.invalidate()
        self.session+=1
        self.panel.hide()
        self.clear_text()
        self.paused=False
        token=self.session
        QTimer.singleShot(160,lambda:self.begin(token))

    def once(self,first=False):
        img=self.grab()
        if img is None:
            return
        self.panel.reveal(first)
        self.ocr(self.extract(img))

    def retry(self):
        if self.paused:
            self.resume()
            return
        self.invalidate()
        self.clear_text()
        if self.kind=="audio":
            self.end_voice()
            self.start_voice()
        elif self.area is None:
            self.adjust()
        elif self.is_live():
            self.follow()
        else:
            self.panel.hide()
            self.session+=1
            token=self.session
            QTimer.singleShot(160,lambda:self.once() if self.session==token else None)

    def ocr(self,image):
        self.invalidate()
        self.clear_text()
        self.status("正在识别屏幕文字…")
        self.busy=True
        source=self.pair()[0]
        rect=self.area.getRect()
        self.submit("ocr",self.task,lambda:read_screen(image,source,rect))

    def translate_lines(self,lines,source,target,active=lambda: True):
        if self.cfg["ai_on"]:
            return translate_ai(lines,source,target,self.cfg,active)
        return translate(lines,source,target,active)

    def translate_now(self):
        self.invalidate()
        self.busy=True
        source,target=self.pair()
        job=self.task
        original=self.lines
        self.panel.original.setPlainText("\n".join(line.text for line in original))
        if self.kind!="audio" or not self.words:
            self.status(("正在通过 AI 翻成" if self.cfg["ai_on"] else "正在翻成")+LANG[target]+"…")
        self.panel.copy.setEnabled(False)
        if self.kind!="audio" or not self.words:
            self.words=[]
            self.overlay.hide()
            self.panel.result.clear()
        self.submit("translation",job,lambda:self.translate_lines(original,source,target,lambda:self.task==job))

    def failure(self,reason):
        if self.is_live() and not self.paused and not self.minimized:
            if self.kind=="audio" or not reason.startswith("没有识别"):
                self.pause_toggle()
        self.status(reason)
        if not self.minimized:
            self.folded=False
            self.sync_ball()
            self.panel.reveal()

    def follow(self):
        if self.testing:
            return
        # Use capture exclusion instead of repeatedly flashing the translation window.
        if not all(exclude(w) for w in (self.overlay,self.panel,self.ball)):
            self.failure("当前桌面不能排除自身窗口，已暂停连续识别。可使用单次翻译。")
            return
        self.last_input=latest_input()
        self.last_frame=None
        self.wait_since=time.monotonic()
        self.next_check=0
        self.status("等待操作结束、画面停稳…")
        self.poll.start()

    def tick(self):
        if self.paused or self.minimized or self.kind!="region":
            return
        stamp=latest_input()
        now=time.monotonic()
        if stamp is None:
            self.failure("无法判断当前操作状态，已暂停。")
            return
        popup=QApplication.activePopupWidget() or self.menu.isVisible()
        ui=popup or (self.panel.isVisible() and self.panel.underMouse()) or (self.ball.isVisible() and self.ball.underMouse())
        if stamp!=self.last_input:
            self.last_input=stamp
            if not ui:
                if self.wait_since is None:
                    self.invalidate()
                    self.clear_text()
                    self.status("等待操作结束…")
                self.wait_since=now
        if popup or held() or self.busy:
            return
        if (self.wait_since is not None and now-self.wait_since<.75) or now<self.next_check:
            return
        image=self.grab()
        if image is None:
            return
        frame=self.extract(image)
        sig=signature(frame)
        if self.wait_since is None and sig==self.last_frame:
            self.next_check=now+.7
            return
        self.wait_since=None
        self.last_frame=sig
        self.next_check=now+.8
        self.ocr(frame)

    def pause_toggle(self):
        if self.paused:
            self.resume()
            return
        self.paused=True
        self.poll.stop()
        self.invalidate()
        self.end_voice()
        self.status("已暂停  ·  不再采集")
        self.panel.layout_mode()

    def resume(self):
        self.paused=False
        self.panel.layout_mode()
        self.retry()

    def start_voice(self):
        if self.testing:
            raise AssertionError("Live recording disabled in self-test")
        self.end_voice()
        stop=self.voice_stop=threading.Event()
        current=self.ear_id
        lang=self.cfg["voice_src"]
        def record():
            try:
                listen(lang,stop,lambda note:self.event.emit("voice_note",current,note),
                       lambda s,end:self.event.emit("voice_text",current,(s,end)))
            except Exception as exc:
                if not stop.is_set():
                    msg=str(exc) if isinstance(exc,Notice) else "无法读取音频，请检查默认播放设备和语音包。"
                    self.event.emit("voice_error",current,msg)
        threading.Thread(target=record,daemon=True,name="playback").start()

    def end_voice(self):
        self.ear_id+=1
        self.pending_audio=None
        if self.voice_stop:
            self.voice_stop.set()
            self.voice_stop=None

    def heard(self,data):
        text,_=data
        self.lines=[Line(text)]
        self.translate_now()

    def stop(self):
        self.session+=1
        self.quick.hide()
        self.hover.pause()
        self.poll.stop()
        self.invalidate()
        self.end_voice()
        self.kind=""
        self.minimized=self.paused=self.folded=False
        self.selector.hide()
        self.selector.image=QImage()
        self.panel.hide()
        self.clear_text()
        self.area=self.screen=None
        self.sync_ball()

    def add_ocr(self):
        paths,_=QFileDialog.getOpenFileNames(self.desk,"添加自定义 OCR 模型","","Tesseract 模型 (*.traineddata);;所有文件 (*)")
        if paths:
            self.add_ocr_files(paths)

    def add_ocr_files(self,paths):
        added,problems=[],[]
        for path in paths:
            name=Path(path).name
            try:
                code=install_ocr_model(path)
                added.append(f"{ocr_label(code)}（{code}）")
            except Notice as exc:
                problems.append(f"{name}：{exc}")
            except OSError:
                problems.append(f"{name}：无法读取或保存模型。")
        self.desk.refresh_ocr()
        notes=[]
        if added:
            notes.append("已添加并启用 "+"、".join(added))
        if problems:
            notes.append("；".join(problems))
        self.desk.ocr_note.setText("。".join(notes) if notes else "未选择 OCR 模型。")
        return added,problems

    def toggle_ocr(self,code,enabled):
        try:
            set_custom_ocr(code,enabled)
            self.desk.ocr_note.setText(("已启用 " if enabled else "已停用 ")+ocr_label(code)+f"（{code}）")
        except Notice as exc:
            self.desk.ocr_note.setText(str(exc))
        except OSError:
            self.desk.ocr_note.setText("无法更改 OCR 模型状态，请检查用户文件夹权限。")
        self.desk.refresh_ocr()

    def remove_ocr(self,code):
        if QMessageBox.question(self.desk,"移除自定义 OCR 模型？",f"将从本机删除 {ocr_label(code)}（{code}）。内置的俄语、英语模型不会受影响。")!=QMessageBox.Yes:
            self.desk.refresh_ocr()
            return
        try:
            remove_custom_ocr(code)
            self.desk.ocr_note.setText(f"已移除 {ocr_label(code)}（{code}）")
        except Notice as exc:
            self.desk.ocr_note.setText(str(exc))
        except OSError:
            self.desk.ocr_note.setText("无法移除 OCR 模型，请检查用户文件夹权限。")
        self.desk.refresh_ocr()

    def download(self,code):
        if self.installing:
            return
        if QMessageBox.question(self.desk,"下载离线翻译包？","将从 argos-net.com 下载"+LANG[code]+"与英语的双向离线包，可能使用数百 MB 流量。不会发送原文或截图。")!=QMessageBox.Yes:
            return
        self.installing=True
        self.desk.refresh_packs()
        self.desk.install_note.setText("准备下载…")
        def run():
            try:
                install_pair(code,lambda s:self.event.emit("pack",0,s))
                text=LANG[code]+"已就绪，可返回翻译。"
            except Exception:
                text="下载失败，请检查网络和可用空间后重试。"
            self.event.emit("pack_done",0,text)
        threading.Thread(target=run,daemon=True).start()

    def quit(self):
        self.manual_id+=1
        self.stop()
        self.ball.hide()
        if self.tray:
            self.tray.hide()
        if self.native:
            self.app.removeNativeEventFilter(self.native)
            self.native.close()
        self.save()
        self.work.shutdown(wait=False,cancel_futures=True)
        self.app.quit()


def main():
    os.chdir(ROOT)
    app=QApplication(sys.argv)
    app.setApplicationName("圈译")
    app.setWindowIcon(QIcon(orb_pix()))
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setQuitOnLastWindowClosed(False)
    if "--self-test" in sys.argv:
        from checks import run
        return run(app,Path(sys.argv[sys.argv.index("--self-test")+1]))
    app.setStyleSheet(style_sheet(configuration()))
    from PySide6.QtCore import QSharedMemory
    lock=QSharedMemory("com.lingpick.pc.1")
    if not lock.create(1):
        QMessageBox.information(None,"圈译","圈译已在运行，请点击任务栏右侧的圈译托盘图标。")
        return 0
    control=Control(app)
    return app.exec()


if __name__=="__main__":
    sys.exit(main())
