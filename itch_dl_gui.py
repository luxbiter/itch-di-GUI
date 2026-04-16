"""
itch-dl GUI  v4  —  CustomTkinter + Fluent 2 / WinUI 3 design
Python 3.10+  ·  Windows (primary) · macOS · Linux
"""

import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog, messagebox
import subprocess, threading, json, shutil, platform, sys, re, webbrowser, os
from urllib.parse import quote as _urlquote
from pathlib import Path
from datetime import datetime

try:
    import requests as _req
    _HAS_REQUESTS = True
except ImportError:
    _HAS_REQUESTS = False

# ── DPI awareness (Windows) ───────────────────────────────────────────────────
if platform.system() == "Windows":
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

# ── CustomTkinter global setup ────────────────────────────────────────────────
_THEME_FILE = Path(__file__).parent / "fluent.json"
ctk.set_appearance_mode("light")
if _THEME_FILE.exists():
    ctk.set_default_color_theme(str(_THEME_FILE))
else:
    ctk.set_default_color_theme("blue")

# ── Fluent 2 accent colour (Windows system blue) ──────────────────────────────
ACCENT       = "#0078D4"
ACCENT_HOVER = "#006CBE"
ACCENT_TEXT  = "#FFFFFF"
DANGER       = "#C42B1C"
DANGER_HOVER = "#A82117"
SUCCESS_FG   = "#107C10"
WARN_FG      = "#9D5D00"
NAV_BG_LIGHT = "#F3F3F3"
NAV_ACT_LIGHT= "#E3E3E3"
NAV_IND      = "#0078D4"
CARD_LIGHT   = "#FFFFFF"
BASE_LIGHT   = "#F3F3F3"
TEXT_PRI     = "#1A1A1A"
TEXT_SEC     = "#5D5D5D"
TEXT_TER     = "#8A8A8A"
STROKE       = "#E5E5E5"

# ── Persistence ───────────────────────────────────────────────────────────────
CONFIG_DIR  = Path.home() / ".config" / "itch-dl-gui"
CONFIG_FILE = CONFIG_DIR / "config.json"

def load_cfg() -> dict:
    try:
        if CONFIG_FILE.exists():
            return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}

def save_cfg(d: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")

# ── Runner detection ──────────────────────────────────────────────────────────
def find_runner() -> tuple[str, list[str]] | None:
    try:
        import importlib.util
        if importlib.util.find_spec("itch_dl") is not None:
            return ("python -m itch_dl", [sys.executable, "-m", "itch_dl"])
    except Exception:
        pass
    if shutil.which("uvx"):      return ("uvx",     ["uvx", "itch-dl"])
    if shutil.which("pipx"):     return ("pipx",    ["pipx", "run", "itch-dl"])
    if shutil.which("itch-dl"):  return ("itch-dl", ["itch-dl"])
    return None

# ── itch-dl patch (3 files) ───────────────────────────────────────────────────
_H_OLD = ('        else:  # Single game\n'
          '            # Just clean and return the URL:\n'
          '            return [f"https://{url_parts.netloc}/{url_path_parts[0]}"]\n')
_H_NEW = ('        else:  # Single game\n'
          '            # Preserve ?password= if present (patched by itch-dl-gui)\n'
          '            _qs = f"?{url_parts.query}" if url_parts.query else ""\n'
          '            return [f"https://{url_parts.netloc}/{url_path_parts[0]}{_qs}"]\n')
_C_OLD = ('ITCH_GAME_URL_REGEX = r"^https:\\/\\/(?P<author>[\\w\\d\\-_]+)'
          '.itch.io\\/(?P<game>[\\w\\d\\-_]+)$"')
_C_NEW = ('ITCH_GAME_URL_REGEX = r"^https:\\/\\/(?P<author>[\\w\\d\\-_]+)'
          '.itch.io\\/(?P<game>[\\w\\d\\-_]+)(?:\\?.*)?$"  # patched by itch-dl-gui')
_D_OLD = ('        match = re.match(ITCH_GAME_URL_REGEX, url)\n'
          '        if not match:\n'
          '            return DownloadResult(url, False, '
          '[f"Game URL is invalid: {url} - please file a new issue."], [])\n'
          '\n'
          '        author, game = match["author"], match["game"]\n')
_D_NEW = ('        # Strip query string for matching/path (patched by itch-dl-gui)\n'
          '        _base_url = url.split("?")[0]\n'
          '        match = re.match(ITCH_GAME_URL_REGEX, _base_url)\n'
          '        if not match:\n'
          '            return DownloadResult(url, False, '
          '[f"Game URL is invalid: {url} - please file a new issue."], [])\n'
          '\n'
          '        author, game = match["author"], match["game"]\n')

def _find_pkg() -> Path | None:
    try:
        import importlib.util
        spec = importlib.util.find_spec("itch_dl.handlers")
        if spec and spec.origin:
            return Path(spec.origin).parent
    except Exception:
        pass
    for base in (
        Path.home() / ".local" / "share" / "uv" / "tools",
        Path(os.environ.get("LOCALAPPDATA", "")) / "uv" / "tools",
        Path(os.environ.get("APPDATA", ""))      / "uv" / "tools",
    ):
        if base.is_dir():
            for p in (list(base.glob("itch?dl*/Lib/site-packages/itch_dl/handlers.py")) +
                      list(base.glob("itch?dl*/lib/python*/site-packages/itch_dl/handlers.py"))):
                return p.parent
    return None

def _patch_one(path: Path, old: str, new: str, marker: str) -> str:
    try:
        src = path.read_text(encoding="utf-8")
    except Exception as e:
        return f"읽기 실패: {e}"
    if marker in src:
        return "이미 패치됨"
    if old not in src:
        return "대상 없음"
    patched = src.replace(old, new, 1)
    try:
        path.write_text(patched, encoding="utf-8")
    except PermissionError:
        try:
            import tempfile
            tmp = Path(tempfile.mktemp(dir=path.parent, suffix=".tmp"))
            tmp.write_text(patched, encoding="utf-8")
            os.replace(tmp, path)
        except Exception as e:
            return f"권한 오류: {e}"
    except Exception as e:
        return f"쓰기 실패: {e}"
    return "패치 완료"

def patch_itchdl() -> list[str]:
    pkg = _find_pkg()
    if pkg is None:
        return ["itch_dl 패키지를 찾을 수 없습니다."]
    results = [
        f"handlers.py:   {_patch_one(pkg/'handlers.py',  _H_OLD, _H_NEW, 'patched by itch-dl-gui')}",
        f"consts.py:     {_patch_one(pkg/'consts.py',    _C_OLD, _C_NEW, 'patched by itch-dl-gui')}",
        f"downloader.py: {_patch_one(pkg/'downloader.py',_D_OLD, _D_NEW, 'patched by itch-dl-gui')}",
    ]
    try:
        import importlib, itch_dl.consts, itch_dl.handlers, itch_dl.downloader
        importlib.reload(itch_dl.consts)
        importlib.reload(itch_dl.handlers)
        importlib.reload(itch_dl.downloader)
    except Exception:
        pass
    return results

# ── Preflight password check ──────────────────────────────────────────────────
_GAME_RE = re.compile(r"https?://[^/]+\.itch\.io/[^/?#]+/?(?:\?.*)?$", re.IGNORECASE)

def preflight_needs_password(url: str) -> bool:
    if not _HAS_REQUESTS or not _GAME_RE.match(url.strip()):
        return False
    try:
        r = _req.get(url.strip(),
                     headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
                     timeout=8, allow_redirects=True)
        return r.status_code != 403 and "game_password_" in r.text
    except Exception:
        return False

_RESTRICTED = ("access restricted", "invalid game",
               "game data fetching failed", "likely access restricted")

def _is_restricted(line: str) -> bool:
    return any(p in line.lower() for p in _RESTRICTED)

# ─────────────────────────────────────────────────────────────────────────────
# Fluent accent button helper  (CTkButton with accent colour overrides)
# ─────────────────────────────────────────────────────────────────────────────
def AccentButton(parent, text, command=None, width=120, **kw):
    return ctk.CTkButton(
        parent, text=text, command=command, width=width,
        fg_color=ACCENT, hover_color=ACCENT_HOVER,
        text_color=ACCENT_TEXT, corner_radius=4,
        border_width=0, **kw)

def DangerButton(parent, text, command=None, width=80, **kw):
    return ctk.CTkButton(
        parent, text=text, command=command, width=width,
        fg_color=["#FDE7E9","#3D1A1A"],
        hover_color=["#FACCCA","#4D2020"],
        text_color=[DANGER, "#F48771"],
        corner_radius=4, border_width=1,
        border_color=["#F09090","#7A3030"], **kw)

def SubtleButton(parent, text, command=None, width=100, **kw):
    return ctk.CTkButton(
        parent, text=text, command=command, width=width,
        fg_color="transparent",
        hover_color=["#EBEBEB","#3A3A3A"],
        text_color=[ACCENT, "#5BA3D9"],
        corner_radius=4, border_width=0, **kw)

# ─────────────────────────────────────────────────────────────────────────────
# Password dialog
# ─────────────────────────────────────────────────────────────────────────────
class PasswordDialog(ctk.CTkToplevel):
    def __init__(self, parent, url: str):
        super().__init__(parent)
        self.result: str | None = None
        self.title("비밀번호 필요")
        self.geometry("460x280")
        self.resizable(False, False)
        self.grab_set()
        self.lift()
        self.focus_force()
        # centre on parent
        self.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width()  - 460) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - 280) // 2
        self.geometry(f"460x280+{px}+{py}")

        pad = ctk.CTkFrame(self, fg_color="transparent")
        pad.pack(fill="both", expand=True, padx=24, pady=20)

        # Icon + title row
        hdr = ctk.CTkFrame(pad, fg_color="transparent")
        hdr.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(hdr, text="🔒", font=ctk.CTkFont(size=28),
                     width=40).pack(side="left", padx=(0, 12))
        col = ctk.CTkFrame(hdr, fg_color="transparent")
        col.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(col, text="비밀번호로 보호된 페이지",
                     font=ctk.CTkFont(size=15, weight="bold"),
                     anchor="w").pack(fill="x")
        short = (url[:56] + "…") if len(url) > 56 else url
        ctk.CTkLabel(col, text=short, font=ctk.CTkFont(size=13),
                     text_color=TEXT_SEC, anchor="w").pack(fill="x")

        ctk.CTkLabel(pad, text="게임 페이지 비밀번호를 입력하세요.",
                     font=ctk.CTkFont(size=14), text_color=TEXT_SEC,
                     anchor="w").pack(fill="x", pady=(0, 8))

        self._entry = ctk.CTkEntry(pad, placeholder_text="비밀번호",
                                    show="●", height=36)
        self._entry.pack(fill="x", pady=(0, 16))
        self._entry.focus()

        btn_row = ctk.CTkFrame(pad, fg_color="transparent")
        btn_row.pack(fill="x")
        ctk.CTkButton(btn_row, text="취소", command=self.destroy,
                      width=100, fg_color="transparent",
                      border_width=1, corner_radius=4,
                      text_color=TEXT_PRI,
                      border_color=STROKE).pack(side="right", padx=(6, 0))
        AccentButton(btn_row, "확인", command=self._ok,
                     width=100).pack(side="right")

        self.bind("<Return>", lambda _: self._ok())
        self.bind("<Escape>", lambda _: self.destroy())

    def _ok(self):
        v = self._entry.get().strip()
        if v:
            self.result = v
        self.destroy()

# ─────────────────────────────────────────────────────────────────────────────
# Profile name dialog
# ─────────────────────────────────────────────────────────────────────────────
class ProfileDialog(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.result: str | None = None
        self.title("프로필 저장")
        self.geometry("400x200")
        self.resizable(False, False)
        self.grab_set()
        self.lift()
        self.focus_force()
        px = parent.winfo_rootx() + (parent.winfo_width()  - 400) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - 200) // 2
        self.geometry(f"400x200+{px}+{py}")

        pad = ctk.CTkFrame(self, fg_color="transparent")
        pad.pack(fill="both", expand=True, padx=24, pady=20)
        ctk.CTkLabel(pad, text="프로필 이름",
                     font=ctk.CTkFont(size=15, weight="bold"),
                     anchor="w").pack(fill="x", pady=(0, 10))
        self._entry = ctk.CTkEntry(pad,
                                    placeholder_text="예: GMTK 2023 / 윈도우 전용",
                                    height=36)
        self._entry.pack(fill="x", pady=(0, 16))
        self._entry.focus()

        btn_row = ctk.CTkFrame(pad, fg_color="transparent")
        btn_row.pack(fill="x")
        ctk.CTkButton(btn_row, text="취소", command=self.destroy,
                      width=100, fg_color="transparent",
                      border_width=1, corner_radius=4,
                      text_color=TEXT_PRI,
                      border_color=STROKE).pack(side="right", padx=(6, 0))
        AccentButton(btn_row, "저장", command=self._ok,
                     width=100).pack(side="right")

        self.bind("<Return>", lambda _: self._ok())
        self.bind("<Escape>", lambda _: self.destroy())

    def _ok(self):
        v = self._entry.get().strip()
        if v:
            self.result = v
        self.destroy()

# ─────────────────────────────────────────────────────────────────────────────
# Main Application
# ─────────────────────────────────────────────────────────────────────────────
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("itch-dl")
        self.geometry("1040x820")
        self.minsize(840, 620)

        self._cfg      = load_cfg()
        self._runner   = find_runner()
        self._process: subprocess.Popen | None = None
        self._profiles: list[dict] = self._cfg.get("profiles", [])
        self._history:  list[dict] = self._cfg.get("history",  [])
        self._plat_sel: set[str]   = set()
        self._type_sel: set[str]   = set()

        # All tk vars before UI build
        self._url_var      = tk.StringVar()
        self._saveto_var   = tk.StringVar()
        self._apikey_var   = tk.StringVar(value=self._cfg.get("api_key", ""))
        self._parallel_var = tk.StringVar(value="1")
        self._mirror_var   = tk.BooleanVar()
        self._urlonly_var  = tk.BooleanVar()
        self._verbose_var  = tk.BooleanVar()
        self._glob_var     = tk.StringVar()
        self._regex_var    = tk.StringVar()
        self._ugl_var      = tk.StringVar()
        self._ure_var      = tk.StringVar()

        self._build_ui()

        # Traces AFTER full UI build
        for v in (self._url_var, self._saveto_var, self._apikey_var,
                  self._parallel_var, self._glob_var, self._regex_var,
                  self._ugl_var, self._ure_var):
            v.trace_add("write", lambda *_: self._update_cmd())
        for bv in (self._mirror_var, self._urlonly_var, self._verbose_var):
            bv.trace_add("write", lambda *_: self._update_cmd())

        self._update_cmd()
        self.after(400, self._patch_async)

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ── Navigation rail ───────────────────────────────────────────────────
        nav = ctk.CTkFrame(self, width=210, corner_radius=0,
                           fg_color=NAV_BG_LIGHT,
                           border_width=0)
        nav.grid(row=0, column=0, sticky="ns")
        nav.grid_propagate(False)

        # Branding
        brand = ctk.CTkFrame(nav, fg_color="transparent")
        brand.pack(fill="x", padx=16, pady=(20, 4))
        ctk.CTkLabel(brand, text="itch-dl",
                     font=ctk.CTkFont(size=20, weight="bold"),
                     text_color=TEXT_PRI, anchor="w").pack(fill="x")
        ctk.CTkLabel(brand, text="itch.io 게임 다운로더",
                     font=ctk.CTkFont(size=13),
                     text_color=TEXT_SEC, anchor="w").pack(fill="x")

        ctk.CTkFrame(nav, height=1, fg_color=STROKE,
                     corner_radius=0).pack(fill="x", padx=12, pady=(12, 8))

        self._nav_btns: dict[str, ctk.CTkButton] = {}
        self._nav_indicators: dict[str, ctk.CTkFrame] = {}

        for icon, label, key in [
            ("↓", "다운로드",  "download"),
            ("≡", "프로필",    "profiles"),
            ("◷", "이력",      "history"),
            ("⚙", "설정",      "settings"),
        ]:
            row = ctk.CTkFrame(nav, fg_color="transparent", height=44)
            row.pack(fill="x", padx=6, pady=1)
            row.pack_propagate(False)

            # Left accent indicator
            ind = ctk.CTkFrame(row, width=3, corner_radius=2,
                               fg_color="transparent")
            ind.pack(side="left", fill="y", padx=(2, 0), pady=6)
            self._nav_indicators[key] = ind

            btn = ctk.CTkButton(
                row, text=f"  {icon}   {label}",
                font=ctk.CTkFont(size=14),
                anchor="w", height=36,
                fg_color="transparent",
                hover_color=NAV_ACT_LIGHT,
                text_color=TEXT_SEC,
                corner_radius=4,
                border_width=0,
                command=lambda k=key: self._show_page(k),
            )
            btn.pack(side="left", fill="x", expand=True, padx=(4, 4))
            self._nav_btns[key] = btn

        # ── Content area ──────────────────────────────────────────────────────
        self._content = ctk.CTkFrame(self, corner_radius=0,
                                      fg_color=BASE_LIGHT,
                                      border_width=0)
        self._content.grid(row=0, column=1, sticky="nsew")
        self._content.grid_columnconfigure(0, weight=1)
        self._content.grid_rowconfigure(0, weight=1)

        self._pages: dict[str, ctk.CTkFrame] = {}
        self._build_download_page()
        self._build_profiles_page()
        self._build_history_page()
        self._build_settings_page()
        self._show_page("download")

    def _show_page(self, key: str):
        for k, btn in self._nav_btns.items():
            active = k == key
            btn.configure(
                text_color=TEXT_PRI if active else TEXT_SEC,
                fg_color=NAV_ACT_LIGHT if active else "transparent",
                font=ctk.CTkFont(size=13, weight="bold" if active else "normal"),
            )
            self._nav_indicators[k].configure(
                fg_color=NAV_IND if active else "transparent")
        for k, page in self._pages.items():
            if k == key:
                page.grid(row=0, column=0, sticky="nsew")
            else:
                page.grid_remove()

    def _new_page(self, key: str) -> ctk.CTkScrollableFrame:
        f = ctk.CTkScrollableFrame(
            self._content,
            fg_color=BASE_LIGHT,
            corner_radius=0,
            scrollbar_button_color="#C8C8C8",
            scrollbar_button_hover_color="#8A8A8A",
        )
        f.grid_columnconfigure(0, weight=1)
        self._pages[key] = f
        return f

    # ── Section helpers ───────────────────────────────────────────────────────

    def _page_title(self, parent, text: str):
        ctk.CTkLabel(parent, text=text,
                     font=ctk.CTkFont(size=28, weight="bold"),
                     text_color=TEXT_PRI, anchor="w"
                     ).pack(fill="x", padx=24, pady=(24, 16))

    def _section_label(self, parent, text: str):
        ctk.CTkLabel(parent, text=text,
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=TEXT_SEC, anchor="w"
                     ).pack(fill="x", padx=24, pady=(12, 4))

    def _card(self, parent) -> ctk.CTkFrame:
        f = ctk.CTkFrame(parent, fg_color=CARD_LIGHT,
                         corner_radius=8, border_width=1,
                         border_color=STROKE)
        f.pack(fill="x", padx=20, pady=(0, 6))
        return f

    def _field_lbl(self, parent, text: str):
        ctk.CTkLabel(parent, text=text,
                     font=ctk.CTkFont(size=14),
                     text_color=TEXT_SEC, anchor="w"
                     ).pack(fill="x", pady=(0, 4))

    def _hint(self, parent, text: str):
        ctk.CTkLabel(parent, text=text,
                     font=ctk.CTkFont(size=13),
                     text_color=TEXT_TER, anchor="w"
                     ).pack(fill="x", pady=(3, 0))

    def _divider(self, parent):
        ctk.CTkFrame(parent, height=1, fg_color=STROKE,
                     corner_radius=0).pack(fill="x", pady=10)

    # ── Download page ─────────────────────────────────────────────────────────

    def _build_download_page(self):
        page = self._new_page("download")

        self._page_title(page, "다운로드")

        # URL + save path
        self._section_label(page, "기본 설정")
        c1 = self._card(page)
        inner1 = ctk.CTkFrame(c1, fg_color="transparent")
        inner1.pack(fill="x", padx=16, pady=14)

        self._field_lbl(inner1, "URL")
        ctk.CTkEntry(inner1, textvariable=self._url_var, height=36,
                     placeholder_text="https://itch.io/jam/gmtk-2023  또는  https://user.itch.io/game"
                     ).pack(fill="x")
        self._hint(inner1, "게임잼 · 컬렉션 · 라이브러리 · 크리에이터 · 개별 게임")

        self._divider(inner1)

        self._field_lbl(inner1, "저장 경로")
        path_row = ctk.CTkFrame(inner1, fg_color="transparent")
        path_row.pack(fill="x")
        path_row.grid_columnconfigure(0, weight=1)
        ctk.CTkEntry(path_row, textvariable=self._saveto_var, height=36,
                     placeholder_text="기본값: 현재 디렉토리"
                     ).grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(path_row, text="찾아보기", command=self._browse,
                      width=90, height=36, corner_radius=4,
                      border_width=1, border_color=STROKE,
                      fg_color="transparent",
                      hover_color="#EBEBEB",
                      text_color=TEXT_PRI,
                      ).grid(row=0, column=1, padx=(8, 0))

        # Platform filter
        self._section_label(page, "플랫폼 필터")
        c2 = self._card(page)
        inner2 = ctk.CTkFrame(c2, fg_color="transparent")
        inner2.pack(fill="x", padx=16, pady=14)
        self._hint(inner2, "선택하지 않으면 모든 플랫폼 다운로드")
        plat_row = ctk.CTkFrame(inner2, fg_color="transparent")
        plat_row.pack(fill="x", pady=(8, 0))
        self._plat_btns: dict[str, ctk.CTkButton] = {}
        for label, key in [("Windows","windows"),("Linux","linux"),
                            ("macOS","osx"),("Android","android")]:
            btn = ctk.CTkButton(
                plat_row, text=label, width=88, height=30,
                corner_radius=4, border_width=1,
                fg_color="transparent",
                border_color=STROKE,
                text_color=TEXT_SEC,
                hover_color="#EBEBEB",
                command=lambda k=key: self._toggle_plat(k),
            )
            btn.pack(side="left", padx=(0, 6))
            self._plat_btns[key] = btn

        # File type filter
        self._section_label(page, "파일 타입 필터")
        c3 = self._card(page)
        inner3 = ctk.CTkFrame(c3, fg_color="transparent")
        inner3.pack(fill="x", padx=16, pady=14)
        type_row = ctk.CTkFrame(inner3, fg_color="transparent")
        type_row.pack(fill="x")
        self._type_btns: dict[str, ctk.CTkButton] = {}
        for t in ["default","flash","unity","java","html","soundtrack","book","documentation"]:
            btn = ctk.CTkButton(
                type_row, text=t, width=0, height=28,
                corner_radius=4, border_width=1,
                fg_color="transparent",
                border_color=STROKE,
                text_color=TEXT_SEC,
                hover_color="#EBEBEB",
                command=lambda k=t: self._toggle_type(k),
            )
            btn.pack(side="left", padx=(0, 5))
            self._type_btns[t] = btn

        # Options
        self._section_label(page, "옵션")
        c4 = self._card(page)
        inner4 = ctk.CTkFrame(c4, fg_color="transparent")
        inner4.pack(fill="x", padx=16, pady=14)

        for label, desc, var in [
            ("웹 미러링",   "게임 페이지 이미지·에셋도 저장",       self._mirror_var),
            ("URL만 출력",  "실제 다운로드 없이 URL 목록만 출력",   self._urlonly_var),
            ("상세 로그",   "Verbose 출력",                       self._verbose_var),
        ]:
            row = ctk.CTkFrame(inner4, fg_color="transparent")
            row.pack(fill="x", pady=5)
            col = ctk.CTkFrame(row, fg_color="transparent")
            col.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(col, text=label, font=ctk.CTkFont(size=14),
                         text_color=TEXT_PRI, anchor="w").pack(fill="x")
            ctk.CTkLabel(col, text=desc, font=ctk.CTkFont(size=13),
                         text_color=TEXT_TER, anchor="w").pack(fill="x")
            ctk.CTkSwitch(row, text="", variable=var,
                          onvalue=True, offvalue=False,
                          width=46, height=24,
                          command=self._update_cmd,
                          ).pack(side="right")

        self._divider(inner4)
        par_row = ctk.CTkFrame(inner4, fg_color="transparent")
        par_row.pack(fill="x", pady=5)
        pcol = ctk.CTkFrame(par_row, fg_color="transparent")
        pcol.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(pcol, text="병렬 다운로드 수",
                     font=ctk.CTkFont(size=14),
                     text_color=TEXT_PRI, anchor="w").pack(fill="x")
        ctk.CTkLabel(pcol, text="동시 스레드 수 (기본 1, 최대 권장 4)",
                     font=ctk.CTkFont(size=13),
                     text_color=TEXT_TER, anchor="w").pack(fill="x")
        ctk.CTkEntry(par_row, textvariable=self._parallel_var,
                     width=60, height=30, justify="center").pack(side="right")

        # File / URL filters
        self._section_label(page, "파일 / URL 필터")
        c5 = self._card(page)
        inner5 = ctk.CTkFrame(c5, fg_color="transparent")
        inner5.pack(fill="x", padx=16, pady=14)
        inner5.grid_columnconfigure((0, 1), weight=1)

        for i, (lbl, var, ph) in enumerate([
            ("파일 Glob",  self._glob_var,  "예: *.zip"),
            ("파일 Regex", self._regex_var, r"예: game_.*\.zip"),
            ("URL Glob",   self._ugl_var,   "예: https://*.itch.io/*"),
            ("URL Regex",  self._ure_var,   r"예: https://.*\.itch\.io/.*"),
        ]):
            col = i % 2
            f = ctk.CTkFrame(inner5, fg_color="transparent")
            f.grid(row=i // 2, column=col, sticky="ew",
                   padx=(0, 8) if col == 0 else (8, 0),
                   pady=(0, 0) if i < 2 else (10, 0))
            ctk.CTkLabel(f, text=lbl, font=ctk.CTkFont(size=13),
                         text_color=TEXT_SEC, anchor="w").pack(fill="x", pady=(0, 3))
            ctk.CTkEntry(f, textvariable=var, height=32,
                         placeholder_text=ph).pack(fill="x")

        # Command preview
        self._section_label(page, "명령어 미리보기")
        c6 = self._card(page)
        inner6 = ctk.CTkFrame(c6, fg_color="transparent")
        inner6.pack(fill="x", padx=16, pady=14)

        self._cmd_box = ctk.CTkTextbox(
            inner6, height=72, corner_radius=4,
            fg_color="#F5F5F5", border_width=1,
            border_color=STROKE,
            font=ctk.CTkFont(family="Cascadia Code" if platform.system() == "Windows"
                             else "Courier New", size=12),
            state="disabled", wrap="word",
        )
        self._cmd_box.pack(fill="x", pady=(0, 10))

        btn_row = ctk.CTkFrame(inner6, fg_color="transparent")
        btn_row.pack(fill="x")
        AccentButton(btn_row, "▶  다운로드 시작",
                     command=self._start_download, width=160).pack(side="left")
        ctk.CTkButton(btn_row, text="복사", command=self._copy_cmd,
                      width=80, height=32, corner_radius=4,
                      border_width=1, border_color=STROKE,
                      fg_color="transparent", hover_color="#EBEBEB",
                      text_color=TEXT_PRI).pack(side="left", padx=(8, 0))
        SubtleButton(btn_row, "프로필 저장",
                     command=self._save_profile, width=100).pack(side="left", padx=(8, 0))

        # Log
        self._section_label(page, "출력 로그")
        c7 = self._card(page)
        c7.configure(fg_color="#1E1E1E", border_color="#333333")
        inner7 = ctk.CTkFrame(c7, fg_color="transparent")
        inner7.pack(fill="x", padx=16, pady=14)

        self._log = ctk.CTkTextbox(
            inner7, height=220, corner_radius=4,
            fg_color="#1E1E1E", border_width=0,
            text_color="#D4D4D4",
            font=ctk.CTkFont(family="Cascadia Code" if platform.system() == "Windows"
                             else "Courier New", size=12),
            state="disabled",
            scrollbar_button_color="#555555",
            scrollbar_button_hover_color="#888888",
        )
        self._log.pack(fill="x", pady=(0, 8))
        # colour tags for CTkTextbox (underlying tk.Text)
        self._log._textbox.tag_configure("ok",   foreground="#4EC9B0")
        self._log._textbox.tag_configure("err",  foreground="#F48771")
        self._log._textbox.tag_configure("warn", foreground="#CE9178")
        self._log._textbox.tag_configure("info", foreground="#9CDCFE")

        log_btns = ctk.CTkFrame(inner7, fg_color="transparent")
        log_btns.pack(fill="x")
        DangerButton(log_btns, "■  중단", command=self._stop_dl,
                     width=90).pack(side="left")
        SubtleButton(log_btns, "지우기", command=self._clear_log,
                     width=80).pack(side="left", padx=(8, 0))
        # spacer for bottom padding
        ctk.CTkFrame(page, height=24, fg_color="transparent").pack()

    # ── Profiles page ─────────────────────────────────────────────────────────

    def _build_profiles_page(self):
        page = self._new_page("profiles")
        self._page_title(page, "프로필")
        self._prof_host = page
        self._refresh_profiles()

    def _refresh_profiles(self):
        # Remove old profile cards (keep page title = first child)
        children = self._prof_host.winfo_children()
        for w in children[1:]:   # skip the title label
            w.destroy()
        if not self._profiles:
            ctk.CTkLabel(self._prof_host, text="저장된 프로필이 없습니다.",
                         font=ctk.CTkFont(size=14),
                         text_color=TEXT_TER).pack(pady=48)
            return
        for i, prof in enumerate(self._profiles):
            c = ctk.CTkFrame(self._prof_host, fg_color=CARD_LIGHT,
                             corner_radius=8, border_width=1,
                             border_color=STROKE)
            c.pack(fill="x", padx=20, pady=(0, 8))
            c.grid_columnconfigure(0, weight=1)

            info = ctk.CTkFrame(c, fg_color="transparent")
            info.grid(row=0, column=0, sticky="ew", padx=14, pady=12)
            ctk.CTkLabel(info, text=prof["name"],
                         font=ctk.CTkFont(size=14, weight="bold"),
                         text_color=TEXT_PRI, anchor="w").pack(fill="x")
            plats = ", ".join(prof["state"].get("plat", [])) or "모든 플랫폼"
            ctk.CTkLabel(info, text=f"{plats}  ·  {prof.get('created','')}",
                         font=ctk.CTkFont(size=13),
                         text_color=TEXT_SEC, anchor="w").pack(fill="x")

            btns = ctk.CTkFrame(c, fg_color="transparent")
            btns.grid(row=0, column=1, sticky="e", padx=12)
            ctk.CTkButton(btns, text="적용", width=72, height=30,
                          corner_radius=4, border_width=1,
                          fg_color="transparent", border_color=STROKE,
                          hover_color="#EBEBEB", text_color=TEXT_PRI,
                          command=lambda s=prof["state"]: (
                              self._load_state(s), self._show_page("download"))
                          ).pack(side="left", padx=(0, 6))
            DangerButton(btns, "삭제", width=64, height=30,
                         command=lambda idx=i: self._del_profile(idx)
                         ).pack(side="left")

    # ── History page ──────────────────────────────────────────────────────────

    def _build_history_page(self):
        page = self._new_page("history")
        hdr = ctk.CTkFrame(page, fg_color="transparent")
        hdr.pack(fill="x", padx=20, pady=(24, 0))
        hdr.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(hdr, text="이력",
                     font=ctk.CTkFont(size=24, weight="bold"),
                     text_color=TEXT_PRI, anchor="w"
                     ).grid(row=0, column=0, sticky="w")
        SubtleButton(hdr, "전체 삭제", command=self._clear_history,
                     width=90).grid(row=0, column=1, sticky="e")
        self._hist_host = page
        self._refresh_history()

    def _refresh_history(self):
        children = self._hist_host.winfo_children()
        for w in children[1:]:
            w.destroy()
        if not self._history:
            ctk.CTkLabel(self._hist_host, text="아직 다운로드 이력이 없습니다.",
                         font=ctk.CTkFont(size=14),
                         text_color=TEXT_TER).pack(pady=48)
            return
        for item in self._history:
            c = ctk.CTkFrame(self._hist_host, fg_color=CARD_LIGHT,
                             corner_radius=8, border_width=1,
                             border_color=STROKE)
            c.pack(fill="x", padx=20, pady=(0, 8))
            c.grid_columnconfigure(0, weight=1)
            info = ctk.CTkFrame(c, fg_color="transparent")
            info.grid(row=0, column=0, sticky="ew", padx=14, pady=12)
            ctk.CTkLabel(info, text=item.get("url", ""),
                         font=ctk.CTkFont(size=14, weight="bold"),
                         text_color=TEXT_PRI, anchor="w").pack(fill="x")
            ctk.CTkLabel(info, text=item.get("time", ""),
                         font=ctk.CTkFont(size=13),
                         text_color=TEXT_SEC, anchor="w").pack(fill="x")
            ctk.CTkButton(c, text="불러오기", width=80, height=30,
                          corner_radius=4, border_width=1,
                          fg_color="transparent", border_color=STROKE,
                          hover_color="#EBEBEB", text_color=TEXT_PRI,
                          command=lambda s=item["state"]: (
                              self._load_state(s), self._show_page("download"))
                          ).grid(row=0, column=1, sticky="e", padx=12)

    # ── Settings page ─────────────────────────────────────────────────────────

    def _build_settings_page(self):
        page = self._new_page("settings")
        self._page_title(page, "설정")

        # API key
        self._section_label(page, "API 키")
        c1 = self._card(page)
        inner1 = ctk.CTkFrame(c1, fg_color="transparent")
        inner1.pack(fill="x", padx=16, pady=14)
        ctk.CTkLabel(inner1, text="itch.io API 키",
                     font=ctk.CTkFont(size=13), text_color=TEXT_SEC,
                     anchor="w").pack(fill="x", pady=(0, 4))
        kr = ctk.CTkFrame(inner1, fg_color="transparent")
        kr.pack(fill="x")
        kr.grid_columnconfigure(0, weight=1)
        self._key_entry = ctk.CTkEntry(kr, textvariable=self._apikey_var,
                                        show="●", height=36,
                                        placeholder_text="itch.io API 키")
        self._key_entry.grid(row=0, column=0, sticky="ew")
        ctk.CTkButton(kr, text="보기", width=60, height=36,
                      corner_radius=4, border_width=1,
                      fg_color="transparent", border_color=STROKE,
                      hover_color="#EBEBEB", text_color=TEXT_PRI,
                      command=self._toggle_key
                      ).grid(row=0, column=1, padx=(6, 0))
        AccentButton(kr, "저장", command=self._save_key,
                     width=60).grid(row=0, column=2, padx=(6, 0))

        lnk = ctk.CTkLabel(inner1,
                            text="API 키 발급받기  →  itch.io/user/settings/api-keys",
                            font=ctk.CTkFont(size=13),
                            text_color=ACCENT, anchor="w", cursor="hand2")
        lnk.pack(anchor="w", pady=(8, 0))
        lnk.bind("<Button-1>", lambda _: webbrowser.open(
            "https://itch.io/user/settings/api-keys"))

        # Runner status
        self._section_label(page, "실행 환경")
        c2 = self._card(page)
        inner2 = ctk.CTkFrame(c2, fg_color="transparent")
        inner2.pack(fill="x", padx=16, pady=14)
        self._runner_box = ctk.CTkTextbox(
            inner2, height=80, corner_radius=4,
            fg_color="#F5F5F5", border_width=1, border_color=STROKE,
            font=ctk.CTkFont(family="Cascadia Code" if platform.system() == "Windows"
                             else "Courier New", size=12),
            state="disabled",
        )
        self._runner_box.pack(fill="x")
        ctk.CTkButton(inner2, text="uv 설치  (uvx + itch-dl 포함)",
                      command=self._install_uv,
                      height=34, corner_radius=4,
                      border_width=1, border_color=STROKE,
                      fg_color="transparent", hover_color="#EBEBEB",
                      text_color=TEXT_PRI,
                      ).pack(anchor="w", pady=(10, 0))
        self._update_runner_txt()

        # About
        self._section_label(page, "정보")
        c3 = self._card(page)
        inner3 = ctk.CTkFrame(c3, fg_color="transparent")
        inner3.pack(fill="x", padx=16, pady=14)
        for line in [
            "itch-dl GUI  —  Fluent 2 / WinUI 3 design  ·  CustomTkinter",
            "github.com/DragoonAethis/itch-dl",
            f"Python {sys.version.split()[0]}  ·  {platform.system()} {platform.release()}",
        ]:
            ctk.CTkLabel(inner3, text=line, font=ctk.CTkFont(size=13),
                         text_color=TEXT_SEC, anchor="w").pack(fill="x", pady=1)
        ctk.CTkFrame(page, height=24, fg_color="transparent").pack()

    # ── Chip helpers ──────────────────────────────────────────────────────────

    def _toggle_plat(self, key: str):
        if key in self._plat_sel:
            self._plat_sel.discard(key)
            self._plat_btns[key].configure(
                fg_color="transparent", text_color=TEXT_SEC,
                border_color=STROKE)
        else:
            self._plat_sel.add(key)
            self._plat_btns[key].configure(
                fg_color="#EFF6FC", text_color=ACCENT,
                border_color=ACCENT)
        self._update_cmd()

    def _toggle_type(self, key: str):
        if key in self._type_sel:
            self._type_sel.discard(key)
            self._type_btns[key].configure(
                fg_color="transparent", text_color=TEXT_SEC,
                border_color=STROKE)
        else:
            self._type_sel.add(key)
            self._type_btns[key].configure(
                fg_color="#EFF6FC", text_color=ACCENT,
                border_color=ACCENT)
        self._update_cmd()

    # ── State helpers ─────────────────────────────────────────────────────────

    def _get_state(self) -> dict:
        return {
            "url":      self._url_var.get().strip(),
            "api_key":  self._apikey_var.get().strip(),
            "saveto":   self._saveto_var.get().strip(),
            "parallel": self._parallel_var.get().strip(),
            "mirror":   self._mirror_var.get(),
            "urlsonly": self._urlonly_var.get(),
            "verbose":  self._verbose_var.get(),
            "glob":     self._glob_var.get().strip(),
            "regex":    self._regex_var.get().strip(),
            "urlglob":  self._ugl_var.get().strip(),
            "urlregex": self._ure_var.get().strip(),
            "plat":     list(self._plat_sel),
            "types":    list(self._type_sel),
        }

    def _load_state(self, s: dict):
        self._url_var.set(s.get("url", ""))
        self._apikey_var.set(s.get("api_key", ""))
        self._saveto_var.set(s.get("saveto", ""))
        self._parallel_var.set(str(s.get("parallel", 1)))
        self._mirror_var.set(s.get("mirror", False))
        self._urlonly_var.set(s.get("urlsonly", False))
        self._verbose_var.set(s.get("verbose", False))
        self._glob_var.set(s.get("glob", ""))
        self._regex_var.set(s.get("regex", ""))
        self._ugl_var.set(s.get("urlglob", ""))
        self._ure_var.set(s.get("urlregex", ""))
        # chips
        self._plat_sel = set(s.get("plat", []))
        self._type_sel = set(s.get("types", []))
        for k, btn in self._plat_btns.items():
            if k in self._plat_sel:
                btn.configure(fg_color="#EFF6FC", text_color=ACCENT, border_color=ACCENT)
            else:
                btn.configure(fg_color="transparent", text_color=TEXT_SEC, border_color=STROKE)
        for k, btn in self._type_btns.items():
            if k in self._type_sel:
                btn.configure(fg_color="#EFF6FC", text_color=ACCENT, border_color=ACCENT)
            else:
                btn.configure(fg_color="transparent", text_color=TEXT_SEC, border_color=STROKE)
        self._update_cmd()

    # ── Command builder ───────────────────────────────────────────────────────

    def _build_argv(self, password: str | None = None) -> list[str]:
        if not self._runner:
            return []
        s    = self._get_state()
        argv = list(self._runner[1])
        url  = s["url"]
        if password:
            pw  = password.strip()
            sep = "&" if "?" in url else "?"
            url = f"{url}{sep}password={_urlquote(pw, safe='')}"
        argv.append(url)
        if s["api_key"]:  argv += ["--api-key", s["api_key"]]
        if s["saveto"]:   argv += ["--download-to", s["saveto"]]
        try:
            par = int(s["parallel"])
            if par > 1: argv += ["--parallel", str(par)]
        except (ValueError, TypeError): pass
        if s["mirror"]:   argv.append("--mirror-web")
        if s["urlsonly"]: argv.append("--urls-only")
        if s["verbose"]:  argv.append("--verbose")
        for p in s["plat"]:  argv += ["--filter-files-platform", p]
        for t in s["types"]: argv += ["--filter-files-type", t]
        if s["glob"]:     argv += ["--filter-files-glob",  s["glob"]]
        if s["regex"]:    argv += ["--filter-files-regex", s["regex"]]
        if s["urlglob"]:  argv += ["--filter-urls-glob",   s["urlglob"]]
        if s["urlregex"]: argv += ["--filter-urls-regex",  s["urlregex"]]
        return argv

    def _update_cmd(self):
        if not hasattr(self, "_cmd_box"):
            return
        argv = self._build_argv()
        text = " \\\n  ".join(argv) if argv else "(실행 환경 없음 — 설정 탭에서 uv 설치)"
        self._cmd_box.configure(state="normal")
        self._cmd_box.delete("0.0", "end")
        self._cmd_box.insert("0.0", text)
        self._cmd_box.configure(state="disabled")

    def _copy_cmd(self):
        self.clipboard_clear()
        self.clipboard_append(" \\\n  ".join(self._build_argv()))
        self._toast("명령어 복사됨", "info")

    # ── Download flow ─────────────────────────────────────────────────────────

    def _start_download(self):
        if not self._runner:
            messagebox.showerror("실행 환경 없음",
                "uvx, pipx, itch-dl 중 아무것도 찾을 수 없습니다.\n"
                "설정 탭에서 uv를 설치해주세요.")
            return
        url = self._url_var.get().strip()
        if not url:
            messagebox.showwarning("URL 없음", "다운로드할 URL을 입력해주세요.")
            return
        self._log_add("[GUI] 페이지 확인 중...\n", "info")

        def _check():
            needs = preflight_needs_password(url)
            self.after(0, lambda: self._after_preflight(needs))

        threading.Thread(target=_check, daemon=True).start()

    def _after_preflight(self, needs_pw: bool):
        if needs_pw:
            self._log_add("[GUI] 비밀번호 보호 페이지 감지 → 비밀번호 입력 요청\n", "warn")
            dlg = PasswordDialog(self, self._url_var.get().strip())
            self.wait_window(dlg)
            if dlg.result is None:
                self._log_add("[GUI] 취소됨.\n", "warn"); return
            self._run_dl(password=dlg.result)
        else:
            self._run_dl()

    def _run_dl(self, password=None, _retry=False):
        argv = self._build_argv(password=password)
        self._log_add(f"[{datetime.now().strftime('%H:%M:%S')}] $ {' '.join(argv)}\n", "info")

        def worker():
            try:
                self._process = subprocess.Popen(
                    argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                    text=True, bufsize=1, encoding="utf-8", errors="replace")
                restricted = False
                for raw in self._process.stdout:
                    line = raw.rstrip("\n")
                    low  = line.lower()
                    tag  = ("err"  if any(w in low for w in ("error","failed","exception"))
                            else "ok"   if "download complete" in low
                            else "warn" if any(w in low for w in ("warning","skip","external"))
                            else None)
                    self._log_add(line + "\n", tag)
                    if not _retry and password is None and _is_restricted(line):
                        restricted = True
                self._process.wait()
                rc = self._process.returncode
                if restricted and not _retry:
                    self.after(0, self._fallback_pw)
                elif rc == 0:
                    self.after(0, lambda: self._on_done(True))
                    self.after(0, self._add_history)
                else:
                    self.after(0, lambda: self._on_done(False))
            except Exception as e:
                self._log_add(f"[오류] {e}\n", "err")
                self.after(0, lambda: self._on_done(False))

        threading.Thread(target=worker, daemon=True).start()

    def _fallback_pw(self):
        self._log_add("[GUI] itch-dl 접근 제한 감지 → 비밀번호 입력\n", "warn")
        dlg = PasswordDialog(self, self._url_var.get().strip())
        self.wait_window(dlg)
        if dlg.result is None:
            self._on_done(False); return
        self._run_dl(password=dlg.result, _retry=True)

    def _stop_dl(self):
        if self._process and self._process.poll() is None:
            self._process.terminate()
            self._log_add("[GUI] 다운로드 중단됨.\n", "warn")

    def _on_done(self, ok: bool):
        self._process = None
        if ok:
            self._log_add("✓  다운로드 완료!\n", "ok")
            self._toast("✓  다운로드 완료!", "ok")
        else:
            self._log_add("✗  오류 발생. 로그를 확인하세요.\n", "err")
            self._toast("✗  오류 발생", "err")

    # ── Log ───────────────────────────────────────────────────────────────────

    def _log_add(self, text: str, tag: str | None = None):
        def _do():
            # Directly write to the underlying tk.Text — bypass CTkTextbox
            # state management which causes a stray Entry to appear
            tb = self._log._textbox
            tb.configure(state="normal")
            if tag:
                start = tb.index("end-1c")
                tb.insert("end", text)
                tb.tag_add(tag, start, tb.index("end-1c"))
            else:
                tb.insert("end", text)
            tb.see("end")
            tb.configure(state="disabled")
        self.after(0, _do)

    def _clear_log(self):
        tb = self._log._textbox
        tb.configure(state="normal")
        tb.delete("1.0", "end")
        tb.configure(state="disabled")

    # ── Toast notification ────────────────────────────────────────────────────

    def _toast(self, msg: str, kind="info", ms=2400):
        colors = {"info": ACCENT, "ok": SUCCESS_FG,
                  "warn": WARN_FG, "err": DANGER}
        bg = colors.get(kind, ACCENT)
        if hasattr(self, "_toast_win") and self._toast_win.winfo_exists():
            self._toast_win.destroy()
        self._toast_win = ctk.CTkToplevel(self)
        self._toast_win.overrideredirect(True)
        self._toast_win.attributes("-topmost", True)
        self._toast_win.configure(fg_color=bg)
        ctk.CTkLabel(self._toast_win, text=msg,
                     font=ctk.CTkFont(size=14),
                     text_color="#FFFFFF",
                     fg_color=bg).pack(padx=20, pady=10)
        self._toast_win.update_idletasks()
        w = self._toast_win.winfo_width()
        h = self._toast_win.winfo_height()
        x = self.winfo_rootx() + (self.winfo_width()  - w) // 2
        y = self.winfo_rooty() +  self.winfo_height() - h - 32
        self._toast_win.geometry(f"+{x}+{y}")
        self.after(ms, lambda: self._toast_win.destroy()
                   if self._toast_win.winfo_exists() else None)

    # ── History / profiles ────────────────────────────────────────────────────

    def _add_history(self):
        s = self._get_state()
        self._history.insert(0, {"url": s["url"], "state": s,
                                  "time": datetime.now().strftime("%Y-%m-%d %H:%M")})
        self._history = self._history[:20]
        self._cfg["history"] = self._history
        save_cfg(self._cfg)
        self._refresh_history()

    def _clear_history(self):
        self._history = []
        self._cfg["history"] = []
        save_cfg(self._cfg)
        self._refresh_history()

    def _save_profile(self):
        dlg = ProfileDialog(self)
        self.wait_window(dlg)
        if not dlg.result: return
        name = dlg.result
        s    = self._get_state()
        idx  = next((i for i, p in enumerate(self._profiles) if p["name"] == name), -1)
        entry = {"name": name, "state": s,
                 "created": datetime.now().strftime("%Y-%m-%d %H:%M")}
        if idx >= 0: self._profiles[idx] = entry
        else:        self._profiles.insert(0, entry)
        self._cfg["profiles"] = self._profiles
        save_cfg(self._cfg)
        self._refresh_profiles()
        self._toast(f"프로필 '{name}' 저장됨", "ok")

    def _del_profile(self, idx: int):
        self._profiles.pop(idx)
        self._cfg["profiles"] = self._profiles
        save_cfg(self._cfg)
        self._refresh_profiles()

    # ── Settings helpers ──────────────────────────────────────────────────────

    def _browse(self):
        d = filedialog.askdirectory()
        if d: self._saveto_var.set(d)

    def _toggle_key(self):
        cur = self._key_entry.cget("show")
        self._key_entry.configure(show="" if cur else "●")

    def _save_key(self):
        self._cfg["api_key"] = self._apikey_var.get().strip()
        save_cfg(self._cfg)
        self._toast("API 키 저장됨", "ok")

    def _update_runner_txt(self):
        lines = []
        for t in ("uvx", "pipx", "itch-dl"):
            p = shutil.which(t)
            lines.append(f"{'✓' if p else '✗'}  {t:<12}{p or '찾을 수 없음'}")
        lines.append(f"Python {sys.version.split()[0]}  ·  {platform.system()}")
        self._runner_box.configure(state="normal")
        self._runner_box.delete("0.0", "end")
        self._runner_box.insert("0.0", "\n".join(lines))
        self._runner_box.configure(state="disabled")

    def _install_uv(self):
        def worker():
            self._log_add("[GUI] uv 설치 중...\n", "info")
            self._show_page("download")
            cmd = ('powershell -c "irm https://astral.sh/uv/install.ps1 | iex"'
                   if platform.system() == "Windows"
                   else "curl -LsSf https://astral.sh/uv/install.sh | sh")
            res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
            if res.returncode == 0:
                self._runner = find_runner()
                self._log_add("[GUI] uv 설치 완료! 터미널을 재시작하세요.\n", "ok")
                self.after(0, self._update_runner_txt)
                self.after(500, self._patch_async)
            else:
                self._log_add(f"[GUI] 설치 실패: {res.stderr}\n", "err")
        threading.Thread(target=worker, daemon=True).start()

    def _patch_async(self):
        def worker():
            try:
                import importlib.util
                if importlib.util.find_spec("itch_dl") is None:
                    self._log_add("[GUI] itch-dl pip 설치 중...\n", "info")
                    subprocess.run([sys.executable, "-m", "pip", "install",
                                    "itch-dl", "--quiet"],
                                   check=True, capture_output=True)
                    self._log_add("[GUI] itch-dl 설치 완료.\n", "ok")
            except Exception as e:
                self._log_add(f"[GUI] itch-dl 자동 설치 실패: {e}\n", "warn")

            results = patch_itchdl()
            already = all("이미 패치됨" in r for r in results)
            all_ok  = all("패치 완료" in r or "이미 패치됨" in r for r in results)
            if all_ok and not already:
                self._log_add("[GUI] 비밀번호 패치 적용 완료.\n", "ok")
            elif not all_ok:
                for r in results:
                    if "패치 완료" not in r and "이미 패치됨" not in r:
                        self._log_add(f"[GUI] 패치 경고: {r}\n", "warn")

            new_runner = find_runner()
            if new_runner:
                self._runner = new_runner
                self.after(0, self._update_cmd)
                self.after(0, self._update_runner_txt)

        threading.Thread(target=worker, daemon=True).start()


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = App()
    app.mainloop()
