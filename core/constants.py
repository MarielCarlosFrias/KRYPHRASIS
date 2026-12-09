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
    "O KRYPHRASIS usa cifras de substituição: são um enigma para brincar e "
    "aprender, NÃO criptografia segura. Qualquer pessoa com o texto cifrado "
    "e algum tempo quebra a mensagem por análise de frequências — esta "
    "própria app faz isso no modo B. Os alfabetos ficam guardados em claro "
    "no ficheiro local do dispositivo, e caracteres sem mapeamento saem "
    "como escapes ␟XX reversíveis sem chave. Não guarde segredos reais, "
    "senhas nem dados pessoais nestas mensagens."
)

# Pool diversificado de símbolos visuais para geração aleatória de alfabetos
RANDOM_SYMBOLS_POOL: list[str] = [
    "Δ", "Ω", "Ψ", "Φ", "Σ", "Λ", "Θ", "Ξ", "Π", "¥", "€", "£", "¢", "§",
    "¶", "†", "‡", "★", "☆", "♦", "♠", "♣", "♥", "⚡", "⚙", "⚓", "⚔", "⚖",
    "⊗", "⊕", "⊘", "⊙", "⊚", "⊛", "⊜", "⊝", "⊞", "⊟", "⊠", "⊡", "◈", "◉",
    "◊", "○", "◌", "◍", "◎", "●", "◐", "◑", "◒", "◓", "◔", "◕", "◖", "◗",
]
