# -*- coding: utf-8 -*-
"""TaskBoard
  - ミニバー : tkinter のネイティブ・ウィンドウ（枠なし／常に最前面／タスクを1件ずつ表示）
  - 本体     : Edge を --app で開く 1/8 サイズのウィンドウ（index.html）
  - サーバ   : 127.0.0.1 の専用ポート(51793〜)で本体と通信し、data.json に保存
"""
import json, os, sys, threading, time, subprocess, queue, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data.json")
PROFILE = os.path.join(BASE, ".browser")
PORT = 51793                      # 実際に使うポート（起動時に空きへ切替）
PORT_CANDIDATES = [51793, 51794, 51795, 51796]
MARK = "taskboard-v1"             # 自分のサーバかどうかの判定印
IDLE_LIMIT = 180          # ミニバーが隠れていて、かつ無通信ならこの秒数で自動終了

_last_seen = time.time()
_lock = threading.Lock()
CMDQ = queue.Queue()      # HTTPスレッド → Tk メインスレッドへの指示
MINI_VISIBLE = [True]

DEFAULT = {"tasks": [], "history": [], "archive": [],
           "settings": {"onlyDone": False, "autoDone": True, "miniPos": None,
                        "mainLaunched": False, "miniAuto": False, "lastRoll": None, "uiV2": False,
                        "nextDay": True}}

# ------------------------------------------------------------------ Win32
IS_WIN = (os.name == "nt")
if IS_WIN:
    import ctypes
    from ctypes import wintypes
    try:    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_V2
    except Exception:
        try:    ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try: ctypes.windll.user32.SetProcessDPIAware()
            except Exception: pass
    u32 = ctypes.windll.user32
    SPI_GETWORKAREA, SW_RESTORE, WM_CLOSE = 0x0030, 9, 0x0010
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def find_hwnd(title):
        out = []
        def cb(h, l):
            if u32.IsWindowVisible(h):
                n = u32.GetWindowTextLengthW(h)
                if n:
                    b = ctypes.create_unicode_buffer(n + 1)
                    u32.GetWindowTextW(h, b, n + 1)
                    if b.value == title:
                        out.append(h)
            return True
        u32.EnumWindows(WNDENUMPROC(cb), 0)
        return out[0] if out else 0

    def work_area():
        r = wintypes.RECT()
        u32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(r), 0)
        return r.left, r.top, r.right, r.bottom

    def focus(h):
        u32.ShowWindow(wintypes.HWND(h), SW_RESTORE); u32.SetForegroundWindow(wintypes.HWND(h))

    def place_window(h, x, y, w, hh):
        SWP_NOZORDER, SWP_NOACTIVATE = 0x0004, 0x0010
        u32.SetWindowPos(wintypes.HWND(h), None, int(x), int(y), int(w), int(hh),
                         SWP_NOZORDER | SWP_NOACTIVATE)

    def close_win(h):
        u32.PostMessageW(wintypes.HWND(h), WM_CLOSE, 0, 0)

    def alive(h):
        return bool(h) and bool(u32.IsWindow(wintypes.HWND(h)))

    def sys_dpi():
        try:    return u32.GetDpiForSystem()
        except Exception: return 96
else:
    def find_hwnd(t): return 0
    def work_area(): return (0, 0, 1280, 800)
    def focus(h): pass
    def place_window(h, x, y, w, hh): pass
    def close_win(h): pass
    def alive(h): return False
    def sys_dpi(): return 96

HWNDS = {"main": 0}
MAIN_SIZE = (560, 730)      # 本体ウィンドウの既定サイズ（論理px）
PENDING_SIZE = [None]       # 次に開いたときに適用するサイズ


def find_browser():
    for p in (os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
              os.path.join(os.environ.get("ProgramFiles", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
              os.path.join(os.environ.get("ProgramFiles", ""), "Google", "Chrome", "Application", "chrome.exe"),
              os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "Application", "chrome.exe")):
        if p and os.path.isfile(p):
            return p
    return None


def open_main():
    """本体ウィンドウを前面に。無ければ起動する。"""
    h = HWNDS.get("main", 0)
    if alive(h):
        focus(h)
        return True
    br = find_browser()
    if not br:
        return False
    with _lock:
        d = load()
        # 初回、または UI を作り直したとき（カレンダー対応版）は既定サイズで開き直す
        first = not d["settings"].get("mainLaunched") or not d["settings"].get("uiV2")
        d["settings"]["mainLaunched"] = True
        d["settings"]["uiV2"] = True
        save(d)
    args = [br, "--app=http://127.0.0.1:%d/index.html" % PORT, "--user-data-dir=" + PROFILE,
            "--no-first-run", "--no-default-browser-check", "--disable-sync",
            "--no-service-autorun", "--disable-background-networking",
            "--disable-features=Translate,msEdgeSidebar,msImplicitSignin"]
    if first:
        # Edge が既に起動中だと --window-size は無視されるので、
        # ウィンドウが現れた時点で自分でサイズを合わせる（/api/win/setup）
        PENDING_SIZE[0] = MAIN_SIZE
        args += ["--window-size=%d,%d" % MAIN_SIZE, "--window-position=350,10"]
    subprocess.Popen(args, creationflags=(0x00000008 | 0x08000000) if IS_WIN else 0, close_fds=True)
    return True


# ------------------------------------------------------------------ data
def load():
    try:
        with open(DATA, "r", encoding="utf-8") as f:
            d = json.load(f)
        for k, v in DEFAULT.items():
            d.setdefault(k, v)
        for k, v in DEFAULT["settings"].items():
            d["settings"].setdefault(k, v)
        return d
    except Exception:
        return json.loads(json.dumps(DEFAULT))


def save(d):
    tmp = DATA + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, DATA)
    try:
        with open(os.path.join(BASE, "data.backup.json"), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def _label(day):
    y, m, dd = day.split("-")
    return "<%d/%d>" % (int(m), int(dd))


def build_report(d, day):
    """index.html と同じルールで、その日の日報テキストを作る"""
    auto = d["settings"].get("autoDone", True)
    only = d["settings"].get("onlyDone", False)
    lines = []
    for t in d.get("tasks", []):
        if t.get("date") and t["date"] > day:
            continue
        name = (t.get("name") or "").strip()
        if not name:
            continue
        if only and not t.get("done"):
            continue
        note = (t.get("note") or "").strip()
        s = "・" + name
        if note:
            s += "→" + note
        elif t.get("done") and auto:
            s += "→完了"
        lines.append(s)
    out = _label(day) + chr(10) + chr(10).join(lines)

    if d["settings"].get("nextDay", True):          # 翌日ブロック（完了ぶんは載せない）
        y, mo, dd = [int(v) for v in day.split("-")]
        nx = (datetime.date(y, mo, dd) + datetime.timedelta(days=1)).isoformat()
        nl = []
        for t in d.get("tasks", []):
            name = (t.get("name") or "").strip()
            if not name or t.get("done"):
                continue
            if t.get("date") and t["date"] > nx:
                continue
            nl.append("・" + name)
        out += chr(10) + chr(10) + _label(nx) + chr(10) + chr(10).join(nl)
    return out, len(lines)


def roll_day():
    """日付が変わったら: 前日の日報を履歴へ自動保存 → 完了タスクを削除。
       未完了タスクはそのまま残るので自動的に当日へ繰り越される。"""
    today = time.strftime("%Y-%m-%d")
    with _lock:
        d = load()
        last = d["settings"].get("lastRoll")
        if last == today:
            return 0
        removed = 0
        if last:                                   # 初回起動時は掃除しない
            prev = last if last < today else today
            txt, n = build_report(d, prev)
            if n and not any(h.get("date") == prev for h in d.get("history", [])):
                d.setdefault("history", []).insert(0, {"date": prev, "label": _label(prev), "text": txt})
                d["history"] = sorted(d["history"], key=lambda h: h.get("date", ""), reverse=True)[:120]
            keep, gone = [], []
            for t in d.get("tasks", []):
                if t.get("done") and not (t.get("date") and t["date"] > today):
                    gone.append(dict(t, archivedOn=today))
                else:
                    keep.append(t)
            if gone:
                d["tasks"] = keep
                d["archive"] = (gone + d.get("archive", []))[:300]
                removed = len(gone)
        d["settings"]["lastRoll"] = today
        save(d)
    return removed


MIME = {".html": "text/html; charset=utf-8", ".ico": "image/x-icon"}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def _touch(self):
        global _last_seen
        _last_seen = time.time()

    def _send(self, code, body=b"", ctype="application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _json(self, o):
        self._send(200, json.dumps(o, ensure_ascii=False).encode("utf-8"))

    def do_GET(self):
        self._touch()
        p = self.path.split("?")[0]
        if p == "/api/data":
            with _lock:
                return self._json(load())
        if p == "/api/ping":
            return self._json({"ok": True, "app": MARK, "mini": MINI_VISIBLE[0]})
        if p in ("/", "/index.html"):
            p = "/index.html"
        if p in ("/index.html", "/TaskBoard.ico"):
            try:
                with open(os.path.join(BASE, p.lstrip("/")), "rb") as f:
                    return self._send(200, f.read(), MIME.get(os.path.splitext(p)[1], "text/plain"))
            except Exception:
                return self._send(404, b"not found", "text/plain")
        return self._send(404, b'{"error":"not found"}')

    def do_POST(self):
        self._touch()
        p = self.path.split("?")[0]
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
        except Exception:
            return self._send(400, b'{"error":"bad json"}')

        if p == "/api/data":
            if not isinstance(body, dict):
                return self._send(400, b'{"error":"bad json"}')
            with _lock:
                cur = load()                       # サーバ側が持つ項目は画面の保存で消さない
                body.setdefault("settings", {})
                body["archive"] = cur.get("archive", [])
                body["settings"]["lastRoll"] = cur["settings"].get("lastRoll")
                save(body)
            CMDQ.put(("reload", None))
            return self._json({"ok": True})

        if p == "/api/patch":
            with _lock:
                d = load()
                op = body.get("op")
                if op == "settings":
                    d["settings"].update(body.get("settings") or {})
                elif op == "toggle":
                    for t in d["tasks"]:
                        if t.get("id") == body.get("id"):
                            t["done"] = not t.get("done")
                elif op == "restore":          # アーカイブ済みタスクを未完了に戻す
                    keep = []
                    for a in d.get("archive", []):
                        if a.get("id") == body.get("id"):
                            a.pop("archivedOn", None)
                            a["done"] = False
                            a["open"] = False
                            d["tasks"].append(a)
                        else:
                            keep.append(a)
                    d["archive"] = keep
                save(d)
            CMDQ.put(("reload", None))
            return self._json({"ok": True})

        if p == "/api/win/setup":                 # 本体ウィンドウの登録
            title = body.get("title", "")
            h = 0
            for _ in range(25):
                h = find_hwnd(title)
                if h:
                    break
                time.sleep(0.08)
            HWNDS["main"] = h
            if h and PENDING_SIZE[0]:
                dpr = float(body.get("dpr") or 1)
                w = int(PENDING_SIZE[0][0] * dpr)
                hh = int(PENDING_SIZE[0][1] * dpr)
                wl, wt, wr, wb = work_area()
                hh = min(hh, wb - wt - int(16 * dpr))
                place_window(h, wl + ((wr - wl) - w) // 2, wt + int(8 * dpr), w, hh)
                PENDING_SIZE[0] = None
            return self._json({"ok": bool(h)})

        if p == "/api/win/main":
            return self._json({"ok": open_main()})

        if p == "/api/win/mini":
            CMDQ.put(("show", None))
            return self._json({"ok": True})

        if p == "/api/quit":
            self._json({"ok": True})
            CMDQ.put(("quit", None))
            return

        return self._send(404, b'{"error":"not found"}')


def watchdog():
    while True:
        time.sleep(15)
        if not MINI_VISIBLE[0] and time.time() - _last_seen > IDLE_LIMIT:
            os._exit(0)


# ------------------------------------------------------------------ ミニバー
import tkinter as tk
from tkinter import font as tkfont

BG, LINE, TX, TX2 = "#1c1f26", "#39415a", "#e7eaf0", "#98a0b0"
ACCENT, DONE, DIM, ICON = "#4da3ff", "#3ddc84", "#6f7a8c", "#7b8598"


class MiniBar:
    """枠なし・常に最前面の細いバー。1枚の Canvas に直接描く（DPI 倍率に強い）"""
    W, HGT = 340, 44                      # 論理サイズ（96dpi 基準）

    def __init__(self, root):
        self.root = root
        self.k = max(1.0, sys_dpi() / 96.0)
        self.d = load()
        self.idx = self._first_undone()
        self.mtime = self._mtime()
        self.auto_t = time.time()
        self.hot = None

        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=LINE)

        fam = "Yu Gothic UI"
        try:
            fams = set(tkfont.families())
            for c in ("Yu Gothic UI", "Meiryo UI", "Meiryo", "MS UI Gothic", "Segoe UI"):
                if c in fams:
                    fam = c
                    break
        except Exception:
            pass
        k = self.k
        self.f_nm = tkfont.Font(family=fam, size=-int(13 * k), weight="bold")   # 負値=ピクセル指定
        self.f_sb = tkfont.Font(family=fam, size=-int(11 * k))
        self.f_nu = tkfont.Font(family=fam, size=-int(10 * k))

        self.cw, self.ch = int(self.W * k), int(self.HGT * k)
        self.cv = tk.Canvas(root, width=self.cw, height=self.ch, bg=BG,
                            highlightthickness=0, bd=0)
        self.cv.pack(fill="both", expand=True)

        self.cv.bind("<Button-1>", self.press)
        self.cv.bind("<B1-Motion>", self.drag)
        self.cv.bind("<ButtonRelease-1>", self.release)
        self.cv.bind("<Double-Button-1>", lambda e: self.dock())
        self.cv.bind("<MouseWheel>", lambda e: self.cycle(1 if e.delta < 0 else -1))
        self.cv.bind("<Button-3>", self.menu)
        self.cv.bind("<Motion>", self.hover)
        self.cv.bind("<Leave>", lambda e: self.set_hot(None))

        self.autoVar = tk.BooleanVar(value=bool(self.d["settings"].get("miniAuto")))
        self.m = tk.Menu(root, tearoff=0, bg="#232733", fg=TX, activebackground=ACCENT,
                         activeforeground="#06121f", bd=0)
        self.m.add_command(label="タスクボードを開く", command=open_main)
        self.m.add_command(label="右下に戻す", command=self.dock)
        self.m.add_separator()
        self.m.add_checkbutton(label="自動送り（8秒ごと）", variable=self.autoVar, command=self.toggle_auto)
        self.m.add_separator()
        self.m.add_command(label="ミニバーを隠す", command=self.hide)
        self.m.add_command(label="終了", command=self.quit_app)

        self.place_initial()
        self.render()
        self.tick()

    # ------------------------------------------------------------ 位置
    def place_initial(self):
        pos = self.d["settings"].get("miniPos")
        wl, wt, wr, wb = work_area()
        if pos and isinstance(pos, dict):
            x, y = int(pos.get("x", 0)), int(pos.get("y", 0))
            x = max(wl - self.cw + int(80 * self.k), min(x, wr - int(80 * self.k)))
            y = max(wt - int(8 * self.k), min(y, wb - int(20 * self.k)))
        else:
            x, y = wr - self.cw - int(10 * self.k), wb - self.ch - int(6 * self.k)
        self.root.geometry("%dx%d+%d+%d" % (self.cw, self.ch, x, y))

    def dock(self):
        wl, wt, wr, wb = work_area()
        x, y = wr - self.cw - int(10 * self.k), wb - self.ch - int(6 * self.k)
        self.root.geometry("%dx%d+%d+%d" % (self.cw, self.ch, x, y))
        self.save_pos(x, y)

    def save_pos(self, x, y):
        with _lock:
            d = load()
            d["settings"]["miniPos"] = {"x": x, "y": y}
            save(d)
        self.d["settings"]["miniPos"] = {"x": x, "y": y}
        self.mtime = self._mtime()

    # ------------------------------------------------------------ 当たり判定
    def zones(self):
        """クリック領域: (name, x0, x1)"""
        k, w = self.k, self.cw
        return [("chk", 0, int(38 * k)),
                ("prev", w - int(80 * k), w - int(62 * k)),
                ("next", w - int(62 * k), w - int(44 * k)),
                ("open", w - int(44 * k), w - int(24 * k)),
                ("close", w - int(24 * k), w)]

    def zone_at(self, x):
        for n, a, b in self.zones():
            if a <= x < b:
                return n
        return None

    def hover(self, e):
        self.set_hot(self.zone_at(e.x))

    def set_hot(self, z):
        if z != self.hot:
            self.hot = z
            self.render()

    # ------------------------------------------------------------ 描画
    def _mtime(self):
        try:    return os.path.getmtime(DATA)
        except OSError: return 0

    def ts(self):
        """今日から有効なタスクだけ（date が未来のものは出さない）"""
        k = time.strftime("%Y-%m-%d")
        return [t for t in self.d.get("tasks", []) if not t.get("date") or t.get("date") <= k]

    def n_future(self):
        k = time.strftime("%Y-%m-%d")
        return sum(1 for t in self.d.get("tasks", []) if t.get("date") and t.get("date") > k)

    def _first_undone(self):
        for i, t in enumerate(self.ts()):
            if not t.get("done"):
                return i
        return 0

    def ellipsize(self, s, fnt, px):
        if fnt.measure(s) <= px:
            return s
        while s and fnt.measure(s + "…") > px:
            s = s[:-1]
        return s + "…"

    def render(self):
        k, w, h = self.k, self.cw, self.ch
        c = self.cv
        c.delete("all")
        ts = self.ts()
        if self.idx >= len(ts):
            self.idx = 0
        t = ts[self.idx] if ts else None
        done = sum(1 for x in ts if x.get("done"))
        allc = len(ts)
        acc = DONE if (allc and done == allc) else ACCENT

        c.create_rectangle(0, 0, int(3 * k), h, fill=acc, outline=acc)          # 左の色帯
        c.create_rectangle(0, 0, w - 1, h - 1, outline=LINE)                    # 外枠

        # 完了トグル（丸）
        cx, cy, r = int(20 * k), h / 2, int(9 * k)
        if self.hot == "chk":
            c.create_oval(cx - r - 4 * k, cy - r - 4 * k, cx + r + 4 * k, cy + r + 4 * k,
                          fill="#242a36", outline="")
        if t and t.get("done"):
            c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=DONE, outline=DONE)
            c.create_line(cx - 4.5 * k, cy, cx - 1 * k, cy + 3.5 * k, cx + 5 * k, cy - 4 * k,
                          fill="#0d1a12", width=max(2, int(2 * k)), capstyle="round", joinstyle="round")
        else:
            c.create_oval(cx - r, cy - r, cx + r, cy + r,
                          outline=DONE if self.hot == "chk" else "#4b5468", width=max(1, int(1.6 * k)))

        # テキスト
        x0 = int(36 * k)
        avail = (w - int(86 * k)) - x0
        if not t:
            nf = self.n_future()
            c.create_text(x0, h * 0.34, anchor="w", text=("全て完了" if allc else "今日のタスクはありません"),
                          fill=TX, font=self.f_nm)
            c.create_text(x0, h * 0.70, anchor="w",
                          text=("予定 %d件（先の日付）" % nf) if nf else "クリックでタスクボードを開く",
                          fill=TX2, font=self.f_sb)
        else:
            nm = (t.get("name") or "(名称未設定)").strip()
            c.create_text(x0, h * 0.34, anchor="w", text=self.ellipsize(nm, self.f_nm, avail),
                          fill=DIM if t.get("done") else TX, font=self.f_nm)
            note = (t.get("note") or "").strip()
            sub = ("→" + note + "　" if note else "") + "%d/%d 完了" % (done, allc)
            c.create_text(x0, h * 0.71, anchor="w", text=self.ellipsize(sub, self.f_sb, avail),
                          fill=DONE if (t.get("done") and not note) else TX2, font=self.f_sb)
            c.create_text(w - int(86 * k), h * 0.34, anchor="e",
                          text="%d/%d" % (self.idx + 1, allc), fill=TX2, font=self.f_nu)

        # 右のボタン（すべて図形で描画）
        for name, a, b in self.zones()[1:]:
            mx, my = (a + b) / 2.0, h / 2
            col = TX if self.hot == name else ICON
            if self.hot == name:
                c.create_rectangle(a, int(6 * k), b, h - int(6 * k), fill="#242a36", outline="")
                col = "#ff6b6b" if name == "close" else TX
            lw = max(1, int(1.6 * k))
            if name == "prev":
                c.create_line(mx + 2.5 * k, my - 5 * k, mx - 2.5 * k, my, mx + 2.5 * k, my + 5 * k,
                              fill=col, width=lw, capstyle="round", joinstyle="round")
            elif name == "next":
                c.create_line(mx - 2.5 * k, my - 5 * k, mx + 2.5 * k, my, mx - 2.5 * k, my + 5 * k,
                              fill=col, width=lw, capstyle="round", joinstyle="round")
            elif name == "open":
                c.create_rectangle(mx - 5 * k, my - 5 * k, mx + 5 * k, my + 5 * k, outline=col, width=lw)
                c.create_line(mx - 5 * k, my - 2 * k, mx + 5 * k, my - 2 * k, fill=col, width=lw)
            else:
                c.create_line(mx - 4 * k, my - 4 * k, mx + 4 * k, my + 4 * k, fill=col, width=lw, capstyle="round")
                c.create_line(mx + 4 * k, my - 4 * k, mx - 4 * k, my + 4 * k, fill=col, width=lw, capstyle="round")

        # 下端の進捗ドット
        if allc and allc <= 24:
            gw = (w - int(8 * k)) / float(allc)
            for i, x in enumerate(ts):
                col = DONE if x.get("done") else ("#4a5570" if i == self.idx else "#333a4a")
                c.create_rectangle(int(4 * k) + gw * i + 1, h - int(3 * k),
                                   int(4 * k) + gw * (i + 1) - 1, h - int(1.5 * k),
                                   fill=col, outline="")

    # ------------------------------------------------------------ 操作
    def press(self, e):
        self._zone = self.zone_at(e.x)
        self._sx, self._sy = e.x_root, e.y_root
        self._ox, self._oy = self.root.winfo_x(), self.root.winfo_y()
        self._moved = False

    def drag(self, e):
        if not hasattr(self, "_sx") or self._zone:
            return
        dx, dy = e.x_root - self._sx, e.y_root - self._sy
        if not self._moved and abs(dx) + abs(dy) < 4:
            return
        self._moved = True
        self.root.geometry("+%d+%d" % (self._ox + dx, self._oy + dy))

    def release(self, e):
        z = getattr(self, "_zone", None)
        if z:
            if z == "chk":    self.toggle()
            elif z == "prev": self.cycle(-1)
            elif z == "next": self.cycle(1)
            elif z == "open": open_main()
            elif z == "close": self.quit_app()
            return
        if getattr(self, "_moved", False):
            self.save_pos(self.root.winfo_x(), self.root.winfo_y())
        else:
            open_main()

    def menu(self, e):
        try:
            self.m.tk_popup(e.x_root, e.y_root)
        finally:
            self.m.grab_release()

    def toggle(self):
        ts = self.ts()
        if not ts:
            return
        tid = ts[self.idx].get("id")
        with _lock:
            d = load()
            for x in d["tasks"]:
                if x.get("id") == tid:
                    x["done"] = not x.get("done")
            save(d)
            self.d = d
        self.mtime = self._mtime()
        ts = self.ts()
        if self.idx < len(ts) and ts[self.idx].get("done"):
            n = self._first_undone()
            if ts and not ts[n].get("done"):
                self.idx = n
        self.render()

    def cycle(self, step):
        ts = self.ts()
        if ts:
            self.idx = (self.idx + step) % len(ts)
            self.auto_t = time.time()
            self.render()

    def toggle_auto(self):
        v = bool(self.autoVar.get())
        with _lock:
            d = load()
            d["settings"]["miniAuto"] = v
            save(d)
            self.d = d
        self.mtime = self._mtime()

    def hide(self):
        MINI_VISIBLE[0] = False
        self.root.withdraw()

    def show(self):
        MINI_VISIBLE[0] = True
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        self.reload(True)

    def quit_app(self):
        if alive(HWNDS.get("main", 0)):
            close_win(HWNDS["main"])
        self.root.after(200, lambda: os._exit(0))

    # ------------------------------------------------------------ ループ
    def reload(self, force=False):
        m = self._mtime()
        if force or m != self.mtime:
            self.mtime = m
            with _lock:
                self.d = load()
            self.render()

    def tick(self):
        try:
            while True:
                cmd, _ = CMDQ.get_nowait()
                if cmd == "show":
                    self.show()
                elif cmd == "reload":
                    self.reload(True)
                elif cmd == "quit":
                    self.quit_app()
        except queue.Empty:
            pass
        self.reload()
        if self.d["settings"].get("miniAuto") and time.time() - self.auto_t > 8:
            self.auto_t = time.time()
            ts = self.ts()
            un = [i for i, t in enumerate(ts) if not t.get("done")]
            if un:
                nxt = [i for i in un if i > self.idx]
                self.idx = nxt[0] if nxt else un[0]
                self.render()
        day = time.strftime("%Y-%m-%d")
        if getattr(self, "_day", day) != day:      # 日付が変わったら繰り越し処理
            roll_day()
            self.reload(True)
            self.idx = self._first_undone()
            self.render()
        self._day = day
        self._n = getattr(self, "_n", 0) + 1
        if MINI_VISIBLE[0] and self._n % 8 == 0:
            self.root.attributes("-topmost", True)
        self.root.after(700, self.tick)


class TBServer(ThreadingHTTPServer):
    allow_reuse_address = False    # 他プロセスとポートを奪い合わない


def _probe(port, path="/api/ping", data=None):
    """そのポートに居るのが TaskBoard 自身かどうか"""
    import urllib.request
    try:
        r = urllib.request.urlopen("http://127.0.0.1:%d%s" % (port, path), data=data, timeout=1.0)
        return MARK in r.read().decode("utf-8", "ignore")
    except Exception:
        return False


def start_server():
    """空いているポートで待ち受ける。既に TaskBoard が起動済みならそちらを前面に出す。"""
    global PORT
    for port in PORT_CANDIDATES:
        if _probe(port):
            _probe(port, "/api/win/mini", b"{}")
            return None
    for port in PORT_CANDIDATES:
        try:
            srv = TBServer(("127.0.0.1", port), H)
        except OSError:
            continue                       # 他プロセスが使用中 → 次の候補へ
        PORT = port
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        ok = False
        for _ in range(10):
            if _probe(port):
                ok = True
                break
            time.sleep(0.1)
        if ok:
            return srv
        srv.shutdown(); srv.server_close()  # 応答が自分のものでない（横取りされた）
    return None


def main():
    srv = start_server()
    if srv is None:
        return
    roll_day()
    threading.Thread(target=watchdog, daemon=True).start()
    root = tk.Tk()
    root.title("タスクボード ミニ")
    MiniBar(root)
    root.mainloop()


if __name__ == "__main__":
    main()
