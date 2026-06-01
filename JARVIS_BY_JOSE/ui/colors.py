from PyQt6.QtGui import QColor

class C:
    # --- PALETA DE CONFIGURAÇÃO MANUAL (Mapeamento Estático) ---
    BG_DARK = "#0A0F14"       # Fundo ultra escuro industrial
    DARK = "#0A0F14"          # Alias para BG_DARK
    BG = "#0A0F14"            # Alias mestre para os fundos de Canvas/Abas
    BG_PANEL = "#10161D"      # Fundo dos painéis internos
    PANEL = "#10161D"         # Alias para BG_PANEL
    PANEL2 = "#1A232E"        # Painéis internos secundários
    
    # --- ACOPLAMENTOS CROMÁTICOS E ACENTOS NEON ---
    ACCENT_CYAN = "#00E5FF"   # Ciano clássico brilhante (Ativo/Online)
    ACCENT_BLUE = "#0088FF"   # Azul holográfico
    ACC2 = "#00AACC"          # Ciano secundário de médio contraste
    ACC = "#00E5FF"           # Alias tático para ACCENT_CYAN
    
    # --- SISTEMA DE CORES DE STATUS (HUD STATES) ---
    GREEN = "#00FF88"         # Verde esmeralda para escuta ativa (LISTENING)
    GREEN_D = "#00AA5E"        # Verde esmaecido para bordas de ativação
    MUTED_C = "#475569"       # Cinza ardósia para HUD desativado/mutado
    ALERT_RED = "#FF3366"     # Vermelho tático de aviso crítico
    
    # --- GERENCIAMENTO DE TEXTO E CONTRASTES ---
    TEXT_WHITE = "#E0E6ED"    # Texto principal limpo
    WHITE = "#E0E6ED"         # Alias para TEXT_WHITE
    FG = "#E0E6ED"            # Foreground padrão
    TEXT_MED = "#94A3B8"      # Texto intermediário (Legendas e Labels)
    TEXT_MUTED = "#64748B"    # Texto secundário/Labels desativadas
    TEXT_DIM = "#475569"       # Texto esmaecido de baixa prioridade
    
    # --- ESTRUTURAS DE BORDA E MALHA ---
    BORDER = "#1E293B"        # Bordas discretas dos widgets
    BORDER_A = "#00E5FF"      # Borda Ativa/Acentuada
    BORDER_B = "#1E293B"      # Borda base para osciloscópios em espera

    # --- PREFIXOS COMPORTAMENTAIS DOS BOTÕES (JULES UI STANDARDS) ---
    PRI = "#00E5FF"                     # Ciano Primário
    PRI_GHO = "rgba(0, 229, 255, 0.1)"   # Ciano Fantasma Transparente
    PRI_DIM = "#00AACC"                 # Ciano Reduzido/Esmaecido
    
    SEC = "#0088FF"                     # Azul Secundário
    SEC_GHO = "rgba(0, 136, 255, 0.1)"   # Azul Fantasma Transparente

def qcol(hex_str: str, alpha: int = None) -> QColor:
    """
    Helper rápido para converter strings hexadecimais em objetos QColor do PyQt6.
    Suporta opacidade dinâmica (Alpha de 0 a 255) exigida pelo main_tab.py.
    """
    color = QColor(hex_str)
    if alpha is not None:
        color.setAlpha(alpha)
    return color