"""Constantes fundamentais para o KRYPHRASIS."""
import string

# Caracteres base suportados pelo editor
BASE_CHARS: list[str] = [
    *string.ascii_uppercase,
    *string.digits,
    " ",
    ".",
    ",",
    "!",
    "?",
    "-",
    "@",
]

# Rótulos amigáveis para caracteres de pontuação e controle
CHAR_NAMES: dict[str, str] = {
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

# Aviso honesto sobre o modelo de segurança, mostrado na interface e no
# README. Uma cifra de substituição é um enigma, não criptografia: quem
# analisar frequências (como o Modo B desta app) quebra-a em minutos.
SECURITY_NOTICE = (
    "Cifras de substituição são um enigma para brincar e aprender, NÃO "
    "criptografia segura: qualquer pessoa com o texto cifrado quebra a "
    "mensagem por análise de frequências — esta própria app faz isso no "
    "modo B, incluindo o solvedor automático. Os alfabetos ficam guardados "
    "em claro no ficheiro local e caracteres sem mapeamento saem como "
    "escapes ␟XX reversíveis sem chave. Para segredos reais use o modo "
    "selado com palavra-passe (Cifrar → Selar com Palavra-passe, Modo C "
    "em Decifrar): cifragem autenticada ChaCha20-Poly1305 (KRYPH2; selos "
    "KRYPH1 antigos continuam a abrir) com PBKDF2 da biblioteca padrão, "
    "cuja segurança depende só da força da palavra-passe — "
    "escolha uma frase longa e única, guarde-a separada da mensagem e "
    "nunca a reutilize noutros serviços."
)

# Pool diversificado de símbolos visuais para geração aleatória de alfabetos
RANDOM_SYMBOLS_POOL: list[str] = [
    "Δ", "Ω", "Ψ", "Φ", "Σ", "Λ", "Θ", "Ξ", "Π", "¥", "€", "£", "¢", "§",
    "¶", "†", "‡", "★", "☆", "♦", "♠", "♣", "♥", "⚡", "⚙", "⚓", "⚔", "⚖",
    "⊗", "⊕", "⊘", "⊙", "⊚", "⊛", "⊜", "⊝", "⊞", "⊟", "⊠", "⊡", "◈", "◉",
    "◊", "○", "◌", "◍", "◎", "●", "◐", "◑", "◒", "◓", "◔", "◕", "◖", "◗",
]
