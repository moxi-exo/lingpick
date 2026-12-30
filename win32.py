import ctypes
from ctypes import wintypes as wt
from PySide6.QtCore import QAbstractNativeEventFilter, QTimer

user=ctypes.windll.user32


class LastInput(ctypes.Structure):
    _fields_=[("cbSize",wt.UINT),("dwTime",wt.DWORD)]


def latest_input():
    info=LastInput()
    info.cbSize=ctypes.sizeof(info)
    return info.dwTime if user.GetLastInputInfo(ctypes.byref(info)) else None


def copy_modifiers():
    # Holding Alt or Shift must not dismiss the tip midway through the copy shortcut.
    return any(user.GetAsyncKeyState(vk) & 0x8000 for vk in (0x10,0x12))


def held():
    # Only the pressed state of the two mouse buttons is used, never the typed keys.
    return any(user.GetAsyncKeyState(i) & 0x8000 for i in (1,2))


from hotkeys import GLOBAL_ACTIONS, LABELS, DEFAULTS, normalize_hotkeys, parse, display


class Native(QAbstractNativeEventFilter):
    ids={"box":700,"hover":701,"stop":702,"hover_copy":710}
    def __init__(self,c):
        super().__init__()
        self.c=c
        self.registered={}
        self.hotkeys=normalize_hotkeys(c.cfg.get("hotkeys"))
        c.cfg["hotkeys"]=self.hotkeys.copy()
        self.hwnd=ctypes.c_void_p(int(c.desk.winId()))
        self.lock=ctypes.windll.wtsapi32.WTSRegisterSessionNotification(self.hwnd,0)
        for action in GLOBAL_ACTIONS:
            self.register(action)
        self.update_status()

    def register(self,action):
        ident=self.ids[action]
        try:
            mods,vk,_=parse(self.hotkeys[action])
        except ValueError:
            return False
        if user.RegisterHotKey(None,ident,mods|0x4000,vk):
            self.registered[ident]=action
            return True
        return False

    def unregister(self,action):
        ident=self.ids[action]
        if ident in self.registered:
            user.UnregisterHotKey(None,ident)
            del self.registered[ident]

    def update_status(self,message=None):
        if message is not None:
            self.c.desk.hotkey_state.setText(message)
            return
        failed=[action for action in GLOBAL_ACTIONS if self.ids[action] not in self.registered]
        if failed:
            detail="、".join(f"{LABELS[action]}（{display(self.hotkeys[action])}）" for action in failed)
            self.c.desk.hotkey_state.setText("以下快捷键被占用："+detail+"。可在「外观设置 → 自定义快捷键」重新录入，或从悬浮球启动。")
        else:
            self.c.desk.hotkey_state.setText("快捷键已启用，可在「外观设置 → 自定义快捷键」中修改。")

    def suspend(self):
        for action in GLOBAL_ACTIONS:
            self.unregister(action)
        self.unregister("hover_copy")

    def resume(self):
        for action in GLOBAL_ACTIONS:
            self.register(action)
        if getattr(self.c.hover,"hotkey",False):
            self.c.hover.hotkey=self.enable_copy(True)
        self.update_status()

    def apply_hotkeys(self,proposed):
        old=self.hotkeys.copy()
        wanted=normalize_hotkeys(proposed)
        copy_active=self.ids["hover_copy"] in self.registered or getattr(self.c.hover,"hotkey",False)
        for ident in list(self.registered):
            user.UnregisterHotKey(None,ident)
        self.registered.clear()
        self.hotkeys=wanted.copy()
        failures=[]
        for action in GLOBAL_ACTIONS:
            if not self.register(action):
                rejected=wanted[action]
                self.hotkeys[action]=old[action]
                self.register(action)
                failures.append((action,rejected))
        if copy_active:
            if not self.register("hover_copy"):
                rejected=wanted["hover_copy"]
                self.hotkeys["hover_copy"]=old["hover_copy"]
                if not self.register("hover_copy"):
                    self.c.hover.hotkey=False
                failures.append(("hover_copy",rejected))
        self.update_status()
        return self.hotkeys.copy(),failures,old

    def enable_copy(self,enabled):
        # Reserve this combination only while a hover translation is visible.
        ident=self.ids["hover_copy"]
        if not enabled:
            self.unregister("hover_copy")
        elif ident not in self.registered:
            self.register("hover_copy")
        return ident in self.registered

    def nativeEventFilter(self,eventType,message):
        msg=wt.MSG.from_address(int(message))
        if msg.message==0x0312 and msg.wParam in self.registered:
            action=self.registered[msg.wParam]
            if action=="hover_copy":
                QTimer.singleShot(0,self.c.hover.copy)
            else:
                QTimer.singleShot(0,self.c.stop if action=="stop" else lambda:self.c.start(action))
            return True,0
        if msg.message==0x02B1 and msg.wParam in (0x7,0x2,0x4):
            self.c.stop()
        return False,0

    def close(self):
        for n in self.registered:
            user.UnregisterHotKey(None,n)
        if self.lock:
            ctypes.windll.wtsapi32.WTSUnRegisterSessionNotification(self.hwnd)
