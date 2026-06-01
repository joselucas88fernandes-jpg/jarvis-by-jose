import os
import json
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSlider, QFrame
from PyQt6.QtCore import Qt
from ui.colors import C

class SettingsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.config_path = os.path.abspath("./core/plugins_config.json")
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        # Título Central da Aba
        title_label = QLabel("CONGURAÇÕES DE SISTEMA & HARDWARE")
        title_label.setStyleSheet(f"color: {C.ACCENT_CYAN}; font-weight: bold; font-size: 16px; margin-bottom: 10px;")
        layout.addWidget(title_label)

        # --- SEÇÃO 1: API CORE ---
        api_frame = QFrame()
        api_layout = QVBoxLayout(api_frame)
        
        api_title = QLabel("NÚCLEO COGNITIVO (GEMINI API)")
        api_title.setStyleSheet(f"color: {C.ACCENT_BLUE}; font-weight: bold; font-size: 13px;")
        api_layout.addWidget(api_title)

        self.api_input = QLineEdit()
        self.api_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_input.setPlaceholderText("Insira sua GEMINI_API_KEY aqui...")
        
        # Tenta carregar chave existente da variável de ambiente por segurança
        current_key = os.environ.get("GEMINI_API_KEY", "")
        if current_key:
            self.api_input.setText(current_key)
            
        self.api_input.setStyleSheet(f"""
            QLineEdit {{
                background-color: {C.BG_PANEL};
                border: 1px solid {C.BORDER};
                color: {C.TEXT_WHITE};
                padding: 8px;
                border-radius: 4px;
            }}
        """)
        api_layout.addWidget(self.api_input)
        layout.addWidget(api_frame)

        # --- SEÇÃO 2: ENGENHARIA DE ÁUDIO (VAD) ---
        audio_frame = QFrame()
        audio_layout = QVBoxLayout(audio_frame)
        
        audio_title = QLabel("LIMIAR DE CAPTURA DE ÁUDIO (VAD GATE)")
        audio_title.setStyleSheet(f"color: {C.ACCENT_BLUE}; font-weight: bold; font-size: 13px;")
        audio_layout.addWidget(audio_title)

        slider_layout = QHBoxLayout()
        self.vad_slider = QSlider(Qt.Orientation.Horizontal)
        self.vad_slider.setMinimum(0)
        self.vad_slider.setMaximum(100)
        self.vad_slider.setValue(18)  # Padrão aproximado de ganho e noise gate
        
        self.slider_val = QLabel("18%")
        self.slider_val.setStyleSheet(f"color: {C.TEXT_WHITE}; font-weight: bold; min-width: 30px;")
        self.vad_slider.valueChanged.connect(lambda val: self.slider_val.setText(f"{val}%"))
        
        slider_layout.addWidget(self.vad_slider)
        slider_layout.addWidget(self.slider_val)
        audio_layout.addLayout(slider_layout)
        layout.addWidget(audio_frame)

        # --- SEÇÃO 3: PARÂMETROS AUTÔNOMOS ---
        engine_frame = QFrame()
        engine_layout = QVBoxLayout(engine_frame)
        
        engine_title = QLabel("DIRETRISES DO AGENTE MOTOR AUTÔNOMO (AutoGPT)")
        engine_title.setStyleSheet(f"color: {C.ACCENT_BLUE}; font-weight: bold; font-size: 13px;")
        engine_layout.addWidget(engine_title)

        self.cycle_limit_input = QLineEdit()
        self.cycle_limit_input.setText("50")
        self.cycle_limit_input.setPlaceholderText("Limite rígido de ciclos (Default: 50)")
        self.cycle_limit_input.setStyleSheet(f"background-color: {C.BG_PANEL}; border: 1px solid {C.BORDER}; color: {C.TEXT_WHITE}; padding: 8px; border-radius: 4px;")
        engine_layout.addWidget(self.cycle_limit_input)
        layout.addWidget(engine_frame)

        layout.addStretch()

        # Botão de Salvamento
        save_btn = QPushButton("GRAVAR ALTERAÇÕES")
        save_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {C.BG_PANEL};
                color: {C.ACCENT_CYAN};
                border: 1px solid {C.ACCENT_CYAN};
                border-radius: 5px;
                padding: 12px;
                font-weight: bold;
                font-size: 13px;
            }}
            QPushButton:hover {{
                background-color: {C.ACCENT_CYAN};
                color: {C.BG_DARK};
            }}
        """)
        save_btn.clicked.connect(self.save_settings)
        layout.addWidget(save_btn)

    def save_settings(self):
        # Injeta a chave de API em tempo de execução para o pipeline usar
        key = self.api_input.text().strip()
        if key:
            os.environ["GEMINI_API_KEY"] = key
            
        # Opcional: Persistir outros parâmetros locais se necessário
        # Apenas para confirmação visual na UI
        pass