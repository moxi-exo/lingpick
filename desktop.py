from PySide6.QtCore import Qt, QSize, QTimer, QSignalBlocker, Signal
from PySide6.QtGui import QIcon, QFontDatabase, QKeySequence, QShortcut, QColor, QPixmap
from PySide6.QtWidgets import (QWidget, QMainWindow, QStackedWidget, QPlainTextEdit, QCheckBox,
    QSlider, QScrollArea, QApplication, QGridLayout, QFrame, QLineEdit, QPushButton, QColorDialog, QFileDialog, QDialog)
from design import (box, label, card, icon, button, combo, Direction, Landscape, TEAL, set_value, orb_pix, UI_THEMES)
from packs import LANG, VERSIONS, ROOT, ready
from engines import ocr_languages, BUILTIN_OCR, custom_ocr_entries, ocr_label
from quick import QUICK_ACTIONS, BALL_CLICKS
from hotkeys import ACTIONS as HOTKEY_ACTIONS, LABELS as HOTKEY_LABELS, hotkey_from_event, display as hotkey_display
from i18n import LANGUAGES, tr, resolve_language, language as ui_language
from pet_frames import frame_files

COLORS = {"#007c71":"松石绿", "#3359ae":"远山蓝", "#8453b0":"鸢尾紫", "#243749":"石墨黑",
          "#d4473f":"珊瑚红", "#e07b24":"琥珀橙", "#2e9b62":"翡翠绿", "#d44f87":"莓果粉"}
SHAPES = {"area":"扫描", "word":"译", "spark":"星光", "voice":"声波", "star":"星标", "heart":"爱心", "bolt":"闪电", "chat":"对话"}
BALL_STYLES = {"gradient":"渐变", "glass":"玻璃", "neon":"霓虹", "minimal":"极简"}
BALL_MODES = {"icon":"矢量悬浮球", "png":"PNG 序列帧桌宠"}
THEMES = {"light":("雾白","#133337","#ffffff"), "dark":("深夜","#ffffff","#152c34"),
          "paper":("暖纸","#473921","#fff3d5"), "ocean":("深海","#dff8ff","#0b3448"),
          "forest":("森野","#efffe5","#193b2d"), "sakura":("樱粉","#502437","#fff0f5"),
          "contrast":("高对比","#ffe600","#111111")}
MODES = {"popup":"悬浮窗口","inline":"原位显示"}
HOVER_SCOPES = {"line":"所在行","word":"单词优先"}
HOVER_DELAYS = {300:"0.3 秒", 500:"0.5 秒", 800:"0.8 秒", 1200:"1.2 秒"}


def rule(vertical=False):
    w = card("rule")
    if vertical:
        w.setFixedWidth(1)
    else:
        w.setFixedHeight(1)
    return w


APPRECIATION_IMAGE = ROOT / "assets" / "appreciation.png"


def appreciation_pixmap():
    return QPixmap(str(APPRECIATION_IMAGE))


class AppreciationDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setObjectName("page")
        self.setWindowTitle(tr("赞赏支持"))
        self.setModal(True)
        layout=box(self,True,13,24)
        title=label("感谢你支持圈译","section")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        self.code=label("")
        self.code.setAlignment(Qt.AlignCenter)
        self.code.setStyleSheet("background:#ffffff;border-radius:14px;padding:10px;")
        source=appreciation_pixmap()
        if source.isNull():
            self.code.setText(tr("赞赏码暂不可用"))
        else:
            self.code.setPixmap(source.scaled(QSize(520,520),Qt.KeepAspectRatio,Qt.SmoothTransformation))
            self.code.setAccessibleName("赞赏码")
        layout.addWidget(self.code,0,Qt.AlignCenter)
        self.note=label("使用微信扫一扫识别赞赏码。\n赞赏完全自愿，不影响任何功能。","muted")
        self.note.setAlignment(Qt.AlignCenter)
        self.note.setMinimumWidth(500)
        self.note.setMinimumHeight(38)
        layout.addWidget(self.note,0,Qt.AlignCenter)
        close=self.close_button=button("关闭",self.accept,"primary")
        close.setMinimumHeight(40)
        layout.addWidget(close,0,Qt.AlignCenter)
        layout.activate()
        self.setMinimumHeight(max(720,self.sizeHint().height()))


class HotkeyEdit(QPushButton):
    captured=Signal(str)
    captureStarted=Signal()
    captureEnded=Signal()
    def __init__(self,combo):
        super().__init__()
        self.setObjectName("soft")
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumWidth(178)
        self.recording=False
        self.set_combo(combo)
        self.clicked.connect(self.begin)
    def set_combo(self,combo):
        self.combo=combo
        if not self.recording:
            self.setText(hotkey_display(combo))
    def begin(self):
        if self.recording:
            return
        self.recording=True
        self.setText("请按下新快捷键…")
        self.captureStarted.emit()
        self.setFocus()
    def cancel(self):
        if self.recording:
            self.recording=False
            self.setText(hotkey_display(self.combo))
            self.captureEnded.emit()
    def keyPressEvent(self,event):
        if not self.recording:
            super().keyPressEvent(event)
            return
        key=event.key()
        if key in (Qt.Key_Control,Qt.Key_Shift,Qt.Key_Alt,Qt.Key_Meta,Qt.Key_AltGr):
            return
        if key==Qt.Key_Escape:
            self.cancel()
            event.accept()
            return
        try:
            combo=hotkey_from_event(event.modifiers(),key)
        except ValueError as exc:
            self.setText(str(exc))
            event.accept()
            return
        self.recording=False
        self.setText(hotkey_display(combo))
        self.captureEnded.emit()
        self.captured.emit(combo)
        event.accept()
    def focusOutEvent(self,event):
        self.cancel()
        super().focusOutEvent(event)


class Desk(QMainWindow):
    def __init__(self,c):
        super().__init__()
        self.c = c
        self.p = c.cfg
        self.setWindowTitle("圈译")
        self.setMinimumSize(875,605)
        self.resize(982,675)
        root = QWidget()
        self.setCentralWidget(root)
        row = box(root,False,0)
        rail = card("rail")
        rail.setFixedWidth(226 if ui_language()=="en" else 187)
        row.addWidget(rail)
        col = box(rail,True,6,(15,25,15,17))
        logo = box(None,False,9,(9,0,0,23))
        brand = label("")
        brand.setPixmap(orb_pix(side=40))
        logo.addWidget(brand)
        logo.addWidget(label("圈译","brand"),1)
        col.addLayout(logo)
        self.stack = QStackedWidget()
        row.addWidget(self.stack,1)
        self.tabs = []
        self.pills = []
        self.scrolls = {}
        for i,(title,svg,build) in enumerate([
            ("翻译工作台","home",self.workbench),("音频字幕","voice",self.audio_page),
            ("外观设置","brush",self.appearance),("语言包","pack",self.packs_page),
            ("使用与隐私","shield",self.help_page),("AI 翻译","spark",self.ai_page)]):
            b = button("   "+title,lambda i=i: self.select(i),"nav",svg)
            b.setCheckable(True)
            b.setIconSize(QSize(19,19))
            col.addWidget(b)
            self.tabs.append((b,svg))
            page = QWidget()
            page.setObjectName("page")
            self.stack.addWidget(page)
            outer = box(page,True,16,(26,23,26,23))
            head = box(None,False)
            head.addWidget(label(title,"title"),1)
            pill = label("●  本地离线","pill")
            head.addWidget(pill)
            self.pills.append(pill)
            outer.addLayout(head)
            if i in (2,3,4,5):
                scroll = QScrollArea()
                scroll.setWidgetResizable(True)
                scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                self.scrolls[i] = scroll
                content = QWidget()
                content.setObjectName("page")
                scroll.setWidget(content)
                outer.addWidget(scroll,1)
                outer = box(content,True,14,(0,0,8,0))
            build(outer)
        col.addStretch()
        self.ball_toggle = QCheckBox(tr("  显示悬浮球"))
        self.ball_toggle.setChecked(self.p["ball"])
        self.ball_toggle.toggled.connect(lambda enabled:c.set_option("ball",enabled))
        col.addWidget(self.ball_toggle,0,Qt.AlignCenter)
        col.addSpacing(10)
        col.addWidget(rule())
        col.addSpacing(4)
        col.addWidget(button("  退出圈译",c.quit,"flat","close"))
        col.addWidget(label("Windows    ·    1.21","caption"),0,Qt.AlignCenter)
        self.select(0)
        self.refresh_ai()

    def select(self,index):
        self.stack.setCurrentIndex(index)
        for i,(b,name) in enumerate(self.tabs):
            b.setChecked(i==index)
            b.setIcon(icon(name,TEAL if i==index else "#6c8085"))
        if index==3:
            self.refresh_packs()

    def refresh_ai(self):
        on = self.p["ai_on"]
        for pill in self.pills:
            pill.setText(tr("●  AI 翻译" if on else "●  本地离线"))
        if hasattr(self,"ai_button"):
            self.ai_button.setText(tr("  AI 翻译 · 已启用" if on else "  AI 翻译"))
        if hasattr(self,"ai_enable"):
            with QSignalBlocker(self.ai_enable):
                self.ai_enable.setChecked(on)
        if hasattr(self,"ai_state"):
            self.ai_state.setText(tr("当前使用：") + tr("AI 模型" if on else "内置离线模型"))

    def sync_quick_checks(self):
        chosen = self.p["ball_buttons"]
        for key,box in self.quick_checks.items():
            with QSignalBlocker(box):
                box.setChecked(key in chosen)

    def scroll_to_quick(self):
        scroll = self.scrolls.get(2)
        if scroll is not None:
            QTimer.singleShot(0, lambda: scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum()))

    def workbench(self,outer):
        hero = Landscape()
        hero.setFixedHeight(125)
        col = box(hero,True,9,(21,14,21,14))
        heading = box(None,False,13)
        heading.addWidget(label("屏幕翻译","hero"))
        heading.addWidget(label("按住鼠标拖动选区，回车翻译","heroHint"))
        heading.addStretch()
        col.addLayout(heading)
        row = box(None,False,10)
        go = button("  框选",lambda:self.c.start("box"),"white","area",hotkey_display(self.p["hotkeys"]["box"]))
        go.setIcon(icon("area",TEAL))
        self.box_button=go
        row.addWidget(go)
        row.addStretch()
        col.addLayout(row)
        outer.addWidget(hero)
        options = box(None,False,9)
        options.addWidget(label("译文显示","muted"))
        self.mode = combo(MODES,self.p["mode"],lambda v:self.c.set_option("mode",v))
        options.addWidget(self.mode)
        options.addStretch()
        self.ai_button=button("  AI 翻译",lambda:self.c.open_desk(5),"flat","spark","配置 AI 模型接口")
        options.addWidget(self.ai_button)
        options.addWidget(button("  固定区域连续翻译",lambda:self.c.start("region"),"flat","pin"))
        outer.addLayout(options)
        hover_bar = card()
        hover = box(hover_bar,False,10,(15,10,13,10))
        cursor = label("")
        cursor.setPixmap(icon("cursor",TEAL).pixmap(21,21))
        hover.addWidget(cursor)
        hover.addWidget(label("悬停翻译","section"))
        self.scope = combo(HOVER_SCOPES,self.p["hover_scope"],lambda v:self.c.set_option("hover_scope",v))
        self.scope.setToolTip("单词优先只取指针下的西文词，中日韩文字使用所在行")
        self.scope.setAccessibleName("悬停识别范围")
        hover.addWidget(self.scope)
        hover.addWidget(label("停留","muted"))
        self.delay = combo(HOVER_DELAYS,self.p["hover_ms"],lambda v:self.c.set_option("hover_ms",v))
        self.delay.setAccessibleName("悬停时间")
        hover.addWidget(self.delay)
        hover.addStretch()
        self.hover_button=button("开启悬停",self.c.hover_button,"soft",tip="停在文字上自动翻译，移开鼠标即可隐藏")
        self.hover_key=label(hotkey_display(self.p["hotkeys"]["hover"]),"caption")
        hover.addWidget(self.hover_key)
        hover.addWidget(self.hover_button)
        outer.addWidget(hover_bar)
        panel = card()
        outer.addWidget(panel,1)
        area = box(panel,True,10,(19,14,19,12))
        self.direction = Direction()
        self.direction.changed.connect(self.c.languages)
        self.direction.exchange.connect(self.c.swap)
        area.addWidget(self.direction)
        area.addWidget(rule())
        halves = box(None,False,18)
        self.input = QPlainTextEdit()
        self.input.setPlaceholderText("输入或粘贴要翻译的文字…")
        self.input.setAccessibleName("原文")
        self.input.textChanged.connect(self.c.input_changed)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText("译文将在这里显示")
        self.output.setAccessibleName("译文")
        for part,q in enumerate([self.input,self.output]):
            q.setMinimumWidth(80)
            q.setMinimumHeight(65)
            side = box(None,True,6)
            side.addWidget(q,1)
            tools = box(None,False,8)
            if part==0:
                self.count = label("0 / 5000","caption")
                tools.addWidget(self.count)
                tools.addStretch()
                tools.addWidget(button("试用例句",self.example,"flat"))
                tools.addWidget(button("",self.input.clear,"flat","trash","清空原文和译文"))
            else:
                tools.addStretch()
                self.copy = button("  复制译文",lambda:self.c.copy(self.output),"flat","copy")
                self.copy.setEnabled(False)
                tools.addWidget(self.copy)
            side.addLayout(tools)
            halves.addLayout(side,1)
            if part==0:
                halves.addWidget(rule(True))
        area.addLayout(halves,1)
        area.addWidget(rule())
        bottom = box(None,False,10)
        self.message = label("文字将发送到已配置的 AI 接口" if self.p["ai_on"] else "文字仅在本机处理","status",True)
        bottom.addWidget(self.message,1)
        self.go = button("翻译    Ctrl + Enter",self.c.manual,"primary")
        bottom.addWidget(self.go)
        area.addLayout(bottom)
        self.keys = [QShortcut(QKeySequence(k),self,activated=self.c.manual) for k in ("Ctrl+Return","Ctrl+Enter")]

    def example(self):
        self.c.languages("auto","zh")
        self.input.setPlainText("Welcome to the world of translation.")
        self.c.manual()

    def audio_page(self,outer):
        panel = card()
        area = box(panel,True,18,24)
        outer.addWidget(panel)
        area.addWidget(label("将电脑正在播放的声音实时翻译成字幕","section",True))
        area.addWidget(label("适用于视频、直播和游戏。只读取默认播放设备的系统声音，其他应用同时播放的声音也可能被识别。","muted",True))
        row = box(None,False,12)
        row.addWidget(label("原声","muted"))
        self.voice_from = combo({"en":"英语","zh":"简体中文"},self.p["voice_src"],self.c.change_voice)
        self.voice_to = combo({k:v for k,v in LANG.items() if k!="auto"}, self.p["voice_dst"],self.c.change_voice_target)
        row.addWidget(self.voice_from,1)
        row.addWidget(label("译为","muted"))
        row.addWidget(self.voice_to,1)
        area.addLayout(row)
        area.addWidget(rule())
        area.addWidget(label("不用麦克风，不保存录音。请先确认有权处理正在播放的内容。点暂停、最小化或关闭字幕可停止采集。","muted",True))
        area.addWidget(button("  开始音频字幕",lambda:self.c.start("audio"),"primary","voice"),0,Qt.AlignLeft)
        outer.addWidget(label("中英语音识别包已内置。选择相同的两种语言即可只看转写。","muted",True))
        outer.addStretch()

    def appearance(self,outer):
        self.previews = []
        ui_panel = card()
        ui_area = box(ui_panel,True,10,18)
        outer.addWidget(ui_panel)
        ui_area.addWidget(label("界面主题","section"))
        ui_area.addWidget(label("选择整套界面配色，或单独调整强调色、页面背景、面板底色和文字颜色；修改立即生效并保存在本机。","muted",True))
        ui_row = box(None,False,12)
        ui_row.addWidget(label("预设","muted"))
        choices = {k:v[0] for k,v in UI_THEMES.items()}
        choices["custom"] = "自定义"
        self.ui_preset_combo = combo(choices,self.p["ui_theme"],self.c.set_ui_preset)
        self.ui_preset_combo.setAccessibleName("界面主题预设")
        self.ui_preset_combo.setMinimumWidth(170)
        ui_row.addWidget(self.ui_preset_combo)
        ui_row.addStretch()
        ui_area.addLayout(ui_row)
        ui_grid = QGridLayout()
        ui_grid.setHorizontalSpacing(10)
        ui_grid.setVerticalSpacing(8)
        self.ui_color_buttons = {}
        for i,(key,title) in enumerate((("ui_accent","强调色"),("ui_bg","页面背景"),("ui_surface","面板底色"),("ui_text","文字颜色"))):
            ui_grid.addWidget(label(title,"muted"),i//2,2*(i%2))
            chip = button("",lambda key=key:self.pick_ui_color(key),"soft")
            chip.setMinimumWidth(182)
            chip.setAccessibleName(title)
            ui_grid.addWidget(chip,i//2,2*(i%2)+1)
            self.ui_color_buttons[key] = (title,chip)
        ui_area.addLayout(ui_grid)
        self.refresh_ui_theme()
        lang_panel = card()
        lang_area = box(lang_panel,True,9,18)
        outer.addWidget(lang_panel)
        lang_area.addWidget(label("界面语言","section"))
        lang_area.addWidget(label("跟随 Windows 系统语言；不支持的系统语言使用 English。","muted",True))
        lang_row = box(None,False,12)
        self.language_combo = combo(LANGUAGES,self.p["language"],self.change_language)
        self.language_combo.setAccessibleName("界面语言")
        self.language_combo.setMinimumWidth(180)
        lang_row.addWidget(self.language_combo)
        self.language_note = label(tr("重启圈译后生效"),"muted")
        lang_row.addWidget(self.language_note,1)
        lang_area.addLayout(lang_row)
        for title,which in (("译文样式","text"),("悬浮球","ball")):
            panel = card()
            area = box(panel,True,11,18)
            outer.addWidget(panel)
            area.addWidget(label(title,"section"))
            view = label("")
            view.setAlignment(Qt.AlignCenter)
            view.setFixedHeight(92)
            area.addWidget(view)
            self.previews.append(view)
            if which=="text":
                fonts = {k:k for k in ["Microsoft YaHei UI","SimSun","KaiTi","SimHei","Segoe UI"]+QFontDatabase.families() if not k.startswith("@")}
                items = [("字体","font",fonts),("字形","weight",{"normal":"常规","bold":"粗体","italic":"斜体"}),
                         ("配色","theme",{k:v[0] for k,v in THEMES.items()}),("字号","size",(12,36)),
                         ("文字不透明度","text_alpha",(25,100)),("底色不透明度","back_alpha",(0,100))]
            else:
                color_choices = dict(COLORS)
                if self.p["color"] not in color_choices:
                    color_choices[self.p["color"]] = "自定义 "+self.p["color"]
                items = [("模式","ball_mode",BALL_MODES),("样式","ball_style",BALL_STYLES),("图标","shape",SHAPES),
                         ("颜色","color",color_choices),("大小","diameter",(36,480)),("不透明度","opacity",(20,100))]
            grid = QGridLayout()
            grid.setSpacing(12)
            for i,(desc,key,choices) in enumerate(items):
                r,k = i//2,3*(i%2)
                grid.addWidget(label(desc,"muted"),r,k)
                if isinstance(choices,dict):
                    w = combo(choices,self.p[key],lambda val,key=key:self.c.set_option(key,val))
                    w.setMinimumWidth(100)
                    w.setMaximumWidth(245)
                    if key=="color":
                        self.ball_color_combo=w
                        w.setAccessibleName("悬浮球颜色")
                    grid.addWidget(w,r,k+1,1,2)
                else:
                    w = QSlider(Qt.Horizontal)
                    w.setRange(*choices)
                    w.setValue(self.p[key])
                    value = label(str(w.value()),"muted")
                    value.setFixedWidth(30)
                    w.valueChanged.connect(lambda n,key=key,t=value:(t.setText(str(n)),self.c.set_option(key,n)))
                    grid.addWidget(w,r,k+1)
                    grid.addWidget(value,r,k+2)
            area.addLayout(grid)
            if which=="ball":
                color_row = box(None,False,8)
                color_row.addWidget(button("自定义主色…",lambda:self.pick_ball_color("color"),"soft"))
                self.ball_secondary_button=button("",lambda:self.pick_ball_color("ball_color2"),"soft")
                color_row.addWidget(self.ball_secondary_button)
                self.ball_glyph_button=button("",lambda:self.pick_ball_color("ball_glyph"),"soft")
                color_row.addWidget(self.ball_glyph_button)
                color_row.addStretch()
                area.addLayout(color_row)
                text_row = box(None,False,9)
                text_row.addWidget(label("自定义图标文字","muted"))
                self.ball_text_edit=QLineEdit(self.p["ball_text"])
                self.ball_text_edit.setMaxLength(4)
                self.ball_text_edit.setFixedWidth(82)
                self.ball_text_edit.setAlignment(Qt.AlignCenter)
                self.ball_text_edit.setAccessibleName("自定义图标文字")
                self.ball_text_edit.textChanged.connect(lambda value:self.c.set_option("ball_text",value.strip() or "译"))
                text_row.addWidget(self.ball_text_edit)
                text_row.addWidget(label("1–4 个字符；选择「译」字图标时显示","muted"))
                text_row.addStretch()
                area.addLayout(text_row)
                pet_row = box(None,False,8)
                pet_row.addWidget(label("序列帧文件夹","muted"))
                self.pet_dir_edit=QLineEdit(self.p["pet_dir"])
                self.pet_dir_edit.setReadOnly(True)
                self.pet_dir_edit.setPlaceholderText(tr("选择包含 PNG 序列帧的文件夹"))
                self.pet_dir_edit.setAccessibleName("PNG 序列帧文件夹")
                pet_row.addWidget(self.pet_dir_edit,1)
                pet_row.addWidget(button("选择文件夹…",self.pick_pet_folder,"soft"))
                pet_row.addWidget(button("清除",self.clear_pet_folder,"flat"))
                area.addLayout(pet_row)
                fps_row = box(None,False,10)
                fps_row.addWidget(label("帧率","muted"))
                self.pet_fps=QSlider(Qt.Horizontal)
                self.pet_fps.setRange(1,30)
                self.pet_fps.setValue(self.p["pet_fps"])
                self.pet_fps.setMaximumWidth(190)
                self.pet_fps_value=label(f"{self.p['pet_fps']} fps","muted")
                self.pet_fps.valueChanged.connect(lambda n:(self.pet_fps_value.setText(f"{n} fps"),self.c.set_option("pet_fps",n)))
                fps_row.addWidget(self.pet_fps)
                fps_row.addWidget(self.pet_fps_value)
                self.pet_note=label("", "muted")
                fps_row.addWidget(self.pet_note,1)
                area.addLayout(fps_row)
                self.update_pet_note()
                self.refresh_ball_colors()
        panel = card()
        area = box(panel,True,10,18)
        outer.addWidget(panel)
        area.addWidget(label("悬浮球快捷面板","section"))
        area.addWidget(label("自定义轻点悬浮球的动作，以及快捷面板里显示的按钮。进行中的悬浮任务仍优先响应恢复或暂停；轻点或右键悬浮球都可打开快捷面板。","muted",True))
        row = box(None,False,10)
        row.addWidget(label("轻点悬浮球","muted"))
        self.ball_click = combo(BALL_CLICKS,self.p["ball_click"],lambda v:self.c.set_option("ball_click",v))
        self.ball_click.setAccessibleName("轻点悬浮球动作")
        row.addWidget(self.ball_click,1)
        area.addLayout(row)
        area.addWidget(rule())
        area.addWidget(label("快捷面板按钮","muted"))
        grid = QGridLayout()
        grid.setSpacing(8)
        self.quick_checks = {}
        for i,(key,(title,glyph)) in enumerate(QUICK_ACTIONS.items()):
            cb = QCheckBox("  "+title)
            cb.setChecked(key in self.p["ball_buttons"])
            cb.setAccessibleName("快捷面板按钮："+title)
            cb.toggled.connect(lambda on,k=key:self.c.toggle_quick(k,on))
            grid.addWidget(cb,i//2,i%2)
            self.quick_checks[key]=cb
        area.addLayout(grid)
        area.addWidget(button("重置为全部功能",self.c.reset_quick,"soft"),0,Qt.AlignLeft)
        panel = card()
        area = box(panel,True,10,18)
        outer.addWidget(panel)
        area.addWidget(label("自定义快捷键","section"))
        area.addWidget(label("点击右侧按键后直接按下新的组合键，至少包含 Ctrl、Alt、Shift、Win 之一；F1–F24 可单独使用。按 Esc 取消录入。修改后立即生效并保存在本机。","muted",True))
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)
        self.hotkey_edits = {}
        for row,(action,title) in enumerate(HOTKEY_LABELS.items()):
            grid.addWidget(label(title,"muted"),row,0)
            edit = HotkeyEdit(self.p["hotkeys"][action])
            edit.setAccessibleName("快捷键："+title)
            edit.captureStarted.connect(self.c.begin_hotkey_capture)
            edit.captureEnded.connect(self.c.end_hotkey_capture)
            edit.captured.connect(lambda combo,action=action:self.c.set_hotkey(action,combo))
            grid.addWidget(edit,row,1)
            self.hotkey_edits[action]=edit
        grid.setColumnStretch(1,1)
        area.addLayout(grid)
        area.addWidget(label("「复制悬停译文」只在悬停结果气泡显示时占用组合键；若被其他程序占用，气泡不会显示复制提示。在这里录入时旧的全局快捷键会暂时停用，取消或录入完成后自动恢复。","muted",True))
        area.addWidget(button("恢复默认快捷键",self.c.reset_hotkeys,"soft"),0,Qt.AlignLeft)
        self.preview()
        outer.addStretch()

    def change_language(self,code):
        self.c.set_option("language",code)
        target=resolve_language(code)
        if code=="system":
            note=("已保存：重启后将跟随 Windows 系统语言，使用简体中文界面。" if target=="zh" else
                  "Saved: LingPick will follow the Windows system language and use English after restart.")
        elif target=="en":
            note="Saved. Restart LingPick to apply the English interface."
        else:
            note="已保存，重启圈译后界面将切换为简体中文。"
        self.language_note.setText(note)

    def show_appreciation(self):
        dialog=AppreciationDialog(self)
        dialog.exec()

    def refresh_ui_theme(self):
        if not hasattr(self,"ui_preset_combo"):
            return
        with QSignalBlocker(self.ui_preset_combo):
            self.ui_preset_combo.setCurrentIndex(max(0,self.ui_preset_combo.findData(self.p["ui_theme"])))
        for key,(title,chip) in self.ui_color_buttons.items():
            value=self.p[key]
            foreground="#0c1b1f" if QColor(value).lightness()>155 else "#ffffff"
            chip.setText(tr(title)+"  "+value.upper())
            chip.setStyleSheet(f"background:{value};color:{foreground};border:1px solid {foreground}55;font-weight:600;")

    def pick_ui_color(self,key):
        titles={"ui_accent":"强调色","ui_bg":"页面背景","ui_surface":"面板底色","ui_text":"文字颜色"}
        color=QColorDialog.getColor(QColor(self.p[key]),self,tr("选择界面颜色")+" · "+tr(titles[key]))
        if color.isValid():
            self.c.set_ui_color(key,color.name())

    def pick_pet_folder(self):
        folder=QFileDialog.getExistingDirectory(self,tr("选择 PNG 序列帧文件夹"),self.p.get("pet_dir") or "")
        if not folder:
            return
        self.c.set_option("pet_dir",folder)
        self.pet_dir_edit.setText(folder)
        self.update_pet_note()

    def clear_pet_folder(self):
        self.c.set_option("pet_dir","")
        self.pet_dir_edit.clear()
        self.update_pet_note()

    def update_pet_note(self):
        if not hasattr(self,"pet_note"):
            return
        files=frame_files(self.p.get("pet_dir",""))
        if files:
            self.pet_note.setText(f"{len(files)} 帧 PNG · "+(tr("正在播放动画") if self.p.get("ball_mode")=="png" else tr("切换到 PNG 序列帧桌宠模式后播放")))
        elif self.p.get("pet_dir"):
            self.pet_note.setText(tr("该文件夹没有可用的 PNG 帧"))
        else:
            self.pet_note.setText(tr("选择包含按顺序编号的透明 PNG 帧的文件夹"))

    def refresh_ball_colors(self):
        if not hasattr(self,"ball_secondary_button"):
            return
        for key,title,widget in (("ball_color2","辅色",self.ball_secondary_button),("ball_glyph","图标色",self.ball_glyph_button)):
            value=self.p[key]
            foreground="#0c1b1f" if QColor(value).lightness()>155 else "#ffffff"
            widget.setText(tr(title)+"  "+value.upper())
            widget.setStyleSheet(f"background:{value};color:{foreground};border:1px solid {foreground}55;font-weight:600;")

    def pick_ball_color(self,key="color"):
        titles={"color":"主色","ball_color2":"辅色","ball_glyph":"图标色"}
        color=QColorDialog.getColor(QColor(self.p[key]),self,tr("选择悬浮球颜色")+" · "+tr(titles.get(key,"颜色")))
        if not color.isValid():
            return
        name=color.name()
        self.c.set_option(key,name)
        if key=="color":
            index=self.ball_color_combo.findData(name)
            if index<0:
                self.ball_color_combo.addItem(tr("自定义颜色")+" "+name,name)
                index=self.ball_color_combo.findData(name)
            self.ball_color_combo.setCurrentIndex(index)
        self.refresh_ball_colors()

    def refresh_hotkeys(self):
        if not hasattr(self,"hotkey_edits"):
            return
        current = self.c.cfg["hotkeys"]
        for action,edit in self.hotkey_edits.items():
            edit.set_combo(current[action])
        self.hover_key.setText(hotkey_display(current["hover"]))
        tip = hotkey_display(current["box"])
        self.box_button.setToolTip(tip)
        self.box_button.setAccessibleName(tip)

    def preview(self):
        text,ball = self.previews
        text.setText(tr("山色映入湖心    Morning light"))
        style_text(text,self.p)
        paper=palette(self.p)[1]
        border="#3a515b" if theme_is_dark(self.p["theme"]) else "#d7e3e5"
        ball.setStyleSheet(f"background:{paper};border:1px solid {border};border-radius:10px;")
        ball.setPixmap(self.c.ball_image())
        from PySide6.QtWidgets import QGraphicsOpacityEffect
        effect = QGraphicsOpacityEffect(ball)
        effect.setOpacity(self.p["opacity"]/100)
        ball.setGraphicsEffect(effect)

    def packs_page(self,outer):
        card1 = card()
        col = box(card1,True,12,18)
        outer.addWidget(card1)
        col.addWidget(label("离线翻译包","section"))
        col.addWidget(label("中英双向已内置。下载其他语言会从 Argos 获取该语言与英语的双向模型，非英语之间经英语转译。仅下载时联网。","muted",True))
        self.install_note = label("","status",True)
        col.addWidget(self.install_note)
        self.installers = {}
        for code in VERSIONS:
            row = box(None,False,12)
            row.addWidget(label(LANG[code]+"   ↔   英语"),1)
            install = button("下载", lambda k=code:self.c.download(k),"soft")
            install.setFixedWidth(105)
            row.addWidget(install)
            self.installers[code] = install
            col.addLayout(row)
        card_ocr = card()
        ocr_col = box(card_ocr,True,9,18)
        outer.addWidget(card_ocr)
        ocr_col.addWidget(label("OCR 文字识别模型","section"))
        ocr_col.addWidget(label("已内置俄语、英语离线 OCR。可添加 Tesseract 的 .traineddata 模型（如 ukr、deu、jpn），模型保存在本机用户目录，启用后自动取词会优先采用高置信度结果。","muted",True))
        ocr_col.addWidget(button("添加 OCR 模型…",self.c.add_ocr,"soft","pack"),0,Qt.AlignLeft)
        self.ocr_rows = box(None,True,6)
        ocr_col.addLayout(self.ocr_rows)
        self.ocr_note = label("","status",True)
        ocr_col.addWidget(self.ocr_note)
        card2 = card()
        extra = box(card2,True,10,18)
        outer.addWidget(card2)
        extra.addWidget(label("Windows 屏幕文字识别","section"))
        try:
            langs = "、".join(LANG.get(x,x) for x in ocr_languages()) or "无"
        except Exception:
            langs = "暂不可用"
        extra.addWidget(label("已安装  "+langs+"。程序另内置俄语、英语离线 OCR，自动模式可直接识别俄语屏幕文字；其他未内置的语种请在 Windows 语言选项中安装对应 OCR 组件。","muted",True))
        import os
        extra.addWidget(button("打开 Windows 语言设置",lambda:os.startfile("ms-settings:regionlanguage"),"soft"),0,Qt.AlignLeft)
        outer.addStretch()

    def refresh_packs(self):
        for code,b in self.installers.items():
            done = ready(code+"_en") and ready("en_"+code)
            b.setText(tr("已就绪" if done else "下载"))
            b.setEnabled(not done and not self.c.installing)
        self.refresh_ocr()

    def refresh_ocr(self):
        while self.ocr_rows.count():
            item=self.ocr_rows.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for code,name in BUILTIN_OCR.items():
            row=QWidget()
            layout=box(row,False,8)
            layout.addWidget(label(f"{name}（{code}）", "", True),1)
            layout.addWidget(label("内置 · 已启用","caption"))
            self.ocr_rows.addWidget(row)
        entries=custom_ocr_entries()
        for entry in entries:
            code=entry["code"]
            row=QWidget()
            layout=box(row,False,8)
            layout.addWidget(label(f"{ocr_label(code)}（{code}）","",True),1)
            toggle=QCheckBox(tr("启用"))
            toggle.setChecked(entry["enabled"])
            toggle.toggled.connect(lambda checked,code=code:self.c.toggle_ocr(code,checked))
            layout.addWidget(toggle)
            layout.addWidget(button("移除",lambda code=code:self.c.remove_ocr(code),"flat","trash"))
            self.ocr_rows.addWidget(row)
        if not entries:
            self.ocr_rows.addWidget(label("尚未添加自定义模型，当前仅使用内置的俄语、英语模型。","muted",True))
        enabled=len(BUILTIN_OCR)+sum(entry["enabled"] for entry in entries)
        if not self.ocr_note.text():
            self.ocr_note.setText(f"当前已启用 {enabled} 个 Tesseract OCR 模型。")

    def ai_page(self,outer):
        panel=card()
        area=box(panel,True,11,20)
        outer.addWidget(panel)
        area.addWidget(label("接入 AI 模型辅助翻译","section"))
        area.addWidget(label("使用兼容 OpenAI Chat Completions 的接口。启用后，文字、屏幕、悬停和音频字幕的翻译改用 AI 模型；关闭后继续使用内置离线模型。","muted",True))
        self.ai_enable=QCheckBox(tr("  启用 AI 翻译"))
        self.ai_enable.setChecked(self.p["ai_on"])
        self.ai_enable.toggled.connect(lambda checked:self.c.set_option("ai_on",checked))
        area.addWidget(self.ai_enable)
        area.addWidget(rule())
        grid=QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        grid.addWidget(label("API 地址","muted"),0,0)
        self.ai_url=QLineEdit(self.p["ai_url"])
        self.ai_url.setPlaceholderText("https://api.openai.com/v1")
        self.ai_url.setAccessibleName("AI API 地址")
        self.ai_url.textChanged.connect(lambda text:self.c.set_option("ai_url",text))
        grid.addWidget(self.ai_url,0,1)
        grid.addWidget(label("API 密钥","muted"),1,0)
        self.ai_key=QLineEdit(self.p["ai_key"])
        self.ai_key.setEchoMode(QLineEdit.Password)
        self.ai_key.setPlaceholderText(tr("本地接口可留空"))
        self.ai_key.setAccessibleName("AI API 密钥")
        self.ai_key.textChanged.connect(lambda text:self.c.set_option("ai_key",text))
        grid.addWidget(self.ai_key,1,1)
        show_key=QCheckBox("显示")
        show_key.toggled.connect(lambda on:self.ai_key.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password))
        grid.addWidget(show_key,1,2)
        grid.addWidget(label("模型名称","muted"),2,0)
        self.ai_model=QLineEdit(self.p["ai_model"])
        self.ai_model.setPlaceholderText("例如 gpt-4o-mini 或 deepseek-chat")
        self.ai_model.setAccessibleName("AI 模型名称")
        self.ai_model.textChanged.connect(lambda text:self.c.set_option("ai_model",text))
        grid.addWidget(self.ai_model,2,1)
        grid.setColumnStretch(1,1)
        area.addLayout(grid)
        area.addWidget(label("示例：OpenAI 用 https://api.openai.com/v1 与 gpt-4o-mini；DeepSeek 用 https://api.deepseek.com/v1 与 deepseek-chat。也可填写完整的 /chat/completions 地址，或本地兼容服务。","muted",True))
        area.addWidget(label("启用后，识别出的原文会发送到该接口；原文语言选「自动检测」时由模型判断语种。截图和音频不会发送。API 密钥保存在本机用户设置文件，请勿在共享电脑上保存。","muted",True))
        row=box(None,False,10)
        self.ai_test=button("测试连接",self.c.test_ai,"soft","spark")
        row.addWidget(self.ai_test)
        row.addWidget(button("清空密钥",lambda:self.ai_key.clear(),"flat","trash"))
        row.addStretch()
        area.addLayout(row)
        self.ai_state=label("当前使用："+("AI 模型" if self.p["ai_on"] else "内置离线模型"),"muted")
        area.addWidget(self.ai_state)
        self.ai_status=label("","status",True)
        area.addWidget(self.ai_status)
        outer.addStretch()

    def help_page(self,outer):
        for title,notes in [
            ("快捷操作","默认快捷键（可在「外观设置 → 自定义快捷键」中修改）：\nAlt + Shift + H     开启或关闭悬停翻译\nAlt + Shift + C     复制当前悬停译文（仅结果气泡显示时）\nAlt + Shift + A     框选翻译\nAlt + Shift + X     结束当前悬浮任务\n\n悬浮球轻点或右键打开全部功能快捷按钮。框选后可拖动或调整八个控制点，回车确认，Esc 取消。"),
            ("悬浮球快捷面板","轻点悬浮球打开快捷面板，可一键启动框选、固定区域连续、悬停翻译、音频字幕、文字翻译、AI 翻译、外观设置、语言包、使用与隐私等功能。可在「外观设置 → 悬浮球快捷面板」更改轻点动作并勾选要显示的按钮。悬停中或最小化时，轻点仍优先执行暂停、继续或恢复。"),
            ("鼠标悬停","开启后，把鼠标停在文字上即可。程序会按命中文字的实际字高自动放大焦点重新取词，大字号和长行会相应扩大取词范围；指针移开，译文自动隐藏。选择「单词优先」可单独翻译西文单词。单击带角标的球暂停或继续，右键打开快捷面板可结束。返回工作台会先暂停。悬停时仅读取指针附近的区域，离开敏感页面再开启。"),
            ("AI 翻译","在左侧「AI 翻译」页填写兼容 OpenAI Chat Completions 的 API 地址、密钥和模型，勾选「启用 AI 翻译」后，文字、屏幕、悬停和音频字幕的翻译由该模型生成。点「测试连接」可检查接口。启用后识别出的文字会发送到所配置的接口，截图和音频不会发送；关闭后使用内置离线模型。原文语言选「自动检测」时，由模型逐条判断语种并译成所选目标语言，不依赖离线语言包；屏幕取词可使用内置或自定义 OCR 模型。"),
            ("窗口与后台","悬浮窗顶部可以拖动。点减号暂停并收回悬浮球，再点球恢复任务。原位模式下，工具栏自动收起时译文仍在显示。关闭工作台后可从托盘恢复，右键托盘可彻底退出。"),
            ("数据与隐私","文字识别和语音识别在本机执行。默认翻译在本机离线完成；启用 AI 翻译后，识别出的文字会发送到你配置的 API。截图仅用于当前任务，不写入文件。电脑保存界面偏好、语言模型和 API 设置。复制会将译文放入系统剪贴板。屏幕共享、密码和支付场景请先停止翻译。"),
            ("模型与许可","屏幕文字优先由内置 Tesseract 识别俄语，其他由 Windows OCR 识别。离线翻译使用 Argos 提供的 OPUS-MT 模型和 CTranslate2，系统音频由 Vosk 转写。译文和字幕可能有误，重要信息请核对原文。")]:
            panel = card()
            col = box(panel,True,10,19)
            outer.addWidget(panel)
            col.addWidget(label(title,"section"))
            col.addWidget(label(notes,"muted",True))
            if title=="快捷操作":
                self.hotkey_state=label("","status",True)
                col.addWidget(self.hotkey_state)
            if title=="数据与隐私":
                def reset():
                    self.c.set_option("consent",False)
                    self.c.set_option("hover_consent",False)
                    self.reset_consent.setText("下次启动屏幕翻译时会再次询问")
                self.reset_consent=button("重置读屏确认",reset,"soft")
                col.addWidget(self.reset_consent,0,Qt.AlignLeft)
        thanks=card()
        thanks_col=box(thanks,True,9,19)
        outer.addWidget(thanks)
        thanks_col.addWidget(label("赞赏支持","section"))
        thanks_col.addWidget(label("如果圈译对你的工作或学习有帮助，欢迎请作者喝杯咖啡。赞赏完全自愿，不影响任何功能，也不解锁额外功能。","muted",True))
        self.appreciation_button=button("打开赞赏码",self.show_appreciation,"soft","heart")
        thanks_col.addWidget(self.appreciation_button,0,Qt.AlignLeft)
        thanks_col.addWidget(label("赞赏码仅在点击后于弹窗中显示，不会直接展示在本页。查看功能不联网，也不会读取或保存你的支付信息。","caption",True))
        outer.addStretch()

    def closeEvent(self,event):
        event.ignore()
        self.hide()
        self.c.sync_ball()


def palette(cfg):
    _,ink,paper = THEMES.get(cfg["theme"],THEMES["light"])
    return ink,paper


def theme_is_dark(code):
    _,_,paper = THEMES.get(code,THEMES["light"])
    return QColor(paper).lightness() < 128


def style_text(view,p):
    fg,bg=palette(p)
    def rgba(h,v):
        return "rgba("+",".join(str(int(h[i:i+2],16)) for i in [1,3,5])+","+str(round(v*2.55))+")"
    view.setStyleSheet('font-family:"'+p["font"].replace('"','')+'";font-size:'+str(p["size"])+'px;'
                       +'font-weight:'+("bold" if p["weight"]=="bold" else "normal")+';'
                       +'font-style:'+("italic" if p["weight"]=="italic" else "normal")+';'
                       +'color:'+rgba(fg,p["text_alpha"])+';background:'+rgba(bg,p["back_alpha"])+';'
                       +'border-radius:8px;padding:7px;')
