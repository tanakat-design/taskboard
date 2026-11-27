# -*- coding: utf-8 -*-
"""タスクボード セットアップ
   ・デスクトップのショートカット作成／削除
   ・Windows 起動時の自動起動の ON / OFF
   Install.vbs から呼ばれる（.vbs は日本語を扱えないので、UI はこちら側に置く）
"""
import os, subprocess, sys
import tkinter as tk

BASE = os.path.dirname(os.path.abspath(__file__))
VBS = os.path.join(BASE, "TaskBoard.vbs")
ICO = os.path.join(BASE, "TaskBoard.ico")
IS_WIN = (os.name == "nt")

if IS_WIN:
    import ctypes
    from ctypes import wintypes
    try:    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try: ctypes.windll.user32.SetProcessDPIAware()
        except Exception: pass


def known_folder(guid):
    """SHGetKnownFolderPath でデスクトップ等の実際の場所を取得（OneDrive 移動後も正しい）"""
    class GUID(ctypes.Structure):
        _fields_ = [("a", ctypes.c_ulong), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort),
                    ("d", ctypes.c_byte * 8)]
    import uuid
    u = uuid.UUID(guid)
    g = GUID(u.time_low, u.time_mid, u.time_hi_version,
             (ctypes.c_byte * 8)(*[b if b < 128 else b - 256 for b in u.bytes[8:]]))
    p = ctypes.c_wchar_p()
    if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) != 0:
        return ""
    out = p.value
    ctypes.windll.ole32.CoTaskMemFree(p)
    return out


DESKTOP = known_folder("B4BFCC3A-DB2C-424C-B029-7FE99A87C641") if IS_WIN else ""
STARTUP = known_folder("B97D20BB-F46A-4C97-BA10-5E3608430854") if IS_WIN else ""
DESK_LNK = os.path.join(DESKTOP, "タスクボード.lnk") if DESKTOP else ""
AUTO_LNK = os.path.join(STARTUP, "TaskBoard.lnk") if STARTUP else ""


def ps(script):
    try:
        subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                       capture_output=True, timeout=30,
                       creationflags=0x08000000 if IS_WIN else 0)   # CREATE_NO_WINDOW
        return True
    except Exception:
        return False


def q(s):
    return "'" + str(s).replace("'", "''") + "'"


def make_shortcut(path):
    ps("$s = New-Object -ComObject WScript.Shell; "
       "$l = $s.CreateShortcut(%s); "
       "$l.TargetPath = 'wscript.exe'; "
       "$l.Arguments = %s; "
       "$l.WorkingDirectory = %s; "
       "$l.IconLocation = %s; "
       "$l.Description = 'TaskBoard'; "
       "$l.Save()" % (q(path), q('"%s"' % VBS), q(BASE), q(ICO + ",0")))
    return os.path.exists(path)


def launch():
    subprocess.Popen(["wscript.exe", VBS], cwd=BASE,
                     creationflags=0x00000008 if IS_WIN else 0)


# ----------------------------------------------------------------- GUI
BG, PANEL, LINE, TX, TX2 = "#14161a", "#1c1f26", "#2e3340", "#e7eaf0", "#98a0b0"
ACCENT, DONE = "#4da3ff", "#3ddc84"


class App:
    def __init__(self, root):
        self.root = root
        k = 1.0
        if IS_WIN:
            try: k = max(1.0, ctypes.windll.user32.GetDpiForSystem() / 96.0)
            except Exception: pass
        self.k = k
        root.title("タスクボード セットアップ")
        root.configure(bg=BG)
        root.resizable(False, False)
        try: root.iconbitmap(ICO)
        except Exception: pass

        f = ("Yu Gothic UI", -int(13 * k))
        fb = ("Yu Gothic UI", -int(13 * k), "bold")
        fs = ("Yu Gothic UI", -int(11 * k))

        tk.Label(root, text="タスクボード", bg=BG, fg=TX,
                 font=("Yu Gothic UI", -int(19 * k), "bold")).pack(anchor="w", padx=int(18 * k), pady=(int(16 * k), 0))
        tk.Label(root, text=BASE, bg=BG, fg=TX2, font=fs).pack(anchor="w", padx=int(18 * k))

        box = tk.Frame(root, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        box.pack(fill="x", padx=int(18 * k), pady=int(14 * k))

        self.l_desk = tk.Label(box, bg=PANEL, fg=TX, font=f, anchor="w")
        self.l_desk.pack(fill="x", padx=int(12 * k), pady=(int(10 * k), 2))
        self.l_auto = tk.Label(box, bg=PANEL, fg=TX, font=f, anchor="w")
        self.l_auto.pack(fill="x", padx=int(12 * k), pady=(2, int(10 * k)))

        br = tk.Frame(root, bg=BG)
        br.pack(fill="x", padx=int(18 * k), pady=(0, int(8 * k)))
        self.b_desk = self.button(br, "デスクトップにショートカットを作成", self.on_desk, True)
        self.b_auto = self.button(br, "", self.on_auto, False)

        br2 = tk.Frame(root, bg=BG)
        br2.pack(fill="x", padx=int(18 * k), pady=(0, int(16 * k)))
        self.button(br2, "タスクボードを起動して閉じる", self.on_run, True)
        self.button(br2, "閉じる", lambda: root.destroy(), False)

        self.msg = tk.Label(root, text="", bg=BG, fg=DONE, font=fs)
        self.msg.pack(anchor="w", padx=int(18 * k), pady=(0, int(12 * k)))
        self.refresh()

    def button(self, parent, text, cmd, primary):
        k = self.k
        b = tk.Label(parent, text=text, bg=ACCENT if primary else "#232733",
                     fg="#06121f" if primary else TX2,
                     font=("Yu Gothic UI", -int(12 * k), "bold" if primary else "normal"),
                     padx=int(12 * k), pady=int(7 * k), cursor="hand2")
        b.pack(side="left", padx=(0, int(8 * k)))
        b.bind("<Button-1>", lambda e: cmd())
        b.bind("<Enter>", lambda e: b.configure(bg="#6cb4ff" if primary else "#2c3140"))
        b.bind("<Leave>", lambda e: b.configure(bg=ACCENT if primary else "#232733"))
        return b

    def refresh(self):
        d = bool(DESK_LNK and os.path.exists(DESK_LNK))
        a = bool(AUTO_LNK and os.path.exists(AUTO_LNK))
        self.l_desk.configure(text=("✓  デスクトップにショートカットがあります" if d
                                    else "・  デスクトップのショートカット：未作成"),
                              fg=DONE if d else TX2)
        self.l_auto.configure(text=("✓  Windows 起動時に自動で立ち上がります" if a
                                    else "・  自動起動：オフ"), fg=DONE if a else TX2)
        self.b_desk.configure(text="ショートカットを作り直す" if d else "デスクトップにショートカットを作成")
        self.b_auto.configure(text="自動起動をオフにする" if a else "Windows 起動時に自動起動する")

    def say(self, t):
        self.msg.configure(text=t)

    def on_desk(self):
        if not DESK_LNK:
            return self.say("デスクトップの場所が取得できませんでした")
        self.say("作成しました" if make_shortcut(DESK_LNK) else "作成に失敗しました")
        self.refresh()

    def on_auto(self):
        if not AUTO_LNK:
            return self.say("スタートアップの場所が取得できませんでした")
        if os.path.exists(AUTO_LNK):
            try:
                os.remove(AUTO_LNK)
                self.say("自動起動を解除しました")
            except OSError:
                self.say("解除に失敗しました")
        else:
            self.say("自動起動を設定しました" if make_shortcut(AUTO_LNK) else "設定に失敗しました")
        self.refresh()

    def on_run(self):
        launch()
        self.root.after(400, self.root.destroy)


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.update_idletasks()
    w, h = root.winfo_width(), root.winfo_height()
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry("+%d+%d" % ((sw - w) // 2, (sh - h) // 3))
    root.mainloop()
