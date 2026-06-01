import os
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QListWidget, QTextEdit, QPushButton, QFileDialog
from PyQt6.QtCore import Qt
from ui.colors import C, qcol

class ProjectsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.workspace_path = os.path.abspath("./projects")
        if not os.path.exists(self.workspace_path):
            os.makedirs(self.workspace_path)
            
        self.init_ui()

    def init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        # Painel Esquerdo: Lista de Arquivos no Sandbox
        left_panel = QVBoxLayout()
        title_label = QLabel("WORKSPACE SANDBOX (./projects)")
        title_label.setStyleSheet(f"color: {C.ACCENT_CYAN}; font-weight: bold; font-size: 14px;")
        left_panel.addWidget(title_label)

        self.file_list = QListWidget()
        self.file_list.setStyleSheet(f"""
            QListWidget {{
                background-color: {C.BG_PANEL};
                border: 1px solid {C.BORDER};
                color: {C.TEXT_WHITE};
                border-radius: 5px;
                padding: 5px;
            }}
            QListWidget::item:selected {{
                background-color: {C.ACCENT_BLUE};
                color: white;
            }}
        """)
        self.file_list.itemClicked.connect(self.load_file)
        left_panel.addWidget(self.file_list)

        # Painel Direito: Editor de Código Integrado
        right_panel = QVBoxLayout()
        self.editor_label = QLabel("CODE EDITOR")
        self.editor_label.setStyleSheet(f"color: {C.ACCENT_BLUE}; font-weight: bold; font-size: 14px;")
        right_panel.addWidget(self.editor_label)

        self.code_editor = QTextEdit()
        self.code_editor.setPlaceholderText("# Selecione um arquivo para visualizar ou editar o código gerado pelo JARVIS...")
        self.code_editor.setStyleSheet(f"""
            QTextEdit {{
                background-color: {C.BG_DARK};
                border: 1px solid {C.BORDER};
                color: #A9B7C6;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 13px;
                border-radius: 5px;
                padding: 10px;
            }}
        """)
        right_panel.addWidget(self.code_editor)

        # Botão de Ação Rápida
        self.refresh_btn = QPushButton("Atualizar Workspace")
        self.refresh_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {C.BG_PANEL};
                color: {C.ACCENT_CYAN};
                border: 1px solid {C.ACCENT_CYAN};
                border-radius: 4px;
                padding: 8px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {C.ACCENT_CYAN};
                color: {C.BG_DARK};
            }}
        """)
        self.refresh_btn.clicked.connect(self.refresh_workspace)
        left_panel.addWidget(self.refresh_btn)

        # Montagem dos painéis (Proporção 1:2)
        left_widget = QWidget()
        left_widget.setLayout(left_panel)
        right_widget = QWidget()
        right_widget.setLayout(right_panel)

        layout.addWidget(left_widget, 1)
        layout.addWidget(right_widget, 2)
        
        self.refresh_workspace()

    def refresh_workspace(self):
        self.file_list.clear()
        if os.path.exists(self.workspace_path):
            files = [f for f in os.listdir(self.workspace_path) if os.path.isfile(os.path.join(self.workspace_path, f))]
            self.file_list.addItems(files)

    def load_file(self, item):
        file_name = item.text()
        full_path = os.path.join(self.workspace_path, file_name)
        self.editor_label.setText(f"EDITANDO: {file_name}")
        try:
            with open(full_path, "r", encoding="utf-8") as f:
                self.code_editor.setPlainText(f.read())
        except Exception as e:
            self.code_editor.setPlainText(f"Erro ao ler o arquivo: {str(e)}")