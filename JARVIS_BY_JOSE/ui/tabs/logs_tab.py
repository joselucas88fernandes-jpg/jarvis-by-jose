import os
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel, QTextEdit, QPushButton, QHBoxLayout
from PyQt6.QtCore import QTimer
from ui.colors import C, qcol

class LogsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.log_path = os.path.abspath("./autogpt_audit.log")
        self.init_ui()
        
        # Timer para atualizar os logs automaticamente a cada 2 segundos
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll_logs)
        self.timer.start(2000)

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(10)

        # Cabeçalho dos Logs
        header_layout = QHBoxLayout()
        title_label = QLabel("SYSTEM AUDIT & LOG MONITORING")
        title_label.setStyleSheet(f"color: {C.ALERT_RED}; font-weight: bold; font-size: 14px;")
        header_layout.addWidget(title_label)
        
        # Botão de Limpar Console de Log
        clear_btn = QPushButton("Limpar Logs")
        clear_btn.setFixedWidth(100)
        clear_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {C.BG_PANEL};
                color: {C.TEXT_MUTED};
                border: 1px solid {C.BORDER};
                border-radius: 4px;
                padding: 5px;
            }}
            QPushButton:hover {{
                border-color: {C.ALERT_RED};
                color: {C.ALERT_RED};
            }}
        """)
        clear_btn.clicked.connect(self.clear_logs)
        header_layout.addWidget(clear_btn)
        layout.addLayout(header_layout)

        # Console Display
        self.log_display = QTextEdit()
        self.log_display.setReadOnly(True)
        self.log_display.setPlaceholderText("Aguardando novas ações autônomas para registrar auditoria...")
        self.log_display.setStyleSheet(f"""
            QTextEdit {{
                background-color: {C.BG_DARK};
                border: 1px solid {C.BORDER};
                color: #00FF66; /* Cor classica de terminal verde Matrix corrigida */
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 12px;
                border-radius: 5px;
                padding: 10px;
            }}
        """)
        layout.addWidget(self.log_display)
        self.poll_logs()

    def append(self, text: str):
        """
        Ponto de conexão para o sinal _log_sig do core (ui_main.py, linha 474).
        Adiciona o evento dinâmico diretamente na interface e move o scroll.
        """
        self.log_display.append(text)
        # Garante foco visual na linha de execução mais nova
        self.log_display.verticalScrollBar().setValue(self.log_display.verticalScrollBar().maximum())

    def poll_logs(self):
        if os.path.exists(self.log_path):
            try:
                with open(self.log_path, "r", encoding="utf-8") as f:
                    # Lê as últimas linhas para evitar gargalo de memória na UI
                    lines = f.readlines()
                    last_lines = "".join(lines[-100:])
                    self.log_display.setPlainText(last_lines)
                    # Auto-scroll para a última linha
                    self.log_display.verticalScrollBar().setValue(self.log_display.verticalScrollBar().maximum())
            except Exception:
                pass

    def clear_logs(self):
        if os.path.exists(self.log_path):
            try:
                with open(self.log_path, "w", encoding="utf-8") as f:
                    f.write("")
                self.log_display.clear()
            except Exception:
                pass