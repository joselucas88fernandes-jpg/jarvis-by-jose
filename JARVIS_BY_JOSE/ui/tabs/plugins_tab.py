from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QPushButton, QScrollArea, QFrame, QCheckBox
)
from PyQt6.QtGui import QFont
from ui.colors import C, qcol
from core.tool_registry import ToolRegistry

class PluginItem(QFrame):
    toggled = pyqtSignal(str, bool)

    def __init__(self, name, description, enabled, parent=None):
        super().__init__(parent)
        self.tool_name = name
        self.setFixedHeight(60)
        self.setStyleSheet(f"""
            QFrame {{
                background: {C.PANEL2};
                border: 1px solid {C.BORDER_A};
                border-radius: 6px;
                margin: 2px;
            }}
            QFrame:hover {{ border-color: {C.PRI}; }}
        """)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(15, 5, 15, 5)
        
        info_lay = QVBoxLayout()
        name_lbl = QLabel(name.replace("_", " ").title())
        name_lbl.setFont(QFont("Courier New", 10, QFont.Weight.Bold))
        name_lbl.setStyleSheet(f"color: {C.PRI};")
        info_lay.addWidget(name_lbl)
        
        desc_lbl = QLabel(description if len(description) < 60 else description[:57] + "...")
        desc_lbl.setFont(QFont("Courier New", 7))
        desc_lbl.setStyleSheet(f"color: {C.TEXT_DIM};")
        info_lay.addWidget(desc_lbl)
        layout.addLayout(info_lay, stretch=1)
        
        self.switch = QCheckBox()
        self.switch.setChecked(enabled)
        self.switch.setCursor(Qt.CursorShape.PointingHandCursor)
        self.switch.setFixedWidth(50)
        self.switch.setStyleSheet(f"""
            QCheckBox::indicator {{ width: 40px; height: 20px; }}
            QCheckBox::indicator:unchecked {{ background: {C.DARK}; border: 1px solid {C.BORDER}; border-radius: 10px; }}
            QCheckBox::indicator:checked {{ background: {C.GREEN}; border: 1px solid {C.GREEN_D}; border-radius: 10px; }}
        """)
        self.switch.toggled.connect(lambda b: self.toggled.emit(self.tool_name, b))
        layout.addWidget(self.switch)

class PluginsTab(QWidget):
    def __init__(self, registry: ToolRegistry, parent=None):
        super().__init__(parent)
        self.registry = registry
        self.setStyleSheet(f"background: {C.BG};")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        header = QWidget()
        header.setFixedHeight(44)
        header.setStyleSheet(f"background: {C.DARK}; border-bottom: 1px solid {C.BORDER};")
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(16, 0, 16, 0)
        
        title = QLabel("◈ PLUGIN ECOSYSTEM")
        title.setFont(QFont("Courier New", 9, QFont.Weight.Bold))
        title.setStyleSheet(f"color: {C.PRI};")
        h_lay.addWidget(title)
        h_lay.addStretch()
        
        refresh_btn = QPushButton("↻ Rescan")
        refresh_btn.setFixedSize(80, 24)
        refresh_btn.setFont(QFont("Courier New", 7))
        refresh_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        refresh_btn.setStyleSheet(f"background: {C.PANEL}; color: {C.TEXT_MED}; border: 1px solid {C.BORDER}; border-radius: 3px;")
        refresh_btn.clicked.connect(self.refresh)
        h_lay.addWidget(refresh_btn)
        layout.addWidget(header)
        
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.container)
        self.list_layout.setContentsMargins(20, 20, 20, 20)
        self.list_layout.setSpacing(10)
        self.list_layout.addStretch()
        
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll)
        
        self.refresh()

    def refresh(self):
        # Scan filesystem
        self.registry.discover_plugins()
        
        # Clear UI
        for i in reversed(range(self.list_layout.count())):
            item = self.list_layout.itemAt(i)
            if item.widget():
                item.widget().deleteLater()
        
        # Repopulate
        for name, cfg in self.registry.config.items():
            if name == "save_memory": continue
            item = PluginItem(name, cfg["description"], cfg["enabled"])
            item.toggled.connect(self.registry.toggle_plugin)
            self.list_layout.insertWidget(self.list_layout.count() - 1, item)
