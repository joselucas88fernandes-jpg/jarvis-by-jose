from PyQt6.QtCore import Qt, pyqtSignal, QSize, QPropertyAnimation, QEasingCurve, QRect
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
    QPushButton, QScrollArea, QLineEdit, QFrame, QInputDialog
)
from PyQt6.QtGui import QFont, QColor
from ui.colors import C, qcol
from core.chat_manager import ChatManager

class ChatHistoryItem(QFrame):
    clicked = pyqtSignal(str)
    delete_requested = pyqtSignal(str)
    rename_requested = pyqtSignal(str, str)

    def __init__(self, chat_id, title, parent=None):
        super().__init__(parent)
        self.chat_id = chat_id
        self.setObjectName("HistoryItem")
        self.setFixedHeight(45)
        self.setStyleSheet(f"""
            #HistoryItem {{
                background: {C.PANEL2};
                border: 1px solid {C.BORDER_A};
                border-radius: 4px;
                margin: 2px;
            }}
            #HistoryItem:hover {{
                border: 1px solid {C.PRI};
                background: {C.PRI_GHO};
            }}
        """)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 2, 8, 2)
        
        self.title_lbl = QLabel(title)
        self.title_lbl.setFont(QFont("Courier New", 8, QFont.Weight.Bold))
        self.title_lbl.setStyleSheet(f"color: {C.TEXT};")
        layout.addWidget(self.title_lbl, stretch=1)
        
        self.edit_btn = QPushButton("✎")
        self.edit_btn.setFixedSize(24, 24)
        self.edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.edit_btn.setStyleSheet(f"color: {C.PRI_DIM}; background: transparent; border: none;")
        self.edit_btn.clicked.connect(self._on_edit)
        layout.addWidget(self.edit_btn)
        
        self.del_btn = QPushButton("✕")
        self.del_btn.setFixedSize(24, 24)
        self.del_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.del_btn.setStyleSheet(f"color: {C.RED}; background: transparent; border: none;")
        self.del_btn.clicked.connect(lambda: self.delete_requested.emit(self.chat_id))
        layout.addWidget(self.del_btn)

    def _on_edit(self):
        new_title, ok = QInputDialog.getText(self, "Rename Chat", "Enter new title:", text=self.title_lbl.text())
        if ok and new_title:
            self.rename_requested.emit(self.chat_id, new_title)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.chat_id)

class ChatHistoryPanel(QWidget):
    chat_selected = pyqtSignal(str)

    def __init__(self, chat_manager: ChatManager, parent=None):
        super().__init__(parent)
        self.chat_manager = chat_manager
        self.setFixedWidth(260)
        self.setStyleSheet(f"background: {C.DARK}; border-left: 1px solid {C.BORDER};")
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        header_lay = QHBoxLayout()
        header = QLabel("◈ CHAT HISTORY")
        header.setFont(QFont("Courier New", 10, QFont.Weight.Bold))
        header.setStyleSheet(f"color: {C.PRI};")
        header_lay.addWidget(header)
        
        self.close_btn = QPushButton("❯")
        self.close_btn.setFixedSize(24, 24)
        self.close_btn.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent; border: 1px solid {C.BORDER};")
        header_lay.addWidget(self.close_btn)
        layout.addLayout(header_lay)
        
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        self.container = QWidget()
        self.container.setStyleSheet("background: transparent;")
        self.list_layout = QVBoxLayout(self.container)
        self.list_layout.setContentsMargins(0, 0, 0, 0)
        self.list_layout.setSpacing(5)
        self.list_layout.addStretch()
        
        self.scroll.setWidget(self.container)
        layout.addWidget(self.scroll)
        
        self.refresh()

    def refresh(self):
        # Clear current list (except stretch)
        for i in reversed(range(self.list_layout.count())):
            item = self.list_layout.itemAt(i)
            if item.widget():
                item.widget().deleteLater()
        
        chats = self.chat_manager.list_chats()
        for c in chats:
            item = ChatHistoryItem(c["chat_id"], c["title"])
            item.clicked.connect(self.chat_selected)
            item.delete_requested.connect(self._handle_delete)
            item.rename_requested.connect(self._handle_rename)
            self.list_layout.insertWidget(0, item)

    def _handle_delete(self, chat_id):
        self.chat_manager.delete_chat(chat_id)
        self.refresh()

    def _handle_rename(self, chat_id, new_title):
        self.chat_manager.rename_chat(chat_id, new_title)
        self.refresh()
