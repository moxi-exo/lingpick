"""Integration suite uses only synthetic frames. Does not grab the desktop or open recording devices."""
import contextlib
import os
import sys
import time
import traceback
from pathlib import Path
from PySide6.QtCore import Qt, QPoint, QRect, QSize, QTimer
from PySide6.QtGui import QImage, QPainter, QFont
from PySide6.QtWidgets import QApplication, QLabel, QPushButton
from check_engine import run as engine_check
from engines import Line, swapped
from overlays import adjusted
from packs import route
from win32 import latest_input


def run(app,folder):
    from app import Control, crop, signature
    import engines
    folder.mkdir(exist_ok=True,parents=True)
    engines.CUSTOM_OCR_DIR=folder/"ocr-sandbox"
    engines.tesseract_api.cache_clear()
    with (folder/"checks.txt").open("w",encoding="utf8") as log,contextlib.redirect_stdout(log),contextlib.redirect_stderr(log):
        try:
            def check(ok,name):
                if not ok:
                    raise AssertionError(name)
                print("PASS",name,flush=True)
            def wait(predicate,sec=25):
                end=time.monotonic()+sec
                while not predicate() and time.monotonic()<end:
                    app.processEvents()
                    time.sleep(.015)
                if not predicate():
                    raise AssertionError("timeout: "+c.panel.status.text()+" / "+c.desk.message.text())
            def image(w,name):
                app.processEvents()
                assert w.grab().save(str(folder/(name+".png")))
            check(route("ja","zh")==["ja_en","en_zh"],"offline pivot")
            check(route("en","en")==[],"same language")
            check(swapped("auto","zh","ja")==("zh","ja"),"detected swap")
            check(latest_input() is not None,"Windows idle timestamp")
            engine_check(app)
            from concurrent.futures import ThreadPoolExecutor
            from engines import read_screen, tesseract_recognize
            russian=QImage(880,96,QImage.Format_RGB32)
            russian.fill(0xffffffff)
            painter=QPainter(russian)
            painter.setFont(QFont("Segoe UI",24))
            painter.drawText(80,60,"Поддержка геймпада")
            painter.end()
            with ThreadPoolExecutor(max_workers=1) as pool:
                lines=pool.submit(read_screen,russian,"auto",(100,200,880,96),True).result()
            check(len(lines)==1 and lines[0].text=="Поддержка геймпада","bundled OCR recognizes Russian in auto mode: "+str(lines))
            check(len(lines[0].words)==2 and lines[0].words[0].text=="Поддержка" and lines[0].box[0]>100,"bundled OCR maps Russian word boxes to screen coordinates")
            from hover import heading
            check(heading("Bonjour","auto","en",True)=="AI 自动检测 → 英语","AI hover auto does not skip Latin-script text for English")
            check(heading("Bonjour","auto","en",False) is None and heading("你好","auto","zh",False) is None,"offline hover still skips detected target")
            check(heading("Hello","auto","zh",False)=="英语 → 简体中文" and heading("Bonjour","fr","en",True)=="法语 → 英语","hover direction titles preserved")
            import pyaudiowpatch
            check(hasattr(pyaudiowpatch.PyAudio,"get_default_wasapi_loopback"),"WASAPI library")
            c=Control(app,True)
            c.grab=lambda:(_ for _ in ()).throw(AssertionError("unexpected capture"))
            for w in [c.ball,c.desk,c.selector,c.overlay,c.panel,c.quick]:
                w.setAttribute(Qt.WA_DontShowOnScreen)
            c.desk.show()
            labels=[w.text() for w in c.desk.findChildren(QLabel)+c.desk.findChildren(QPushButton)]
            check(not any("全屏" in x or "圈画" in x for x in labels),"removed feature entries absent")
            from desktop import appreciation_pixmap, AppreciationDialog
            asset=appreciation_pixmap()
            check(not asset.isNull() and asset.width()==591 and asset.height()==591,"bundled appreciation code asset available")
            page_layout=c.desk.scrolls[4].widget().layout()
            bottom_card=page_layout.itemAt(page_layout.count()-2).widget()
            check(not hasattr(c.desk,"appreciation_code") and c.desk.appreciation_button.text()=="打开赞赏码" and c.desk.appreciation_button in bottom_card.findChildren(QPushButton),"appreciation entry is at the bottom and image hidden behind button")
            thanks=AppreciationDialog(c.desk)
            thanks.setAttribute(Qt.WA_DontShowOnScreen)
            thanks.show(); c.app.processEvents()
            check("赞赏" in thanks.windowTitle() and not thanks.code.pixmap().isNull() and thanks.code.pixmap().width()==520,"enlarged appreciation dialog renders code")
            check(thanks.note.height()>=38 and thanks.note.height()>=thanks.note.sizeHint().height() and thanks.close_button.geometry().bottom()<thanks.height() and thanks.note.geometry().bottom()<thanks.close_button.geometry().top(),"appreciation dialog gives wrapped note and close button enough room")
            thanks.close()
            c.desk.example()
            wait(lambda:c.desk.go.isEnabled())
            check(bool(c.desk.output.toPlainText()),"text panel: "+c.desk.output.toPlainText())
            image(c.desk,"workspace")
            for i,name in enumerate(["audio","appearance","languages","help","ai"],1):
                c.desk.select(i)
                image(c.desk,name)
            c.desk.select(0)
            c.desk.resize(875,605)
            image(c.desk,"small")
            c.desk.direction.swap.click()
            check(c.cfg["src"]=="zh" and c.cfg["dst"]=="en","main swap")
            c.desk.input.clear()
            c.languages("en","zh")
            c.desk.hide()
            sample=QImage(680,130,QImage.Format_RGB32)
            sample.fill(0xffffffff)
            p=QPainter(sample)
            p.setFont(QFont("Microsoft YaHei UI",17))
            p.drawText(30,68,"Welcome to the world of translation.")
            p.end()
            check(tesseract_recognize(sample,(40,60,680,130),True)==[],"bundled Cyrillic OCR defers to Windows for Latin text")
            a=signature(sample)
            check(a and a==signature(sample.copy()),"stable frame signature")
            blank=QImage(680,130,QImage.Format_RGB32)
            blank.fill(0xffffffff)
            check(a!=signature(blank),"changed frame signature")
            c.kind="box"
            c.screen=QApplication.primaryScreen()
            c.panel.setup()
            c.sync_languages()
            r=QRect(10,10,300,80)
            c.area=r
            for h in range(8):
                hit=adjusted(r,QPoint(120,51),h,QRect(0,0,450,400))
                check(hit.width()>=12 and hit.height()>=12,"handle "+str(h))
            s=c.selector
            s.begin(c.screen,sample,"box")
            check(not s.valid(),"empty selection rejected")
            s.rect_sel=QRect(10,10,300,80)
            check(s.valid(),"box selection accepted")
            check(s.boundary().contains(QPoint(40,40)) and not s.boundary().contains(QPoint(500,100)),"box boundary")
            cropped=crop(sample,s.rect_sel,sample.size())
            check(cropped.width()==300 and cropped.height()==80,"box clipping")
            check(not hasattr(s,"switch"),"lasso switch removed")
            s.hide()
            s.image=QImage()
            c.panel.reveal(True)
            c.ocr(sample)
            wait(lambda:not c.busy)
            check(bool(c.words) and "▁" not in c.words[0],"floating OCR to translation: "+c.panel.status.text())
            image(c.panel,"result")
            c.toggle_mode()
            check(c.overlay.isVisible() and c.inline(),"in-place overlay")
            image(c.panel,"inline")
            c.auto_fold()
            check(c.folded and c.ball.isVisible() and not c.panel.isVisible(),"automatic fold")
            c.ball_tap()
            check(c.panel.isVisible() and not c.ball.isVisible(),"shared ball restores controls")
            c.kind="region"
            c.pause_toggle()
            c.panel.compare.click()
            c.panel.direction.right.setCurrentIndex(c.panel.direction.right.findData("en"))
            c.panel.direction.right.setCurrentIndex(c.panel.direction.right.findData("zh"))
            wait(lambda:not c.busy)
            check(c.paused and not c.panel.compare.isChecked() and c.words and c.words[0]!=c.lines[0].text,"paused rapid target switch")
            c.minimize()
            c.ball_tap()
            check(c.paused and not c.poll.isActive(),"minimized pause persists")
            # Drive the real fixed-region state machine without touching the desktop.
            import app as module
            now=module.time.monotonic()
            module.latest_input=lambda:123
            module.held=lambda:False
            c.last_input=123
            c.paused=False
            c.wait_since=now
            c.next_check=0
            c.last_frame=None
            c.area=QRect(0,0,680,130)
            samples=[]
            c.grab=lambda:(samples.append(1),sample)[1]
            c.extract=lambda img:img.copy()
            c.tick()
            check(not samples,"no capture until idle")
            c.wait_since=now-2
            c.tick()
            check(len(samples)==1 and c.busy,"changed region starts OCR")
            wait(lambda:not c.busy)
            check(len(samples)==1 and bool(c.words),"first changed frame translated")
            before=c.task
            c.next_check=0
            c.tick()
            check(len(samples)==2 and c.task==before and not c.busy and bool(c.words),"unchanged region is skipped")
            c.last_frame=b"stale"
            c.next_check=0
            c.tick()
            check(len(samples)==3 and c.task!=before and c.busy,"changed region starts OCR again")
            wait(lambda:not c.busy)
            c.pause_toggle()
            c.tick()
            check(len(samples)==3,"pause stops sampling")
            c.stop()
            check(not c.words and not c.lines and c.selector.image.isNull(),"cleared session")
            c.handle("translation",c.task-1,["stale"])
            check(not c.words,"late result dropped")
            c.kind="audio"
            c.screen=QApplication.primaryScreen()
            c.panel.setup()
            c.sync_languages()
            c.paused=True
            c.lines=[Line("Good morning.")]
            c.voice_languages("en","zh")
            wait(lambda:not c.busy)
            check(bool(c.words) and not c.voice_stop,"paused audio retranslation")
            c.panel.reveal(True)
            image(c.panel,"captions")
            c.panel.direction.right.setCurrentIndex(c.panel.direction.right.findData("en"))
            wait(lambda:not c.busy)
            check(c.cfg["voice_dst"]=="en" and c.words==["Good morning."],"audio language selection")
            c.build_menu()
            texts=[a.text() for a in c.menu.actions()]
            check(len(texts)==16,"tray and ball share menu")
            check(not any("全屏" in t or "圈画" in t for t in texts),"removed features absent from menu")
            check("AI 翻译" in texts,"AI settings in tray menu")
            check("全部功能快捷按钮" in texts,"quick panel entry in tray menu")
            c.stop()
            for gone in ("full","live","lasso"):
                c.start(gone)
                check(not c.kind,"removed mode rejected: "+gone)
            ai_checks(c,check,wait)
            custom_ocr_checks(c,check)
            hotkey_checks(c,check,image)
            appearance_checks(c,check,image)
            quick_checks(c,check,image)
            hover_checks(c,check,wait,image)
            c.quit()
            print("ALL CHECKS PASSED",flush=True)
            return 0
        except Exception:
            traceback.print_exc()
            return 1


def ai_checks(c,check,wait):
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import ai
    from packs import Notice
    requests=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_POST(self):
            size=int(self.headers.get("Content-Length","0"))
            body=json.loads(self.rfile.read(size).decode("utf8"))
            requests.append((self.path,self.headers.get("Authorization"),body))
            if self.path.startswith("/bad/"):
                status=401
                reply={"error":{"message":"invalid key"}}
            else:
                status=200
                try:
                    content=json.loads(body["messages"][-1]["content"])
                    items=content.get("items") if isinstance(content,dict) else None
                except (ValueError,KeyError,IndexError,TypeError):
                    items=None
                text="OK" if items is None else json.dumps({"translations":["AI:"+x for x in items]},ensure_ascii=False)
                reply={"choices":[{"message":{"role":"assistant","content":text}}]}
            data=json.dumps(reply,ensure_ascii=False).encode("utf8")
            self.send_response(status)
            self.send_header("Content-Type","application/json; charset=utf-8")
            self.send_header("Content-Length",str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    url="http://127.0.0.1:%d/v1" % server.server_address[1]
    old={key:c.cfg[key] for key in ("ai_on","ai_url","ai_model","ai_key")}
    try:
        check(ai.endpoint(url)==url+"/chat/completions","AI endpoint completion")
        check(ai.endpoint(url+"/chat/completions/")==url+"/chat/completions","AI full endpoint accepted")
        check(ai.endpoint("https://api.openai.com")=="https://api.openai.com/v1/chat/completions","AI default v1 path")
        check(ai.parse_translations('```json\n{"translations":["你好","世界"]}\n```',2)==["你好","世界"],"AI parses fenced JSON")
        check(ai.parse_translations('["一","二"]',2)==["一","二"],"AI parses JSON list")
        try:
            ai.parse_translations('{"translations":["only"]}',2)
            check(False,"AI mismatched output rejected")
        except Notice:
            check(True,"AI mismatched output rejected")
        c.desk.ai_url.setText(url)
        c.desk.ai_model.setText("test-model")
        c.desk.ai_key.setText("sk-test")
        c.desk.ai_enable.setChecked(True)
        check(c.cfg["ai_on"] and c.cfg["ai_url"]==url and c.cfg["ai_model"]=="test-model","AI settings bound to UI")
        check(c.desk.ai_state.text()=="当前使用：AI 模型" and "AI" in c.desk.ai_button.text(),"AI enabled state shown")
        requests.clear()
        answer=c.translate_lines([Line("Hello"),Line("Hello"),Line("你好")],"auto","zh")
        check(answer==["AI:Hello","AI:Hello","AI:你好"],"AI auto preserves order, deduplicates and sends target-language text to model")
        check(len(requests)==1 and requests[0][0]=="/v1/chat/completions","AI request follows configured endpoint")
        path,auth,body=requests[0]
        check(auth=="Bearer sk-test" and body["model"]=="test-model" and body["messages"][0]["role"]=="system","AI request carries model, key and prompt")
        sent=json.loads(body["messages"][-1]["content"])
        prompt=body["messages"][0]["content"]
        check(sent["items"]==["Hello","你好"] and "No source language is specified" in prompt and "Identify the language of each item independently" in prompt and "Simplified Chinese" in prompt,"AI auto prompt delegates detection to model")
        requests.clear()
        mixed=[Line("Bonjour le monde"),Line("Hello"),Line("Привет"),Line("مرحبا"),Line("12345"),Line("!!!")]
        answer=c.translate_lines(mixed,"auto","en")
        check(answer==["AI:Bonjour le monde","AI:Hello","AI:Привет","AI:مرحبا","12345","!!!"],"AI auto translates Latin and other scripts when the target is English")
        path,auth,body=requests[0]
        sent=json.loads(body["messages"][-1]["content"])
        prompt=body["messages"][0]["content"]
        check(len(requests)==1 and sent["items"]==["Bonjour le monde","Hello","Привет","مرحبا"],"AI auto sends every language to the model and skips wordless lines")
        check("No source language is specified" in prompt and "into English" in prompt and "from English to English" not in prompt,"AI auto never labels other Latin-script text as English")
        requests.clear()
        check(c.translate_lines([Line("Hello"),Line("World")],"en","en")==["Hello","World"] and not requests,"AI explicit same language skips request")
        answer=c.translate_lines([Line("Good morning"),Line("Good morning"),Line("Bonjour")],"en","ja")
        body=requests[0][2]
        sent=json.loads(body["messages"][-1]["content"])
        prompt=body["messages"][0]["content"]
        check(answer==["AI:Good morning","AI:Good morning","AI:Bonjour"] and sent["items"]==["Good morning","Bonjour"] and "from English to Japanese" in prompt,"AI explicit source keeps its direction and ordering")
        c.test_ai()
        wait(lambda:not c.ai_testing)
        check("连接成功" in c.desk.ai_status.text() and "OK" in c.desk.ai_status.text(),"AI connection test button")
        c.desk.input.setPlainText("Hello")
        check("AI 接口" in c.desk.message.text(),"AI privacy note in text panel")
        c.manual()
        wait(lambda:c.desk.go.isEnabled() and c.desk.output.toPlainText())
        check(c.desk.output.toPlainText()=="AI:Hello" and "AI" in c.desk.message.text(),"manual panel translates through AI")
        c.cfg["ai_url"]=url.replace("/v1","/bad/v1")
        try:
            c.translate_lines([Line("Hello")],"en","zh")
            check(False,"AI HTTP error reported")
        except Notice as exc:
            check("401" in str(exc) and "sk-test" not in str(exc),"AI HTTP error reported")
        c.test_ai()
        wait(lambda:not c.ai_testing)
        check("401" in c.desk.ai_status.text(),"AI test button shows API error")
        c.cfg["ai_url"]=""
        try:
            ai.translate_ai([Line("Hello")],"en","zh",c.cfg)
            check(False,"AI missing address rejected")
        except Notice as exc:
            check("API 地址" in str(exc),"AI missing address rejected")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(2)
        c.cfg.update(old)
        c.desk.input.clear()
        c.desk.refresh_ai()


def custom_ocr_checks(c,check):
    import shutil
    import tempfile
    import engines
    sample=QImage(680,130,QImage.Format_RGB32)
    sample.fill(0xffffffff)
    painter=QPainter(sample)
    painter.setFont(QFont("Segoe UI",20))
    painter.drawText(30,72,"Welcome to the world of translation.")
    painter.end()
    old=engines.CUSTOM_OCR_DIR
    with tempfile.TemporaryDirectory(prefix="lingpick-ocr-check-") as td:
        root=Path(td)
        engines.CUSTOM_OCR_DIR=root/"tessdata"
        engines.tesseract_api.cache_clear()
        try:
            check(engines.custom_ocr_entries()==[],"custom OCR list starts empty")
            check(engines.tesseract_recognize(sample,(0,0,680,130))==[],"custom OCR inactive by default")
            source=root/"deu.traineddata"
            shutil.copyfile(engines.MODELS/"ocr"/"eng.traineddata",source)
            added,problems=c.add_ocr_files([str(source)])
            check(added==["德语（deu）"] and not problems,"custom OCR model imported through UI handler")
            check(c.desk.ocr_note.text().startswith("已添加并启用 德语（deu）"),"custom OCR import confirmation shown")
            check(engines.custom_ocr_entries()==[{"code":"deu","name":"deu.traineddata","enabled":True}],"custom OCR stored in user folder")
            check((engines.CUSTOM_OCR_DIR/"rus.traineddata").is_file() and (engines.CUSTOM_OCR_DIR/"eng.traineddata").is_file(),"built-in OCR models staged for custom combination")
            c.app.processEvents()
            check(any("德语（deu）" in x.text() for x in c.desk.findChildren(QLabel)),"custom OCR model row shown in packs page")
            lines=engines.tesseract_recognize(sample,(0,0,680,130),True)
            check(bool(lines) and "Welcome" in lines[0].text and lines[0].words,"enabled custom OCR takes priority for confident text")
            c.toggle_ocr("deu",False)
            check(not engines.custom_ocr_entries()[0]["enabled"] and "已停用 德语" in c.desk.ocr_note.text(),"custom OCR disabled from UI")
            check(engines.tesseract_recognize(sample,(0,0,680,130))==[],"disabled custom OCR no longer takes priority")
            c.toggle_ocr("deu",True)
            check(engines.custom_ocr_entries()[0]["enabled"] and "已启用 德语" in c.desk.ocr_note.text(),"custom OCR re-enabled from UI")
            bad=root/"fra.traineddata"
            bad.write_bytes(b"broken model")
            added,problems=c.add_ocr_files([str(bad)])
            check(not added and len(problems)==1 and "不是有效" in problems[0] and [x["code"] for x in engines.custom_ocr_entries()]==["deu"],"invalid custom OCR model rejected without side effects")
            engines.remove_custom_ocr("deu")
            check(engines.custom_ocr_entries()==[],"custom OCR removal deletes user model")
        finally:
            engines.CUSTOM_OCR_DIR=old
            engines.tesseract_api.cache_clear()
            c.desk.refresh_ocr()


def hotkey_checks(c,check,image):
    from types import SimpleNamespace
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QKeyEvent
    import win32 as native_module
    from hotkeys import (DEFAULTS, GLOBAL_ACTIONS, MOD_ALT, MOD_CONTROL, MOD_SHIFT, hotkey_from_event,
                         normalize, normalize_hotkeys, parse)
    from win32 import Native
    check(DEFAULTS=={"box":"Alt+Shift+A","hover":"Alt+Shift+H","stop":"Alt+Shift+X","hover_copy":"Alt+Shift+C"},"default global hotkeys preserved")
    check(parse("shift + ctrl + k")==(MOD_CONTROL|MOD_SHIFT,ord("K"),"Ctrl+Shift+K"),"hotkey parser normalizes modifiers and key")
    check(parse("F9")==(0,0x78,"F9") and hotkey_from_event(Qt.ControlModifier|Qt.AltModifier,Qt.Key_K)=="Ctrl+Alt+K","function keys and recorded combinations supported")
    rejected=[]
    for bad in ("A","Ctrl+K?","Ctrl+Alt+Delete","Hyper+K"):
        try:
            parse(bad)
        except ValueError as exc:
            rejected.append(str(exc))
    check(len(rejected)==4,"invalid, unreserved or reserved hotkeys rejected")
    check(normalize_hotkeys({"box":"Ctrl+K","hover":"Ctrl+K"})["box"]=="Alt+Shift+A","duplicate saved hotkey falls back to default")
    swapped=normalize_hotkeys({"box":"Alt+Shift+H","hover":"Alt+Shift+A"})
    check(swapped["box"]=="Alt+Shift+H" and swapped["hover"]=="Alt+Shift+A","valid swapped custom hotkeys survive normalization")
    original=dict(c.cfg["hotkeys"])
    try:
        check(c.hotkey_text("box")=="Alt + Shift + A" and c.hotkey_text("hover_copy")=="Alt + Shift + C","default hotkey labels displayed")
        check(c.set_hotkey("box","Ctrl+Alt+K") and c.cfg["hotkeys"]["box"]=="Ctrl+Alt+K","custom hotkey saved through controller")
        check(c.hotkey_text("box")=="Ctrl + Alt + K" and c.desk.hotkey_edits["box"].text()=="Ctrl + Alt + K" and c.desk.box_button.toolTip()=="Ctrl + Alt + K","hotkey labels follow customization")
        c.build_menu()
        texts=[a.text() for a in c.menu.actions()]
        check(any(t.startswith("框选翻译\tCtrl+Alt+K") for t in texts),"tray menu reflects custom hotkey")
        check(not c.set_hotkey("hover","Ctrl+Alt+K") and c.cfg["hotkeys"]["hover"]=="Alt+Shift+H" and "已用于" in c.desk.hotkey_state.text(),"duplicate hotkey assignment rejected")
        check(not c.set_hotkey("stop","Ctrl+Shift") and "不支持" in c.desk.hotkey_state.text(),"modifier-only recording value rejected")
        check(c.reset_hotkeys() and c.cfg["hotkeys"]==DEFAULTS,"reset restores default hotkeys")
        edit=c.desk.hotkey_edits["stop"]
        started,ended,captured=[],[],[]
        edit.captureStarted.connect(lambda:started.append(1))
        edit.captureEnded.connect(lambda:ended.append(1))
        edit.captured.connect(captured.append)
        edit.begin()
        check(edit.recording and "请按下" in edit.text() and started,"hotkey recorder enters capture mode")
        edit.keyPressEvent(QKeyEvent(QEvent.KeyPress,Qt.Key_Control,Qt.ControlModifier))
        check(edit.recording,"modifier alone does not finish recording")
        edit.keyPressEvent(QKeyEvent(QEvent.KeyPress,Qt.Key_J,Qt.ControlModifier|Qt.AltModifier,"j"))
        check(captured==["Ctrl+Alt+J"] and ended and not edit.recording and c.cfg["hotkeys"]["stop"]=="Ctrl+Alt+J" and edit.text()=="Ctrl + Alt + J","recorded hotkey applied immediately")
        edit.begin(); before=dict(c.cfg["hotkeys"])
        edit.keyPressEvent(QKeyEvent(QEvent.KeyPress,Qt.Key_Escape,Qt.NoModifier))
        check(not edit.recording and c.cfg["hotkeys"]==before and edit.text()=="Ctrl + Alt + J","Esc cancels hotkey recording without changing binding")
        check(c.reset_hotkeys() and edit.text()=="Alt + Shift + X","reset refreshes recorder button text")
        c.desk.select(2)
        scroll=c.desk.scrolls[2]
        c.app.processEvents()
        scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
        c.app.processEvents()
        image(c.desk,"hotkeys")
        c.desk.select(0)
    finally:
        c.cfg["hotkeys"]=normalize_hotkeys(original)
        c.refresh_hotkey_labels()
    old_user=native_module.user
    class FakeUser:
        def __init__(self,occupied=()):
            self.occupied=set(occupied); self.used={}
        def RegisterHotKey(self,hwnd,ident,mods,vk):
            key=(mods&~0x4000,vk)
            if key in self.occupied or key in self.used.values():
                return 0
            self.used[ident]=key
            return 1
        def UnregisterHotKey(self,hwnd,ident):
            self.used.pop(ident,None)
            return 1
    try:
        states=[]
        fake_c=SimpleNamespace(cfg={"hotkeys":dict(DEFAULTS)},desk=SimpleNamespace(hotkey_state=SimpleNamespace(setText=states.append)),hover=SimpleNamespace(hotkey=False))
        native_module.user=FakeUser()
        native=Native.__new__(Native)
        native.c=fake_c; native.hotkeys=normalize_hotkeys(DEFAULTS); native.registered={}
        for action in GLOBAL_ACTIONS:
            native.register(action)
        native.update_status()
        check(set(native.registered.values())==set(GLOBAL_ACTIONS) and "已启用" in states[-1],"Native registers configurable global hotkeys")
        check(native.enable_copy(True) and "hover_copy" in native.registered.values(),"Native reserves copy hotkey only on demand")
        native.enable_copy(False)
        check("hover_copy" not in native.registered.values(),"Native releases copy hotkey after tooltip")
        native_module.user=FakeUser({(MOD_CONTROL|MOD_ALT,ord("K"))})
        for ident in list(native.registered):
            native_module.user.RegisterHotKey(None,ident,parse(native.hotkeys[native.registered[ident]])[0]|0x4000,parse(native.hotkeys[native.registered[ident]])[1])
        accepted,failures,old=native.apply_hotkeys(dict(native.hotkeys,box="Ctrl+Alt+K"))
        check(failures==[("box","Ctrl+Alt+K")] and accepted["box"]=="Alt+Shift+A" and native.ids["box"] in native.registered,"occupied hotkey rejected and previous binding restored")
        accepted,failures,old=native.apply_hotkeys(dict(native.hotkeys,box="Ctrl+Alt+J",hover="Ctrl+Shift+Space"))
        check(not failures and accepted["box"]=="Ctrl+Alt+J" and accepted["hover"]=="Ctrl+Shift+Space" and native.ids["hover"] in native.registered,"new hotkeys re-register immediately")
        native.suspend()
        check(not native.registered,"recording suspends global hotkeys")
        fake_c.hover.hotkey=True
        native.resume()
        check(set(native.registered.values())=={"box","hover","stop","hover_copy"},"recording completion restores active hotkeys")
        native_module.user=FakeUser({(MOD_ALT|MOD_SHIFT,ord("C"))})
        native.registered.clear()
        for action in GLOBAL_ACTIONS:
            native.register(action)
        check(not native.enable_copy(True),"occupied hover-copy hotkey is not advertised")
    finally:
        native_module.user=old_user


def appearance_checks(c,check,image):
    import hashlib
    from desktop import THEMES, BALL_STYLES, COLORS, SHAPES, palette, theme_is_dark
    from design import orb_pix, label, style_sheet, interface_colors, UI_THEMES as INTERFACE_THEMES
    import i18n
    from i18n import set_language, language, preference, tr, language_for_windows_id, resolve_language
    old=dict(c.cfg)
    try:
        check(len(THEMES)==7 and len(BALL_STYLES)==4 and len(SHAPES)>=8 and len(COLORS)>=8,"appearance catalogs expanded")
        for code,(name,ink,paper) in THEMES.items():
            c.set_option("theme",code)
            check(palette(c.cfg)==(ink,paper) and ink!=paper,"theme palette "+code)
        check(all(theme_is_dark(code) for code in ("dark","ocean","forest","contrast")) and not any(theme_is_dark(code) for code in ("light","paper","sakura")),"dark and light themes classified")
        renderings=set()
        for style in BALL_STYLES:
            c.set_option("ball_style",style)
            pix=c.ball_image()
            check(not pix.isNull() and round(pix.deviceIndependentSize().width())==old["diameter"] and pix.width()==old["diameter"]*3,"supersampled ball style renders "+style)
            rgba=pix.toImage().convertToFormat(QImage.Format_RGBA8888)
            renderings.add(hashlib.sha256(bytes(rgba.constBits())).hexdigest())
        check(len(renderings)==len(BALL_STYLES),"every ball style has distinct rendering")
        for shape in SHAPES:
            c.set_option("shape",shape)
            check(not c.ball_image().isNull(),"ball icon renders "+shape)
        c.set_option("color","#e65c3a")
        check(c.cfg["color"]=="#e65c3a" and not c.ball_image().isNull(),"custom hex ball color accepted")
        c.set_option("ball_color2","#ffcc00"); c.set_option("ball_glyph","#00ff00"); c.set_option("ball_style","gradient")
        gradient_a=hashlib.sha256(bytes(c.ball_image().toImage().convertToFormat(QImage.Format_RGBA8888).constBits())).hexdigest()
        c.set_option("ball_color2","#2a4cff")
        gradient_b=hashlib.sha256(bytes(c.ball_image().toImage().convertToFormat(QImage.Format_RGBA8888).constBits())).hexdigest()
        check(gradient_a!=gradient_b,"secondary gradient color changes ball rendering")
        c.set_option("shape","word"); c.set_option("ball_text","译")
        text_a=hashlib.sha256(bytes(c.ball_image().toImage().convertToFormat(QImage.Format_RGBA8888).constBits())).hexdigest()
        c.set_option("ball_text","AI")
        text_b=hashlib.sha256(bytes(c.ball_image().toImage().convertToFormat(QImage.Format_RGBA8888).constBits())).hexdigest()
        check(c.cfg["ball_text"]=="AI" and text_a!=text_b,"custom ball glyph text applied")
        c.set_option("diameter",80); c.set_option("opacity",55)
        check(c.ball.width()==80 and abs(c.ball.windowOpacity()-0.55)<0.03,"ball size and opacity apply")
        c.set_option("diameter",480)
        check(c.ball.width()==480 and c.cfg["diameter"]==480,"ball size supports large 480 px desktop pets")
        c.set_option("diameter",80)
        import tempfile
        from PySide6.QtGui import QColor
        with tempfile.TemporaryDirectory(prefix="lingpick-pet-frames-") as petdir:
            for i,color in enumerate(("#e65c3a","#ffb020","#2a8cff")):
                frame=QImage(256,192,QImage.Format_ARGB32); frame.fill(0)
                painter=QPainter(frame); painter.setRenderHint(QPainter.Antialiasing)
                painter.setBrush(QColor(color)); painter.setPen(Qt.NoPen); painter.drawEllipse(24+i*8,18,200,156); painter.end()
                check(frame.save(str(Path(petdir)/f"frame_{i+1:03d}.png")),"write PNG pet frame")
            c.set_option("pet_dir",petdir); c.set_option("pet_fps",10); c.set_option("ball_mode","png")
            c.app.processEvents()
            deadline=time.monotonic()+2
            while any(pix is None for pix in c.ball.frames) and time.monotonic()<deadline:
                c.app.processEvents(); time.sleep(.01)
            check(c.cfg["ball_mode"]=="png" and len(c.ball.frames)==3 and all(pix is not None for pix in c.ball.frames) and c.ball.anim_timer.isActive() and c.ball.anim_timer.interval()==100,"PNG sequence desktop pet loads natural-order frames lazily and FPS")
            check(all(round(pix.deviceIndependentSize().width())<=80 and pix.devicePixelRatio()==3.0 for pix in c.ball.frames),"pet frames rendered at supersampled resolution")
            loaded=list(c.ball.frames)
            c.set_option("pet_fps",20)
            check(c.ball.anim_timer.interval()==50 and all(a is b for a,b in zip(c.ball.frames,loaded)) and not c.ball.reload_timer.isActive(),"changing FPS updates timer only without reloading PNG frames")
            c.set_option("diameter",60)
            check(c.ball.reload_timer.isActive() and all(a is b for a,b in zip(c.ball.frames,loaded)) and c.ball.width()==60,"dragging ball size is debounced and keeps old frames responsive")
            deadline=time.monotonic()+2
            while (c.ball.reload_timer.isActive() or any(pix is None for pix in c.ball.frames)) and time.monotonic()<deadline:
                c.app.processEvents(); time.sleep(.01)
            c.app.processEvents()
            check(not c.ball.reload_timer.isActive() and len(c.ball.frames)==3 and all(pix is not None for pix in c.ball.frames) and all(a is not b for a,b in zip(c.ball.frames,loaded)) and not c.ball.warm_timer.isActive(),"debounced size change lazily rebuilds scaled PNG frames once")
            check(all(round(pix.deviceIndependentSize().width())<=60 and pix.devicePixelRatio()==3.0 for pix in c.ball.frames),"resized pet frames use new logical size at high resolution")
            c.ball.frame_index=0; c.ball.advance_frame(); first=c.ball.frame_index; c.ball.advance_frame(); c.ball.advance_frame()
            check(first==1 and c.ball.frame_index==0,"PNG pet animation loops through frames")
            check(not c.desk.previews[1].pixmap().isNull() and c.cfg["pet_dir"]==petdir,"PNG pet preview and folder setting active")
            c.set_option("ball_mode","icon")
            check(not c.ball.anim_timer.isActive() and c.ball.frames==[],"switching back to vector ball stops animation")
            c.set_option("ball_mode","png"); c.set_option("pet_dir","")
            deadline=time.monotonic()+2
            while (c.ball.reload_timer.isActive() or c.ball.frames) and time.monotonic()<deadline:
                c.app.processEvents(); time.sleep(.015)
            c.app.processEvents()
            check(c.ball.frames==[] and not c.ball.pix.isNull(),"missing PNG frames fall back to vector ball safely")
            c.set_option("ball_mode","icon")
        check(len(INTERFACE_THEMES)==6 and all(interface_colors(dict(zip(("ui_accent","ui_bg","ui_surface","ui_text"),v[1:])))["accent"]==v[1] for v in INTERFACE_THEMES.values()),"interface theme presets available")
        c.set_ui_preset("midnight")
        check(c.cfg["ui_theme"]=="midnight" and interface_colors(c.cfg)["dark"] and "#0f1820" in c.app.styleSheet(),"interface preset applies dark stylesheet live")
        c.set_ui_color("ui_accent","#ff3366")
        check(c.cfg["ui_theme"]=="custom" and c.cfg["ui_accent"]=="#ff3366" and "#ff3366" in c.app.styleSheet() and "#FF3366" in c.desk.ui_color_buttons["ui_accent"][1].text(),"custom interface color applies live and marks custom theme")
        c.set_ui_color("ui_bg","#faf7f0"); c.set_ui_color("ui_surface","#fffdf8"); c.set_ui_color("ui_text","#2b2520")
        check(all(c.cfg[key]==val for key,val in {"ui_bg":"#faf7f0","ui_surface":"#fffdf8","ui_text":"#2b2520"}.items()) and c.desk.ui_preset_combo.currentData()=="custom","independent interface colors persisted in live UI")
        c.desk.select(2)
        c.app.processEvents()
        c.desk.scrolls[2].verticalScrollBar().setValue(0)
        c.app.processEvents()
        image(c.desk,"appearance-rich")
        c.desk.change_language("en")
        check(c.cfg["language"]=="en" and "Restart" in c.desk.language_note.text(),"language choice saved with restart notice")
        c.desk.change_language("zh")
        check(c.cfg["language"]=="zh" and "重启" in c.desk.language_note.text(),"language can be switched back")
        c.desk.change_language("system")
        check(c.cfg["language"]=="system" and "Windows" in c.desk.language_note.text() and resolve_language("system") in ("zh","en"),"follow-Windows language option saved with detected target")
        check(language_for_windows_id(0x0804)=="zh" and language_for_windows_id(0x0404)=="zh" and language_for_windows_id(0x0409)=="en" and language_for_windows_id(0x0411)=="en","Windows language IDs map to bundled languages with English fallback")
        original_detector=i18n.system_language
        try:
            i18n.system_language=lambda:"en"
            set_language("system")
            check(preference()=="system" and language()=="en" and tr("外观设置")=="Appearance" and tr("  启用 AI 翻译")=="  Enable AI translation" and label("界面语言").text()=="Interface language","follow-Windows resolves English UI")
            i18n.system_language=lambda:"zh"
            set_language("system")
            check(preference()=="system" and language()=="zh" and tr("外观设置")=="外观设置","follow-Windows resolves Chinese UI")
        finally:
            i18n.system_language=original_detector
        set_language("en")
        check(language()=="en" and tr("外观设置")=="Appearance" and tr("跟随系统")=="Follow Windows","explicit English selection still works")
        set_language("zh")
        check(tr("外观设置")=="外观设置","Chinese UI restored")
    finally:
        set_language("zh")
        c.cfg.update(old)
        c.apply_interface_theme()
        c.refresh_hotkey_labels()
        c.ball.refresh()
        c.desk.refresh_ball_colors()
        c.desk.preview()
        c.desk.select(0)


def quick_checks(c,check,image):
    from quick import QUICK_ACTIONS
    check(c.cfg["ball_click"]=="quick","quick panel default click action")
    check(c.cfg["ball_buttons"]==list(QUICK_ACTIONS),"all quick actions enabled by default")
    c.build_menu()
    entry=next(action for action in c.menu.actions() if action.text()=="全部功能快捷按钮")
    entry.trigger()
    check(c.quick.isVisible(),"tray quick panel entry")
    c.quick.hide()
    check(not hasattr(c,"show_menu"),"legacy ball menu removed")
    class RightClick:
        def button(self):
            return Qt.RightButton
    c.ball.mousePressEvent(RightClick())
    check(c.quick.isVisible() and not c.menu.isVisible(),"ball right click opens quick panel")
    c.quick.hide()
    c.kind=""
    c.ball_tap()
    check(c.quick.isVisible() and not c.kind,"idle ball tap opens quick panel")
    check(set(c.quick.buttons)==set(QUICK_ACTIONS),"quick panel shows all function buttons")
    check(all(title in c.quick.buttons[key].text() for key,(title,_) in QUICK_ACTIONS.items()),"quick button labels")
    image(c.quick,"quick")
    calls=[]
    original=c.run_quick
    c.run_quick=lambda key:calls.append(key)
    c.quick.buttons["ai"].click()
    check(calls==["ai"] and not c.quick.isVisible(),"quick button runs its function and closes")
    c.run_quick=original
    c.desk.quick_checks["audio"].setChecked(False)
    check("audio" not in c.cfg["ball_buttons"] and not c.desk.quick_checks["audio"].isChecked(),"checkbox hides quick button")
    c.show_quick()
    check("audio" not in c.quick.buttons and "box" in c.quick.buttons,"quick panel respects customization")
    c.quick.hide()
    c.reset_quick()
    check(c.cfg["ball_buttons"]==list(QUICK_ACTIONS) and c.desk.quick_checks["audio"].isChecked(),"reset restores all quick buttons")
    c.desk.ball_click.setCurrentIndex(c.desk.ball_click.findData("none"))
    check(c.cfg["ball_click"]=="none","ball click action bound to UI")
    c.ball_tap()
    check(not c.quick.isVisible() and not c.kind,"ball click none does nothing")
    c.desk.ball_click.setCurrentIndex(c.desk.ball_click.findData("quick"))
    check(c.cfg["ball_click"]=="quick","ball click action restored")
    seen=[]
    original=c.start
    c.start=lambda kind:seen.append(kind)
    c.run_quick("box")
    c.run_quick("audio")
    c.run_quick("hover")
    c.run_quick("region")
    c.start=original
    check(seen==["box","audio","hover","region"],"quick actions dispatch to translation modes")


def hover_checks(c,check,wait,image):
    from hover import around, pick, placement, zoom_factor, focus_rect, zoom_window, needs_refine
    w1=Line("Green",(40,20,46,17))
    w2=Line("tea.",(92,20,30,17))
    w3=Line("Water",(220,20,54,17))
    row=Line("Green tea. Water",(40,20,234,17),(w1,w2,w3))
    han=Line("春天来了",(40,44,76,18),(Line("春",(40,44,17,18)),Line("天来了",(58,44,58,18))))
    check(pick([row,han],QPoint(110,25),"word").text=="tea","hover word excludes punctuation")
    check(pick([row,han],QPoint(95,23),"line").text=="Green tea.","hover separates columns")
    check(pick([row,han],QPoint(170,31),"line") is None,"hover ignores empty gaps")
    check(pick([row,han],QPoint(46,49),"word").text==han.text,"hover CJK keeps line")
    geometry=QRect(-1920,-150,1920,1080)
    for point in [geometry.topLeft(),geometry.topRight(),geometry.bottomLeft(),geometry.bottomRight()]:
        pos=placement(point,QRect(point,QSize(1,1)),QSize(240,120),geometry)
        bounds=QRect(pos,QSize(240,120))
        assert geometry.contains(bounds) and not bounds.contains(point)
    check(True,"tooltip stays in monitor at all four corners")
    check(around(QPoint(399,119),QSize(400,120))==QRect(0,0,400,120),"sampling window respects edge")
    check(around(QPoint(1000,500),QSize(1920,1080))==QRect(400,380,1200,240),"sampling window covers wider taller area")
    check([zoom_factor(h,1) for h in (8,12,16,20,24,32)]==[4,3,2,2,2,1] and zoom_factor(12,2)==2 and zoom_factor(16,2)==1,"font-size zoom tiers")
    tiny=Line("tiny",(900,500,80,10)); medium=Line("medium",(900,500,160,40))
    tiny_focus=focus_rect(tiny,"line",QSize(1920,1080)); medium_focus=focus_rect(medium,"line",QSize(1920,1080))
    check(tiny_focus.width()==1200 and tiny_focus.height()==150 and tiny_focus.contains(900,505),"small-font focus rect is tight and tracked")
    check(not needs_refine(medium,QRect(300,380,1200,240),zoom_factor(40,2)) and needs_refine(tiny,QRect(300,380,1200,240),zoom_factor(10,1)),"refinement only when zoom or expansion is needed")
    large_focus=focus_rect(Line("large",(500,700,900,80)),"line",QSize(3840,2160))
    check(large_focus.width()==2400 and large_focus.height()==300,"large-font focus rect expands capture range")
    check(needs_refine(Line("wide",(280,500,1100,40)),QRect(0,380,1200,240),1),"line touching probe edge triggers wider recapture")
    word_focus=focus_rect(Line("word",(900,500,90,24)),"word",QSize(1920,1080))
    check(word_focus.width()==672 and word_focus.height()==131,"word focus scales with glyph height")
    check(zoom_window(QPoint(2,3),QSize(1920,1080)).contains(2,3),"no-text retry window stays on screen near pointer")
    screen=QApplication.primaryScreen()
    cursor=screen.geometry().center()
    sample=[screen,cursor,100]
    captures=[]
    h=c.hover
    h.tip.setAttribute(Qt.WA_DontShowOnScreen)
    h.pointer=lambda:tuple(sample)
    def frame(rect):
        captures.append(rect)
        img=QImage(rect.width()*2,rect.height()*2,QImage.Format_RGB32)
        img.fill(0xffffffff)
        painter=QPainter(img)
        painter.scale(2,2)
        font=QFont("Microsoft YaHei UI")
        font.setPixelSize(18)
        painter.setFont(font)
        local=cursor-screen.geometry().topLeft()
        x=local.x()-28-rect.x()
        mid=local.y()-rect.y()
        painter.drawText(x,mid-25,"Do not select this line.")
        painter.drawText(x,mid+6,"Welcome to the world of translation.")
        painter.drawText(x,mid+37,"Do not select this line.")
        painter.end()
        return img
    h.capture=frame
    c.cfg["hover_consent"]=True
    c.cfg["mode"]="inline"
    c.languages("auto","zh")
    c.desk.hover_button.click()
    check(c.kind=="hover" and not c.panel.isVisible() and c.ball.isVisible(),"hover starts without regular panel")
    # Stub global key registration, and leave the actual system clipboard untouched.
    class Keys:
        def enable_copy(self,enabled):
            self.reserved=enabled
            return enabled
    c.native=Keys()
    h.tick()
    h.since-=.15
    h.tick()
    check(not captures,"hover waits for configured delay")
    h.since-=1
    h.tick()
    wait(lambda:not c.busy)
    check(h.line and h.line.text.startswith("Welcome") and h.result and "翻译" in h.result,
          "real high-DPI pointer OCR: "+str(h.line)+" => "+h.result)
    check(h.tip.isVisible() and h.tip.windowFlags() & Qt.WindowTransparentForInput,"click-through tooltip")
    check(c.native.reserved,"copy key only registered with a result")
    image(h.tip,"hover")
    taken=len(captures)
    h.tick()
    check(1<=taken<=2 and len(captures)==taken and captures[0].width()<=1200 and captures[0].height()<=240 and all(q.width()<=2400 and q.height()<=520 for q in captures),"bounded probe and font-sized refinement per dwell: "+str([(q.width(),q.height()) for q in captures]))
    old=c.task
    sample[1]=cursor+QPoint(8,0)
    h.tick()
    check(not h.tip.isVisible() and not h.result and not c.native.reserved,"movement hides and releases shortcut")
    c.handle("hover_translation",old,["late"])
    check(not h.tip.isVisible(),"stale result rejected")
    c.set_option("hover_scope","word")
    h.tick()
    h.since-=1
    h.tick()
    wait(lambda:not c.busy)
    check(h.line and h.line.text=="Welcome" and h.result,"hover word only: "+str(h.line))
    check(len(captures)==taken+2 and captures[-1].width()<captures[taken].width() and captures[-1].height()<captures[taken].height(),"small font triggers focused zoom recapture: "+str([(q.width(),q.height()) for q in captures]))
    sample[2]=101
    h.tick()
    check(not h.tip.isVisible(),"scroll or keyboard invalidates result")
    h.since-=1
    h.tick()
    sample[1]=cursor+QPoint(90,48)
    wait(lambda:not c.busy)
    check(not h.tip.isVisible() and not h.line,"movement during OCR cancels before paint")
    c.ball_tap()
    n=len(captures)
    h.tick()
    check(c.paused and len(captures)==n,"ball pauses hover")
    c.ball_tap()
    check(not c.paused and c.kind=="hover","ball resumes hover")
    c.open_desk(0)
    check(c.paused and c.desk.isVisible(),"workspace pauses hover")
    c.desk.hover_button.click()
    c.start("hover")
    check(not c.kind and not h.tip.isVisible() and not h.timer.isActive(),"hover toggle completely stops")
    c.native=None
