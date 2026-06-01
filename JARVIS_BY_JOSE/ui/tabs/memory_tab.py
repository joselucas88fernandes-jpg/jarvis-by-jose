import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QLabel, QVBoxLayout, QWidget, QHBoxLayout

from ui.colors import C, qcol
from memory.local_vectordb import get_all_memories, delete_memory, update_memory

THEME_COLORS: dict[str, str] = {
    "technical": "#00d4ff", # Neon Cyan
    "personal":  "#00ff88", # Soft Emerald Green
    "projects":  "#ff6b00", # Amber/Tactical Orange
    "system":    "#ff3355", # Crimson Red
    "core":      "#ffffff", # JARVIS Core
}

NODE_RADIUS = 10
CORE_RADIUS = 18
REPULSION = 6000.0
ATTRACTION = 0.015
DAMPING = 0.85
TICK_MS = 30

class _Node:
    def __init__(self, memory: dict, x: float, y: float, is_core: bool = False):
        self.id = memory.get("id", "core")
        self.text = memory.get("text", "J.A.R.V.I.S.")
        self.theme = memory.get("theme", "core")
        self.access_count = memory.get("access_count", 1)
        self.is_core = is_core
        self.x = x
        self.y = y
        self.vx = random.uniform(-0.5, 0.5)
        self.vy = random.uniform(-0.5, 0.5)
        self.color = THEME_COLORS.get(self.theme, "#aaaaaa")

class MemoryGraphCanvas(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"background: {C.BG};")
        self._nodes: list[_Node] = []
        self._core_node = _Node({"text": "CORE", "theme": "core"}, 400, 300, is_core=True)
        self._nodes.append(self._core_node)
        
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(TICK_MS)
        
        self._refresh_timer = QTimer(self)
        self._refresh_timer.timeout.connect(self.reload)
        self._refresh_timer.start(4000)
        self.reload()

    def reload(self):
        memories = get_all_memories()
        existing_ids = {n.id for n in self._nodes if not n.is_core}
        new_ids = {m["id"] for m in memories}

        # Update existing
        for node in self._nodes:
            if node.is_core: continue
            for m in memories:
                if m["id"] == node.id:
                    node.access_count = m["access_count"]
                    node.text = m["text"]

        # Add new
        cx, cy = self.width() / 2 or 400, self.height() / 2 or 300
        self._core_node.x, self._core_node.y = cx, cy
        
        for m in memories:
            if m["id"] not in existing_ids:
                x = cx + random.uniform(-150, 150)
                y = cy + random.uniform(-100, 100)
                self._nodes.append(_Node(m, x, y))

        # Remove deleted
        self._nodes = [n for n in self._nodes if n.is_core or n.id in new_ids]

    def _tick(self):
        W, H = max(self.width(), 100), max(self.height(), 100)
        cx, cy = W / 2, H / 2
        self._core_node.x, self._core_node.y = cx, cy
        
        nodes = self._nodes
        count = len(nodes)
        
        for i in range(count):
            a = nodes[i]
            if a.is_core: continue
            
            fx, fy = 0.0, 0.0
            
            # 1. Repulsion from other nodes
            for j in range(count):
                if i == j: continue
                b = nodes[j]
                dx, dy = a.x - b.x, a.y - b.y
                dist_sq = dx*dx + dy*dy + 0.01
                force = REPULSION / dist_sq
                dist = math.sqrt(dist_sq)
                fx += (dx / dist) * force
                fy += (dy / dist) * force

            # 2. Attraction to Core
            dx, dy = self._core_node.x - a.x, self._core_node.y - a.y
            dist = math.sqrt(dx*dx + dy*dy) + 0.01
            fx += dx * ATTRACTION * dist
            fy += dy * ATTRACTION * dist

            # 3. Apply physics
            a.vx = (a.vx + fx * 0.001) * DAMPING
            a.vy = (a.vy + fy * 0.001) * DAMPING
            a.x = max(20, min(W - 20, a.x + a.vx))
            a.y = max(20, min(H - 20, a.y + a.vy))

        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), qcol(C.BG))

        W, H = self.width(), self.height()
        
        # Grid points
        p.setPen(QPen(qcol(C.PRI_GHO), 1))
        for x in range(0, W, 50):
            for y in range(0, H, 50):
                p.drawPoint(x, y)

        # Draw links to core
        for node in self._nodes:
            if node.is_core: continue
            
            # Thickness based on access_count
            thickness = 0.5 + min(5.0, node.access_count * 0.4)
            col = QColor(node.color)
            col.setAlpha(80 + min(120, node.access_count * 15))
            
            p.setPen(QPen(col, thickness))
            p.drawLine(QPointF(node.x, node.y), QPointF(self._core_node.x, self._core_node.y))

        # Draw nodes
        for node in self._nodes:
            col = QColor(node.color)
            rad = CORE_RADIUS if node.is_core else NODE_RADIUS
            
            # Glow
            for ring in range(3, 0, -1):
                glow = QColor(col)
                glow.setAlpha(int(40 * (ring / 3)))
                p.setBrush(QBrush(glow))
                p.setPen(Qt.PenStyle.NoPen)
                r = rad + ring * 4
                p.drawEllipse(QPointF(node.x, node.y), r, r)

            p.setBrush(QBrush(col))
            p.setPen(QPen(col.lighter(150), 1))
            p.drawEllipse(QPointF(node.x, node.y), rad, rad)

            if node.is_core:
                p.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
                p.setPen(QPen(qcol(C.BG), 1))
                p.drawText(QRectF(node.x - 30, node.y - 10, 60, 20), Qt.AlignmentFlag.AlignCenter, "CORE")
            else:
                p.setFont(QFont("Courier New", 6))
                label = node.text if len(node.text) <= 20 else node.text[:17] + "..."
                p.setPen(QPen(qcol(C.TEXT_MED), 1))
                p.drawText(QRectF(node.x - 50, node.y + rad + 4, 100, 14), Qt.AlignmentFlag.AlignCenter, label)

class MemoryTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"background: {C.BG};")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header.setFixedHeight(44)
        header.setStyleSheet(f"background: {C.DARK}; border-bottom: 1px solid {C.BORDER};")
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(16, 0, 16, 0)

        title = QLabel("◈  SEMANTIC MEMORY NETWORK")
        title.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        h_lay.addWidget(title)
        h_lay.addStretch()

        legend = [
            ("Technical", THEME_COLORS["technical"]),
            ("Personal", THEME_COLORS["personal"]),
            ("Projects", THEME_COLORS["projects"]),
            ("System", THEME_COLORS["system"]),
        ]
        for name, color in legend:
            lbl = QLabel(f"● {name}")
            lbl.setFont(QFont("Courier New", 7))
            lbl.setStyleSheet(f"color: {color}; margin-left: 10px;")
            h_lay.addWidget(lbl)

        layout.addWidget(header)
        self._canvas = MemoryGraphCanvas()
        layout.addWidget(self._canvas, stretch=1)
