"""Constantes fundamentais para o Frases Secretas."""
import string
from typing import Dict, List

# Caracteres base suportados pelo editor
BASE_CHARS: List[str] = list(string.ascii_uppercase + string.digits) + [" ", ".", ",", "!", "?", "-", "@"]

# Rótulos amigáveis para caracteres de pontuação e controle
CHAR_NAMES: Dict[str, str] = {
    " ": "ESPAÇO",
    ".": "PONTO (.)",
    ",": "VÍRGULA (,)",
    "!": "EXCLAMAÇÃO (!)",
    "?": "INTERROGAÇÃO (?)",
    "-": "HÍFEN (-)",
    "@": "ARROBA (@)",
}

# Prefixos reservados do formato de texto cifrado. O primeiro preserva
# caracteres literais/espaços; o segundo guarda apenas a caixa (maiúsc./minúsc.).
WHITESPACE_ESCAPE_PREFIX: str = "␟"
CASE_ESCAPE_MARKER: str = "␞"

# Pool diversificado de símbolos visuais para geração aleatória de alfabetos
RANDOM_SYMBOLS_POOL: List[str] = [
    "Δ", "Ω", "Ψ", "Φ", "Σ", "Λ", "Θ", "Ξ", "Π", "¥", "€", "£", "¢", "§",
    "¶", "†", "‡", "★", "☆", "♦", "♠", "♣", "♥", "⚡", "⚙", "⚓", "⚔", "⚖",
    "⊗", "⊕", "⊘", "⊙", "⊚", "⊛", "⊜", "⊝", "⊞", "⊟", "⊠", "⊡", "◈", "◉",
    "◊", "○", "◌", "◍", "◎", "●", "◐", "◑", "◒", "◓", "◔", "◕", "◖", "◗",
]
