"""Portable representations of the four global hotkeys and their Windows key codes."""
import re
from collections import Counter

from PySide6.QtCore import Qt

ACTIONS = ("box", "hover", "stop", "hover_copy")
GLOBAL_ACTIONS = ("box", "hover", "stop")
LABELS = {"box":"框选翻译", "hover":"悬停翻译", "stop":"结束当前任务", "hover_copy":"复制悬停译文"}
DEFAULTS = {"box":"Alt+Shift+A", "hover":"Alt+Shift+H", "stop":"Alt+Shift+X", "hover_copy":"Alt+Shift+C"}

MOD_CONTROL, MOD_ALT, MOD_SHIFT, MOD_WIN = 0x0002, 0x0001, 0x0004, 0x0008
MOD_ORDER = (("win",MOD_WIN,"Win"), ("ctrl",MOD_CONTROL,"Ctrl"), ("alt",MOD_ALT,"Alt"), ("shift",MOD_SHIFT,"Shift"))
_MOD_ALIASES = {"win":"win", "windows":"win", "meta":"win", "cmd":"win", "super":"win",
                "ctrl":"ctrl", "control":"ctrl", "alt":"alt", "shift":"shift"}
_RESERVED = {"Alt+F4", "Alt+Tab", "Ctrl+Alt+Tab", "Ctrl+Shift+Esc", "Win+L", "Win+D", "Win+Tab",
             "Ctrl+Alt+Delete", "Ctrl+Shift+Delete"}

QT_NAMES = (
    [*(chr(i) for i in range(65, 91)), *"0123456789", *(f"F{i}" for i in range(1, 25)),
     "Space", "Tab", "Enter", "Esc", "Backspace", "Delete", "Insert", "Home", "End", "PageUp", "PageDown",
     "Up", "Down", "Left", "Right", ";", "=", ",", "-", ".", "/", "`", "[", "\\", "]", "'"]
)
VK = {name:ord(name) for name in [*(chr(i) for i in range(65, 91)), *"0123456789"]}
VK.update({f"F{i}":0x70+i-1 for i in range(1,25)})
VK.update({"Space":0x20,"Tab":0x09,"Enter":0x0D,"Esc":0x1B,"Backspace":0x08,"Delete":0x2E,"Insert":0x2D,
           "Home":0x24,"End":0x23,"PageUp":0x21,"PageDown":0x22,"Up":0x26,"Down":0x28,"Left":0x25,"Right":0x27,
           ";":0xBA,"=":0xBB,",":0xBC,"-":0xBD,".":0xBE,"/":0xBF,"`":0xC0,"[":0xDB,"\\":0xDC,"]":0xDD,"'":0xDE})
_ALIASES = {name.upper():name for name in VK}
_QT_NAMES = {name:name for name in ["Space","Tab","Esc","Backspace","Delete","Insert","Home","End","PageUp","PageDown",
                                    "Up","Down","Left","Right",";","=",",","-",".","/","`","[","\\","]","'"]}
_QT_NAMES.update({"Return":"Enter","Enter":"Enter"})
QT_TO_NAME = {}
for _name in [*(chr(i) for i in range(65, 91)), *"0123456789", *(f"F{i}" for i in range(1, 25))]:
    _code = getattr(Qt, "Key_" + ({"Enter":"Return","Esc":"Escape","Backspace":"Backspace","PageUp":"PageUp","PageDown":"PageDown"}.get(_name, _name)), None)
    if _code is not None:
        QT_TO_NAME[_code] = _name
for _qt_name, _name in _QT_NAMES.items():
    _code = getattr(Qt, "Key_" + {"Return":"Return","Enter":"Enter","Esc":"Escape","Up":"Up","Down":"Down","Left":"Left","Right":"Right","Backspace":"Backspace","Delete":"Delete","Insert":"Insert","Home":"Home","End":"End","PageUp":"PageUp","PageDown":"PageDown","Space":"Space","Tab":"Tab",";":"Semicolon","=":"Equal",",":"Comma","-":"Minus",".":"Period","/":"Slash","`":"QuoteLeft","[":"BracketLeft","\\":"Backslash","]":"BracketRight","'":"Apostrophe"}[_qt_name], None)
    if _code is not None:
        QT_TO_NAME[_code] = _name


def _compose(mods, key):
    names = [label for name,bit,label in MOD_ORDER if mods & bit]
    return "+".join([*names, key])


def parse(combo):
    """Return (Windows modifier mask, virtual-key code, canonical text)."""
    if not isinstance(combo, str) or not combo.strip():
        raise ValueError("快捷键不能为空")
    parts = [part.strip() for part in combo.split("+")]
    if any(not part for part in parts):
        raise ValueError("快捷键格式不正确")
    key = _ALIASES.get(parts[-1].upper())
    if key is None:
        raise ValueError("不支持该按键，请换一个")
    mods = 0
    for part in parts[:-1]:
        name = _MOD_ALIASES.get(part.lower())
        if name is None:
            raise ValueError("只支持 Ctrl、Alt、Shift、Win 组合")
        mods |= dict((name, bit) for name, bit, _ in MOD_ORDER)[name]
    function_key = bool(re.fullmatch(r"F([1-9]|1[0-9]|2[0-4])", key))
    if not mods and not function_key:
        raise ValueError("请至少加入 Ctrl、Alt、Shift 或 Win")
    canonical = _compose(mods, key)
    if canonical in _RESERVED:
        raise ValueError("该组合由 Windows 保留，请换一个")
    return mods, VK[key], canonical


def normalize(combo):
    return parse(combo)[2]


def hotkey_from_event(modifiers, key):
    name = QT_TO_NAME.get(key)
    if name is None:
        raise ValueError("不支持该按键，请换一个")
    mods = 0
    if modifiers & Qt.MetaModifier:
        mods |= MOD_WIN
    if modifiers & Qt.ControlModifier:
        mods |= MOD_CONTROL
    if modifiers & Qt.AltModifier:
        mods |= MOD_ALT
    if modifiers & Qt.ShiftModifier:
        mods |= MOD_SHIFT
    canonical = _compose(mods, name)
    return parse(canonical)[2]


def display(combo):
    try:
        return normalize(combo).replace("+", " + ")
    except ValueError:
        return "未设置"


def normalize_hotkeys(saved):
    """Sanitize persisted shortcuts and resolve collisions by restoring defaults."""
    result = dict(DEFAULTS)
    if not isinstance(saved, dict):
        return result
    desired = {}
    for action in ACTIONS:
        try:
            desired[action] = normalize(saved.get(action, DEFAULTS[action]))
        except ValueError:
            desired[action] = DEFAULTS[action]
    while len(set(desired.values())) < len(desired):
        counts = Counter(desired.values())
        changed = False
        for action in ACTIONS:
            if counts[desired[action]] <= 1:
                continue
            if desired[action] != DEFAULTS[action]:
                desired[action] = DEFAULTS[action]
                changed = True
                break
            for other in ACTIONS:
                if other != action and desired[other] == desired[action]:
                    desired[other] = DEFAULTS[other]
                    changed = True
            if changed:
                break
        if not changed:
            return result
    return desired
