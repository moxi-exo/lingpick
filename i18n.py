"""Interface language for the Windows app. UI is rebuilt on launch, so switching is saved for next start."""
import ctypes

LANGUAGES = {"system":"跟随系统", "zh":"简体中文", "en":"English"}
_preference = "zh"
_language = "zh"

EN = {
    "圈译":"LingPick", "跟随系统":"Follow Windows", "交换语言":"Swap languages", "自动检测":"Auto detect", "简体中文":"Simplified Chinese",
    "英语":"English", "日语":"Japanese", "韩语":"Korean", "法语":"French", "德语":"German", "西班牙语":"Spanish",
    "意大利语":"Italian", "葡萄牙语":"Portuguese", "俄语":"Russian", "阿拉伯语":"Arabic", "手写":"Handwriting",
    "Windows 屏幕文字识别":"Windows screen OCR", "翻译工作台":"Workspace", "音频字幕":"Audio captions",
    "外观设置":"Appearance", "语言包":"Language packs", "使用与隐私":"Usage and privacy", "AI 翻译":"AI translation",
    "●  本地离线":"●  Local offline", "●  AI 翻译":"●  AI translation", "退出圈译":"Exit LingPick",
    "显示悬浮球":"Show floating ball", "配置 AI 模型接口":"Configure AI model endpoint",
    "翻译工作台":"Workspace", "屏幕翻译":"Screen translation", "按住鼠标拖动选区，回车翻译":"Drag to select an area, Enter to translate",
    "框选":"Box select", "译文显示":"Translation display", "悬浮窗口":"Floating window", "原位显示":"Inline display",
    "固定区域连续翻译":"Fixed-region translation", "悬停翻译":"Hover translation", "开启悬停":"Start hovering",
    "继续悬停":"Resume hovering", "开启悬停翻译":"Start hover translation", "所在行":"Whole line", "单词优先":"Word first",
    "停留":"Dwell", "0.3 秒":"0.3 s", "0.5 秒":"0.5 s", "0.8 秒":"0.8 s", "1.2 秒":"1.2 s",
    "开启或关闭悬停翻译":"Turn hover translation on or off", "停在文字上自动翻译，移开鼠标即可隐藏":"Translate text under the pointer automatically; hide when moving away",
    "单词优先只取指针下的西文词，中日韩文字使用所在行":"Word first picks only the Western word under the pointer; CJK text uses the whole line",
    "原文":"Source", "译文":"Translation", "原文语言":"Source language", "目标语言":"Target language",
    "输入或粘贴要翻译的文字…":"Type or paste text to translate…", "译文将在这里显示":"Translation will appear here",
    "0 / 5000":"0 / 5000", "试用例句":"Try example", "清空原文和译文":"Clear source and translation",
    "复制译文":"Copy translation", "翻译    Ctrl + Enter":"Translate    Ctrl + Enter", "翻译  ↵":"Translate  ↵",
    "文字仅在本机处理":"Text is processed on this device", "文字将发送到已配置的 AI 接口":"Text will be sent to the configured AI endpoint",
    "本地离线":"Local offline", "AI 翻译 · 已启用":"AI translation · On", "内置离线模型":"Built-in offline model", "AI 模型":"AI model",
    "将电脑正在播放的声音实时翻译成字幕":"Turn audio playing on this computer into translated captions",
    "适用于视频、直播和游戏。只读取默认播放设备的系统声音，其他应用同时播放的声音也可能被识别。":"For videos, livestreams and games. Reads system playback from the default output device; other apps playing at the same time may also be captured.",
    "原声":"Audio", "译为":"Into", "开始音频字幕":"Start audio captions",
    "不用麦克风，不保存录音。请先确认有权处理正在播放的内容。点暂停、最小化或关闭字幕可停止采集。":"Uses no microphone and saves no recordings. Make sure you may process the audio. Pause, minimize or close captions to stop capture.",
    "中英语音识别包已内置。选择相同的两种语言即可只看转写。":"English and Chinese speech packs are built in. Choose the same source and target to see transcription only.",
    "译文样式":"Translation style", "悬浮球":"Floating ball", "字体":"Font", "字形":"Style", "常规":"Regular", "粗体":"Bold", "斜体":"Italic",
    "配色":"Theme", "雾白":"Mist", "深夜":"Midnight", "暖纸":"Warm paper", "深海":"Deep ocean", "森野":"Forest", "樱粉":"Sakura", "高对比":"High contrast",
    "浅色":"Light", "深色":"Dark", "暖纸":"Warm paper", "字号":"Font size", "文字不透明度":"Text opacity", "底色不透明度":"Background opacity",
    "图标":"Icon", "扫描":"Scan", "译":"Word", "星光":"Sparkle", "声波":"Voice", "星标":"Star", "爱心":"Heart", "闪电":"Bolt", "对话":"Chat",
    "颜色":"Color", "松石绿":"Teal", "远山蓝":"Mountain blue", "鸢尾紫":"Iris purple", "石墨黑":"Graphite",
    "珊瑚红":"Coral red", "琥珀橙":"Amber orange", "翡翠绿":"Emerald green", "莓果粉":"Berry pink",
    "选择悬浮球颜色":"Choose floating-ball color", "自定义颜色":"Custom color", "山色映入湖心    Morning light":"Mountain colors on the lake    Morning light",
    "自定义主题配色，并选择悬浮球的样式、图标、颜色、大小、不透明度和快捷面板内容。":"Customize translation theme colors and the floating ball's style, icon, color, size, opacity and quick-panel content.",
    "跟随 Windows 系统语言；不支持的系统语言使用 English。":"Follow the Windows display language. Unsupported system languages use English.",
    "界面主题":"Interface theme", "预设":"Preset", "自定义":"Custom", "强调色":"Accent color", "页面背景":"Page background",
    "面板底色":"Panel surface", "文字颜色":"Text color", "选择界面颜色":"Choose interface color",
    "选择整套界面配色，或单独调整强调色、页面背景、面板底色和文字颜色；修改立即生效并保存在本机。":"Pick a complete interface palette or fine-tune accent, page background, panel surface and text colors independently. Changes apply immediately and are saved locally.",
    "主色":"Primary", "辅色":"Secondary", "图标色":"Icon color", "自定义主色…":"Custom primary…", "自定义图标文字":"Custom icon text",
    "1–4 个字符；选择「译」字图标时显示":"1–4 characters, shown when the Word icon is selected",
    "薄荷":"Mint", "海蓝":"Ocean blue", "日落":"Sunset", "玫瑰":"Rose", "午夜":"Midnight", "石墨":"Graphite",
    "矢量悬浮球":"Vector ball", "PNG 序列帧桌宠":"PNG sprite pet", "模式":"Mode", "序列帧文件夹":"Frame folder",
    "赞赏支持":"Support LingPick", "感谢你支持圈译":"Thank you for supporting LingPick", "关闭":"Close",
    "使用微信扫一扫识别赞赏码。赞赏完全自愿，不影响任何功能。":"Scan with WeChat to open the appreciation code. Tips are entirely voluntary and do not affect any features.",
    "使用微信扫一扫识别赞赏码。\n赞赏完全自愿，不影响任何功能。":"Scan with WeChat to open the appreciation code.\nTips are entirely voluntary and do not affect any features.",
    "如果圈译对你的工作或学习有帮助，欢迎请作者喝杯咖啡。赞赏完全自愿，不影响任何功能，也不解锁额外功能。":"If LingPick helps your work or study, you are welcome to buy the author a coffee. Appreciation is entirely voluntary and unlocks no extra features.",
    "赞赏码":"Appreciation code", "使用微信扫一扫识别赞赏码":"Scan the appreciation code with WeChat", "放大赞赏码":"Enlarge code",
    "打开赞赏码":"Open appreciation code",
    "赞赏码仅在点击后于弹窗中显示，不会直接展示在本页。查看功能不联网，也不会读取或保存你的支付信息。":"The appreciation code appears in a dialog only after you click the button; it is not displayed on this page. Viewing it uses no network and never reads or stores your payment information.",
    "赞赏码暂不可用":"Appreciation code unavailable",
    "赞赏码是随程序打包的静态图片。本页不会联网，也不会读取或保存你的支付信息。":"The appreciation code is a static image bundled with the app. This page makes no network requests and never reads or stores your payment information.",
    "选择包含 PNG 序列帧的文件夹":"Choose a folder containing PNG frames", "选择文件夹…":"Choose folder…", "清除":"Clear",
    "帧率":"Frame rate", "选择包含按顺序编号的透明 PNG 帧的文件夹":"Choose a folder of transparent PNG frames ordered by filename",
    "正在播放动画":"playing animation", "切换到 PNG 序列帧桌宠模式后播放":"played after switching to PNG sprite pet mode",
    "该文件夹没有可用的 PNG 帧":"No usable PNG frames in this folder",
    "内置 · 已启用":"Built-in · Enabled", "启用":"Enable", "移除":"Remove",
    "尚未添加自定义模型，当前仅使用内置的俄语、英语模型。":"No custom models yet. The built-in Russian and English models are active.",
    "大小":"Size", "不透明度":"Opacity", "样式":"Style", "渐变":"Gradient", "玻璃":"Glass", "霓虹":"Neon", "极简":"Minimal",
    "自定义颜色…":"Custom color…", "界面语言":"Interface language", "重启圈译后生效":"Takes effect after restarting LingPick",
    "悬浮球快捷面板":"Floating-ball quick panel",
    "自定义轻点悬浮球的动作，以及快捷面板里显示的按钮。进行中的悬浮任务仍优先响应恢复或暂停；轻点或右键悬浮球都可打开快捷面板。":"Choose what tapping or right-clicking the floating ball does and which buttons appear in the quick panel. Active hover sessions still prioritize resume or pause.",
    "轻点悬浮球":"Tap floating ball", "打开快捷面板":"Open quick panel", "快捷面板按钮":"Quick panel buttons",
    "重置为全部功能":"Reset to all features", "自定义快捷键":"Custom hotkeys", "恢复默认快捷键":"Restore default hotkeys",
    "框选翻译":"Box translation", "固定区域":"Fixed region", "结束当前任务":"Stop current task", "复制悬停译文":"Copy hover translation",
    "外观与显示":"Appearance & display", "全部功能快捷按钮":"All quick actions", "悬停设置与语种":"Hover settings & languages",
    "隐藏悬浮球":"Hide floating ball", "显示悬浮球":"Show floating ball", "退出圈译":"Exit LingPick", "语言包":"Language packs",
    "离线翻译包":"Offline translation packs",
    "中英双向已内置。下载其他语言会从 Argos 获取该语言与英语的双向模型，非英语之间经英语转译。仅下载时联网。":"Chinese and English are built in. Downloading another language fetches its bilingual Argos models with English, translating through English between non-English languages. Network is used only for downloads.",
    "下载":"Download", "已就绪":"Ready", "OCRL 文字识别模型":"OCR models", "OCR 文字识别模型":"OCR models",
    "添加 OCR 模型…":"Add OCR model…", "移除":"Remove", "启用":"Enable", "打开 Windows 语言设置":"Open Windows language settings",
    "接入 AI 模型辅助翻译":"Connect an AI model for translation",
    "使用兼容 OpenAI Chat Completions 的接口。启用后，文字、屏幕、悬停和音频字幕的翻译改用 AI 模型；关闭后继续使用内置离线模型。":"Use an OpenAI Chat Completions-compatible endpoint. When enabled, text, screen, hover and audio-caption translation use the AI model; when disabled, built-in offline models are used.",
    "  启用 AI 翻译":"  Enable AI translation", "API 地址":"API URL", "API 密钥":"API key", "显示":"Show", "模型名称":"Model name",
    "测试连接":"Test connection", "清空密钥":"Clear key", "当前使用：AI 模型":"Currently using: AI model", "当前使用：内置离线模型":"Currently using: Built-in offline model",
    "快捷面板":"Quick panel", "圈译快捷功能":"LingPick quick actions", "关闭  Esc":"Close  Esc", "自定义快捷按钮":"Customize buttons",
    "右键悬浮球也可打开快捷面板":"Right-click the floating ball to open this panel", "选择要使用的功能：":"Choose a feature:",
    "点击打开快捷功能":"Click to open quick actions", "拖动移动悬浮球":"Drag to move the floating ball", "点击恢复窗口":"Click to restore window",
    "点击展开工具栏":"Click to expand controls", "点击最小化到悬浮球":"Click to minimize to the floating ball", "点击暂停悬停翻译":"Click to pause hover translation",
    "点击继续悬停翻译":"Click to resume hover translation", "悬停翻译中":"Hover translation active", "已暂停":"Paused",
    "正在翻译…":"Translating…", "复制":"Copy", "暂停":"Pause", "继续":"Resume", "翻译":"Translate", "取消":"Cancel",
    "取消  Esc":"Cancel  Esc", "调整选区":"Adjust area", "重试或刷新":"Retry or refresh", "原文":"Source", "比较原文":"Compare source",
    "按住这里拖动窗口":"Drag here to move the window", "更多设置和语言包":"More settings and language packs", "最小化到悬浮球":"Minimize to floating ball",
    "请按下新快捷键…":"Press new shortcut…", "不支持该按键，请换一个":"Unsupported key, try another",
    "支持的语言":"Supported languages", "当前使用：":"Currently using: ", "本地接口可留空":"Optional for local endpoints",
    "暂停悬停翻译":"Pause hover translation", "继续悬停翻译":"Resume hover translation", "结束悬停翻译":"End hover translation",
    "恢复翻译":"Resume translation", "最小化到球":"Minimize to ball", "结束当前任务":"Stop current task",
    "暂停":"Pause", "继续":"Resume", "未选择快捷按钮，可在「自定义快捷按钮」中开启。":"No quick buttons selected. Enable some in Customize buttons.",
    "音频字幕":"Audio captions", "框选翻译":"Box translation", "固定区域连续翻译":"Fixed-region translation",
    "文字翻译":"Text translation", "外观设置":"Appearance", "语言包":"Language packs", "使用与隐私":"Usage and privacy",
    "隐藏悬浮球":"Hide floating ball", "显示悬浮球":"Show floating ball", "退出圈译":"Exit LingPick",
    "当前有正在进行的翻译任务。":"A translation task is currently active.", "选择要使用的功能：":"Choose a feature:",
}

def language_for_windows_id(lang_id):
    """Map a Windows LANGID to a bundled interface language; unsupported languages use English."""
    return "zh" if int(lang_id) & 0x3FF == 0x04 else "en"


def system_language():
    try:
        return language_for_windows_id(ctypes.windll.kernel32.GetUserDefaultUILanguage())
    except (AttributeError, OSError):
        return "en"


def resolve_language(code):
    if code == "system":
        return system_language()
    return code if code in ("zh","en") else system_language()


def set_language(code):
    global _language, _preference
    _preference = code if code in LANGUAGES else "system"
    _language = resolve_language(_preference)


def language():
    return _language


def preference():
    return _preference

def tr(text):
    if _language != "en" or not isinstance(text, str) or not text:
        return text
    if text in EN:
        return EN[text]
    core = text.strip()
    if core in EN:
        lead = text[:len(text)-len(text.lstrip())]
        tail = text[len(text.rstrip()):]
        return lead + EN[core] + tail
    return text
