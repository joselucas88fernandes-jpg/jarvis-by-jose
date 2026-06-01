from __future__ import annotations

import json
import math
import os
import platform
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil

from ui.tabs.main_tab import HudCanvas
from ui.tabs.projects_tab import ProjectsTab
from ui.tabs.memory_tab import MemoryTab
from ui.tabs.logs_tab import LogsTab
from ui.tabs.settings_tab import SettingsTab
from ui.tabs.plugins_tab import PluginsTab
from ui.chat_history_panel import ChatHistoryPanel
from ui.tabs.autogpt_controls import AutoGPTControls
from core.chat_manager import ChatManager
from core.tool_registry import ToolRegistry

from PyQt6.QtCore import (
    QEasingCurve, QMimeData, QObject, QPointF, QRectF, QSize, Qt,
    QTimer, QUrl, pyqtSignal, QPropertyAnimation, QRect
)
from PyQt6.QtGui import (
    QBrush, QColor, QDragEnterEvent, QDropEvent, QFont, QFontDatabase,
    QKeySequence, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
    QRadialGradient, QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QPushButton, QScrollArea, QSizePolicy, QTextEdit,
    QVBoxLayout, QWidget, QProgressBar, QStackedWidget
)

def _base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent

BASE_DIR   = _base_dir()
CONFIG_DIR = BASE_DIR / "config"
API_FILE   = CONFIG_DIR / "api_keys.json"

_DEFAULT_W, _DEFAULT_H = 980, 700
_MIN_W,     _MIN_H     = 820, 580
_LEFT_W  = 148
_RIGHT_W = 340

_OS = platform.system()  # "Windows" | "Darwin" | "Linux"
_CREATION_FLAGS = 0x08000000 if _OS == "Windows" else 0

def _run_cmd(args, **kwargs):
    if _OS == "Windows":
        kwargs["creationflags"] = _CREATION_FLAGS
    return subprocess.run(args, **kwargs)



class C:
    BG        = "#00060a"
    PANEL     = "#010d14"
    PANEL2    = "#010f18"
    BORDER    = "#0d3347"
    BORDER_B  = "#1a5c7a"
    BORDER_A  = "#0f4060"
    PRI       = "#00d4ff"
    PRI_DIM   = "#007a99"
    PRI_GHO   = "#001f2e"
    ACC       = "#ff6b00"
    ACC2      = "#ffcc00"
    GREEN     = "#00ff88"
    GREEN_D   = "#00aa55"
    RED       = "#ff3355"
    MUTED_C   = "#ff3366"
    TEXT      = "#8ffcff"
    TEXT_DIM  = "#3a8a9a"
    TEXT_MED  = "#5ab8cc"
    WHITE     = "#d8f8ff"
    DARK      = "#000d14"
    BAR_BG    = "#011520"


def qcol(h: str, a: int = 255) -> QColor:
    c = QColor(h); c.setAlpha(a); return c

class _SysMetrics:
    def __init__(self):
        self.cpu  = 0.0
        self.mem  = 0.0
        self.net  = 0.0   
        self.gpu  = -1.0  
        self.tmp  = -1.0  
        self._lock = threading.Lock()
        self._last_net = psutil.net_io_counters()
        self._last_net_t = time.time()
        self._running = True
        t = threading.Thread(target=self._loop, daemon=True)
        t.start()

    def _loop(self):
        while self._running:
            try:
                self._update()
            except Exception:
                pass
            time.sleep(1.5)

    def _update(self):
        cpu = psutil.cpu_percent(interval=None)
        mem = psutil.virtual_memory().percent

        nc  = psutil.net_io_counters()
        now = time.time()
        dt  = now - self._last_net_t
        if dt > 0:
            sent = (nc.bytes_sent - self._last_net.bytes_sent) / dt
            recv = (nc.bytes_recv - self._last_net.bytes_recv) / dt
            net  = (sent + recv) / (1024 * 1024)
        else:
            net = 0.0
        self._last_net   = nc
        self._last_net_t = now

        gpu = self._get_gpu()

        tmp = self._get_temp()

        with self._lock:
            self.cpu = cpu
            self.mem = mem
            self.net = net
            self.gpu = gpu
            self.tmp = tmp

    def _get_gpu(self) -> float:
        # NVIDIA
        try:
            r = _run_cmd(
                ["nvidia-smi", "--query-gpu=utilization.gpu",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=2
            )
            if r.returncode == 0:
                vals = [float(v.strip()) for v in r.stdout.strip().split("\n") if v.strip()]
                if vals:
                    return sum(vals) / len(vals)
        except Exception:
            pass
        return -1.0

    def _get_temp(self) -> float:
        try:
            temps = psutil.sensors_temperatures()
            candidates = ["coretemp", "k10temp", "cpu_thermal", "acpitz",
                          "cpu-thermal", "zenpower", "it8688"]
            for name in candidates:
                if name in temps:
                    entries = temps[name]
                    if entries:
                        return entries[0].current
            for entries in temps.values():
                if entries:
                    return entries[0].current
        except Exception:
            pass
        return -1.0

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "cpu": self.cpu,
                "mem": self.mem,
                "net": self.net,
                "gpu": self.gpu,
                "tmp": self.tmp,
            }


_metrics = _SysMetrics()



class MetricBar(QWidget):

    def __init__(self, label: str, color: str = C.PRI, parent=None):
        super().__init__(parent)
        self._label = label
        self._color = color
        self._value = 0.0       # 0–100
        self._text  = "--"
        self.setFixedHeight(38)
        self.setMinimumWidth(80)

    def set_value(self, pct: float, text: str):
        self._value = max(0.0, min(100.0, pct))
        self._text  = text
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()

        p.setBrush(QBrush(qcol(C.PANEL2)))
        p.setPen(QPen(qcol(C.BORDER_A), 1))
        p.drawRoundedRect(QRectF(1, 1, W - 2, H - 2), 4, 4)

        bar_h   = 4
        bar_y   = H - bar_h - 5
        bar_w   = W - 12
        bar_x   = 6
        fill_w  = int(bar_w * self._value / 100)

        p.setBrush(QBrush(qcol(C.BAR_BG)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(bar_x, bar_y, bar_w, bar_h), 2, 2)

        if self._value > 85:
            bar_col = qcol(C.RED)
        elif self._value > 65:
            bar_col = qcol(C.ACC)
        else:
            bar_col = qcol(self._color)

        if fill_w > 0:
            p.setBrush(QBrush(bar_col))
            p.drawRoundedRect(QRectF(bar_x, bar_y, fill_w, bar_h), 2, 2)

        p.setFont(QFont("Courier New", 7, QFont.Weight.Bold))
        p.setPen(QPen(qcol(C.TEXT_DIM), 1))
        p.drawText(QRectF(8, 5, 50, 14), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._label)

        p.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        p.setPen(QPen(bar_col if self._text != "--" else qcol(C.TEXT_DIM), 1))
        p.drawText(QRectF(0, 4, W - 6, 16), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self._text)

class LogWidget(QTextEdit):
    _sig = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setFont(QFont("Courier New", 9))
        self.setStyleSheet(f"""
            QTextEdit {{
                background: {C.PANEL};
                color: {C.TEXT};
                border: 1px solid {C.BORDER};
                border-radius: 4px;
                padding: 6px;
                selection-background-color: {C.PRI_GHO};
            }}
            QScrollBar:vertical {{
                background: {C.BG};
                width: 8px;
                border: none;
            }}
            QScrollBar::handle:vertical {{
                background: {C.BORDER_B};
                border-radius: 4px;
                min-height: 20px;
            }}
        """)
        self._queue: list[str] = []
        self._typing  = False
        self._text    = ""
        self._pos     = 0
        self._tag     = "sys"
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._step)
        self._sig.connect(self._enqueue)

    def append_log(self, text: str):
        self._sig.emit(text)

    def _enqueue(self, text: str):
        self._queue.append(text)
        if not self._typing:
            self._next()

    def _next(self):
        if not self._queue:
            self._typing = False
            return
        self._typing = True
        self._text   = self._queue.pop(0)
        self._pos    = 0
        tl = self._text.lower()
        if   tl.startswith("you:"):    self._tag = "you"
        elif tl.startswith("jarvis:"): self._tag = "ai"
        elif tl.startswith("file:"):   self._tag = "file"
        elif "err" in tl:              self._tag = "err"
        else:                          self._tag = "sys"
        self._tmr.start(6)

    def _step(self):
        if self._pos < len(self._text):
            ch  = self._text[self._pos]
            cur = self.textCursor()
            fmt = cur.charFormat()
            col = {
                "you":  qcol(C.WHITE),
                "ai":   qcol(C.PRI),
                "err":  qcol(C.RED),
                "file": qcol(C.GREEN),
                "sys":  qcol(C.ACC2),
            }.get(self._tag, qcol(C.TEXT))
            fmt.setForeground(QBrush(col))
            cur.movePosition(cur.MoveOperation.End)
            cur.insertText(ch, fmt)
            self.setTextCursor(cur)
            self.ensureCursorVisible()
            self._pos += 1
        else:
            self._tmr.stop()
            cur = self.textCursor()
            cur.movePosition(cur.MoveOperation.End)
            cur.insertText("\n")
            self.setTextCursor(cur)
            self.ensureCursorVisible()
            QTimer.singleShot(20, self._next)

_FILE_ICONS = {
    "image":   ("🖼", "#00d4ff"), "video":   ("🎬", "#ff6b00"),
    "audio":   ("🎵", "#cc44ff"), "pdf":     ("📄", "#ff4444"),
    "word":    ("📝", "#4488ff"), "excel":   ("📊", "#44bb44"),
    "code":    ("💻", "#ffcc00"), "archive": ("📦", "#ff8844"),
    "pptx":    ("📊", "#ff6622"), "text":    ("📃", "#aaaaaa"),
    "data":    ("🔧", "#88ddff"), "unknown": ("📎", "#888888"),
}

def _file_category(path: Path) -> str:
    ext = path.suffix.lower().lstrip(".")
    if ext in ["jpg","jpeg","png","gif"]: return "image"
    if ext in ["py","js","cpp"]: return "code"
    return "unknown"

def _fmt_size(size: int) -> str:
    if   size < 1024:    return f"{size} B"
    elif size < 1024**2: return f"{size/1024:.1f} KB"
    else:                return f"{size/1024**2:.1f} MB"


class FileDropZone(QWidget):
    file_selected = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setFixedHeight(100)
        self._current_file: str | None = None
        self._canvas = _DropCanvas(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._canvas)

    def dragEnterEvent(self, e: QDragEnterEvent):
        if e.mimeData().hasUrls(): e.acceptProposedAction()

    def dropEvent(self, e: QDropEvent):
        urls = e.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            self._current_file = path
            self.file_selected.emit(path)
            self._canvas.update()

    def current_file(self) -> str | None:
        return self._current_file


class _DropCanvas(QWidget):
    def __init__(self, zone: FileDropZone):
        super().__init__(zone)
        self._z = zone

    def paintEvent(self, _):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QBrush(qcol(C.PANEL))); p.setPen(QPen(qcol(C.BORDER), 1, Qt.PenStyle.DashLine))
        p.drawRoundedRect(self.rect().adjusted(2, 2, -2, -2), 6, 6)
        txt = "Drop file here" if not self._z._current_file else Path(self._z._current_file).name
        p.setPen(QPen(qcol(C.PRI_DIM)))
        p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, txt)


class SetupOverlay(QWidget):
    done = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"background: rgba(0, 6, 10, 245); border: 1px solid {C.BORDER_B};")
        layout = QVBoxLayout(self)
        self.key_in = QLineEdit(); self.key_in.setPlaceholderText("GEMINI API KEY"); layout.addWidget(self.key_in)
        btn = QPushButton("INITIALISE SYSTEMS"); btn.clicked.connect(lambda: self.done.emit(self.key_in.text(), "win")); layout.addWidget(btn)

SIDEBAR_W = 72

TAB_DEFS = [
    ("main",     "⬡",  "MAIN"),
    ("projects", "▦",  "PROJ"),
    ("memory",   "◎",  "MEM"),
    ("plugins",  "🔌", "PLUG"),
    ("logs",     "≡",  "LOGS"),
    ("settings", "⚙",  "CFG"),
]


class _SidebarBtn(QWidget):
    clicked = pyqtSignal(str)

    def __init__(self, tab_id: str, icon: str, label: str, parent=None):
        super().__init__(parent)
        self._tab_id  = tab_id
        self._icon    = icon
        self._label   = label
        self._active  = False
        self.setFixedSize(SIDEBAR_W, 60)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_active(self, active: bool):
        self._active = active
        self.update()

    def mousePressEvent(self, _):
        self.clicked.emit(self._tab_id)

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), qcol(C.PRI_GHO if self._active else C.DARK))
        p.setPen(QPen(qcol(C.PRI if self._active else C.TEXT_DIM)))
        p.setFont(QFont("Courier New", 16))
        p.drawText(QRectF(0, 4, SIDEBAR_W, 32), Qt.AlignmentFlag.AlignCenter, self._icon)
        p.setFont(QFont("Courier New", 6, QFont.Weight.Bold))
        p.drawText(QRectF(0, 36, SIDEBAR_W, 18), Qt.AlignmentFlag.AlignCenter, self._label)


class MainWindow(QMainWindow):
    _log_sig   = pyqtSignal(str)
    _state_sig = pyqtSignal(str)

    def __init__(self, face_path: str):
        super().__init__()
        self.resize(_DEFAULT_W, _DEFAULT_H)
        self.on_text_command  = None
        self._muted           = False
        self._ready = API_FILE.exists()

        central = QWidget(); central.setStyleSheet(f"background: {C.BG};"); self.setCentralWidget(central)
        root = QVBoxLayout(central); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)
        
        # Header
        header = QWidget(); header.setFixedHeight(54); header.setStyleSheet(f"background: {C.DARK}; border-bottom: 1px solid {C.BORDER_B};")
        h_lay = QHBoxLayout(header); self._hist_btn = QPushButton("↺"); h_lay.addWidget(self._hist_btn)
        title = QLabel("J.A.R.V.I.S"); title.setFont(QFont("Courier New", 18, QFont.Weight.Bold)); h_lay.addWidget(title, 0, Qt.AlignmentFlag.AlignCenter)
        root.addWidget(header)

        # Body
        body = QHBoxLayout(); root.addLayout(body, 1)
        body.addWidget(self._build_sidebar())

        self._stack = QStackedWidget(); body.addWidget(self._stack, 1)
        
        # Build Tabs
        self._page_main = self._build_main_page(face_path); self._stack.addWidget(self._page_main)
        self._stack.addWidget(ProjectsTab()); self._stack.addWidget(MemoryTab())
        self._plugins_placeholder = QWidget(); self._stack.addWidget(self._plugins_placeholder)
        self._logs_tab = LogsTab(); self._stack.addWidget(self._logs_tab); self._log_sig.connect(self._logs_tab.append)
        self._stack.addWidget(SettingsTab())

        # History
        self._chat_manager = ChatManager()
        self._history_panel = ChatHistoryPanel(self._chat_manager); self._history_panel.setParent(self); self._history_panel.setVisible(False)
        self._hist_btn.clicked.connect(self._toggle_history)
        self._history_panel.close_btn.clicked.connect(self._toggle_history)

        # Footer
        footer = QWidget(); footer.setFixedHeight(22); footer.setStyleSheet(f"background: {C.DARK};"); root.addWidget(footer)

        self._clock_tmr = QTimer(); self._clock_tmr.timeout.connect(lambda: self._clock_lbl.setText(time.strftime("%H:%M:%S")))
        self._clock_lbl = QLabel("00:00:00"); h_lay.addWidget(self._clock_lbl) # Attach to header

        self._metric_tmr = QTimer(); self._metric_tmr.timeout.connect(self._update_metrics); self._metric_tmr.start(2000)
        self._state_sig.connect(self._apply_state)
        
        self._switch_tab("main")
        if not self._ready: self._show_setup()

    def set_tool_registry(self, registry: ToolRegistry):
        self._plugins_tab = PluginsTab(registry)
        self._stack.removeWidget(self._plugins_placeholder)
        self._stack.insertWidget(3, self._plugins_tab)

    def _build_sidebar(self) -> QWidget:
        w = QWidget(); w.setFixedWidth(SIDEBAR_W); w.setStyleSheet(f"background: {C.DARK};"); lay = QVBoxLayout(w)
        self._sidebar_btns = {}
        for tab_id, icon, label in TAB_DEFS:
            btn = _SidebarBtn(tab_id, icon, label); btn.clicked.connect(self._switch_tab); lay.addWidget(btn); self._sidebar_btns[tab_id] = btn
        lay.addStretch(); return w

    def _switch_tab(self, tid):
        for k, b in self._sidebar_btns.items(): b.set_active(k == tid)
        self._stack.setCurrentIndex([t[0] for t in TAB_DEFS].index(tid))

    def _build_main_page(self, face_path: str) -> QWidget:
        page = QWidget(); h_lay = QHBoxLayout(page); h_lay.setContentsMargins(0,0,0,0)
        h_lay.addWidget(self._build_left_panel())
        self.hud = HudCanvas(face_path); h_lay.addWidget(self.hud, 5)
        h_lay.addWidget(self._build_right_panel())
        return page

    def _build_left_panel(self) -> QWidget:
        w = QWidget(); w.setFixedWidth(_LEFT_W); w.setStyleSheet(f"background: {C.DARK};"); lay = QVBoxLayout(w)
        self._bar_cpu = MetricBar("CPU", C.PRI); self._bar_mem = MetricBar("MEM", C.ACC2)
        self._bar_net = MetricBar("NET", C.GREEN); self._bar_gpu = MetricBar("GPU", C.ACC)
        for bar in [self._bar_cpu, self._bar_mem, self._bar_net, self._bar_gpu]: lay.addWidget(bar)
        lay.addStretch(); return w

    def _build_right_panel(self) -> QWidget:
        w = QWidget(); w.setFixedWidth(_RIGHT_W); w.setStyleSheet(f"background: {C.DARK};"); lay = QVBoxLayout(w)
        self._log = LogWidget(); lay.addWidget(self._log, 1)
        self.autogpt = AutoGPTControls(); lay.addWidget(self.autogpt)
        self._drop_zone = FileDropZone(); lay.addWidget(self._drop_zone)
        row = QHBoxLayout(); self._input = QLineEdit(); self._input.returnPressed.connect(self._send); row.addWidget(self._input)
        send = QPushButton("▸"); send.clicked.connect(self._send); row.addWidget(send); lay.addLayout(row)
        self._mute_btn = QPushButton("🎙  MICROPHONE ACTIVE"); self._mute_btn.clicked.connect(self._toggle_mute); lay.addWidget(self._mute_btn)
        return w

    def _toggle_history(self):
        if not self._history_panel.isVisible():
            self._history_panel.refresh(); self._history_panel.show(); self._update_history_geometry(); self._anim_history(True)
        else: self._anim_history(False)

    def _update_history_geometry(self):
        w = 260; h = self.height() - 76; self._history_panel.setGeometry(self.width() - w, 54, w, h)

    def _anim_history(self, opening: bool):
        w = 260; start = self.width() if opening else self.width() - w; end = self.width() - w if opening else self.width()
        self.anim = QPropertyAnimation(self._history_panel, b"geometry"); self.anim.setDuration(300)
        self.anim.setStartValue(QRect(start, 54, w, self._history_panel.height())); self.anim.setEndValue(QRect(end, 54, w, self._history_panel.height()))
        if not opening: self.anim.finished.connect(self._history_panel.hide)
        self.anim.start()

    def _update_metrics(self):
        snap = _metrics.snapshot(); self._bar_cpu.set_value(snap["cpu"], f"{snap['cpu']:.0f}%"); self._bar_mem.set_value(snap["mem"], f"{snap['mem']:.0f}%")
    def _apply_state(self, s): self.hud.state = s; self.hud.speaking = (s == "SPEAKING")
    def _toggle_mute(self): self._muted = not self._muted; self.hud.muted = self._muted
    def _send(self):
        t = self._input.text().strip(); self._input.clear()
        if t and self.on_text_command: threading.Thread(target=self.on_text_command, args=(t,), daemon=True).start()
    def _check_config(self) -> bool: return API_FILE.exists()
    def _show_setup(self): self._overlay = SetupOverlay(self); self._overlay.setGeometry(100, 100, 400, 300); self._overlay.show()
    def wait_for_api_key(self):
        while not self._ready: time.sleep(0.5); self._ready = API_FILE.exists()

class JarvisUI:
    def __init__(self, face_path: str):
        self._app = QApplication.instance() or QApplication(sys.argv); self._win = MainWindow(face_path); self._win.show()
    @property
    def on_text_command(self): return self._win.on_text_command
    @on_text_command.setter
    def on_text_command(self, cb): self._win.on_text_command = cb
    @property
    def muted(self): return self._win._muted
    @property
    def current_file(self): return self._win._drop_zone.current_file()
    def set_state(self, s): self._win._state_sig.emit(s)
    def write_log(self, t): self._win._log_sig.emit(t)
    def wait_for_api_key(self): self._win.wait_for_api_key()
