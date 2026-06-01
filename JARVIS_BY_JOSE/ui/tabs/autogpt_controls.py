from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QPushButton, QSpinBox, QCheckBox, QFrame
)
from PyQt6.QtGui import QFont
from ui.colors import C, qcol

class AutoGPTControls(QFrame):
    start_requested = pyqtSignal(str, int, bool)
    stop_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("AutoGPTControls")
        self.setStyleSheet(f"""
            #AutoGPTControls {{
                background: {C.PANEL2};
                border: 1px solid {C.BORDER_A};
                border-radius: 6px;
                padding: 10px;
            }}
        """)
        self.is_running = False
        
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        
        title = QLabel("◈ AUTONOMOUS EXECUTION")
        title.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C.ACC2};")
        layout.addWidget(title)
        
        # Cycle limit
        limit_lay = QHBoxLayout()
        limit_lay.addWidget(QLabel("Max Cycles:"))
        self.limit_spin = QSpinBox()
        self.limit_spin.setRange(1, 100)
        self.limit_spin.setValue(10)
        self.limit_spin.setStyleSheet(f"background: {C.DARK}; color: {C.WHITE}; border: 1px solid {C.BORDER};")
        limit_lay.addWidget(self.limit_spin)
        layout.addLayout(limit_lay)
        
        # Until complete
        self.until_complete_chk = QCheckBox("Until Task Completion")
        self.until_complete_chk.setFont(QFont("Courier New", 7))
        self.until_complete_chk.setStyleSheet(f"color: {C.TEXT_MED};")
        layout.addWidget(self.until_complete_chk)
        
        # Trigger
        self.trigger_btn = QPushButton("🚀 START AUTONOMOUS LOOP")
        self.trigger_btn.setFixedHeight(35)
        self.trigger_btn.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        self.trigger_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._style_btn()
        self.trigger_btn.clicked.connect(self._on_trigger)
        layout.addWidget(self.trigger_btn)

    def _style_btn(self):
        if not self.is_running:
            self.trigger_btn.setText("🚀 START AUTONOMOUS LOOP")
            self.trigger_btn.setStyleSheet(f"""
                QPushButton {{ background: {C.PRI_GHO}; color: {C.PRI}; border: 1px solid {C.PRI_DIM}; border-radius: 4px; }}
                QPushButton:hover {{ background: {C.BORDER_A}; border-color: {C.PRI}; }}
            """)
        else:
            self.trigger_btn.setText("🛑 STOP EXECUTION")
            self.trigger_btn.setStyleSheet(f"""
                QPushButton {{ background: #2a0005; color: {C.RED}; border: 1px solid {C.RED}; border-radius: 4px; }}
                QPushButton:hover {{ background: #4a000a; }}
            """)

    def _on_trigger(self):
        if not self.is_running:
            # We assume the last message in input or a generic prompt
            self.start_requested.emit("", self.limit_spin.value(), self.until_complete_chk.isChecked())
        else:
            self.stop_requested.emit()

    def set_running(self, running: bool):
        self.is_running = running
        self._style_btn()
