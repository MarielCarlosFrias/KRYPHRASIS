"""Cifras clássicas autónomas: Vigenère e Playfair.

Funções puras, independentes (sem Kivy, sem I/O), pensadas para o ecrã
"Clássicas" e para a CLI. Não são segurança moderna: são os algoritmos
históricos tal como manda a tradição (Playfair funde J em I e usa uma
grelha 5×5; Vigenère preserva caixa e não-cifra não-letras).
"""

from .cipher import strip_accents

_letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _clean_key(key: str) -> str:
    cleaned = strip_accents(key or "").upper()
    letters = "".join(c for c in cleaned if c in _letters)
    if not letters:
        raise ValueError("A chave precisa de pelo menos uma letra.")
    return letters


def vigenere_encrypt(text: str, key: str) -> str:
    """Cifra Vigenère (tabula recta); caixa preservada, não-letras intactas."""
    clean_key = _clean_key(key)
    out: list[str] = []
    key_pos = 0
    for char in text:
        upper = char.upper()
        if len(upper) == 1 and upper in _letters:
            shift = ord(clean_key[key_pos % len(clean_key)]) - 65
            encrypted = _letters[(ord(upper) - 65 + shift) % 26]
            out.append(encrypted if char.isupper() else encrypted.lower())
            key_pos += 1
        else:
            out.append(char)
    return "".join(out)


def vigenere_decrypt(text: str, key: str) -> str:
    """Decifra Vigenère com a mesma chave."""
    clean_key = _clean_key(key)
    out: list[str] = []
    key_pos = 0
    for char in text:
        upper = char.upper()
        if len(upper) == 1 and upper in _letters:
            shift = ord(clean_key[key_pos % len(clean_key)]) - 65
            decrypted = _letters[(ord(upper) - 65 - shift) % 26]
            out.append(decrypted if char.isupper() else decrypted.lower())
            key_pos += 1
        else:
            out.append(char)
    return "".join(out)


def _playfair_alphabet(key: str) -> list[str]:
    clean_key = _clean_key(key).replace("J", "I")
    alphabet: list[str] = []
    for char in clean_key + "".join(c for c in _letters if c != "J"):
        if char not in alphabet:
            alphabet.append(char)
    return alphabet


def playfair_square(key: str) -> list[str]:
    """Grelha 5×5 (linhas) derivada da chave; exposta para UI/testes."""
    alphabet = _playfair_alphabet(key)
    return ["".join(alphabet[row * 5:(row + 1) * 5]) for row in range(5)]


def _playfair_prepare(text: str) -> list[str]:
    """Normaliza (sem acentos, J→I, só letras) e insere X entre gémeos."""
    cleaned = strip_accents(text or "").upper().replace("J", "I")
    letters = [c for c in cleaned if c in _letters]
    prepared: list[str] = []
    index = 0
    while index < len(letters):
        first = letters[index]
        second = letters[index + 1] if index + 1 < len(letters) else ""
        if second == first:
            prepared.extend([first, "X"])
            index += 1
        elif second:
            prepared.extend([first, second])
            index += 2
        else:
            prepared.extend([first, "X"])
            index += 1
    return prepared


def _playfair_positions(alphabet: list[str]) -> dict[str, tuple[int, int]]:
    return {char: divmod(pos, 5) for pos, char in enumerate(alphabet)}


def playfair_encrypt(text: str, key: str) -> str:
    """Cifra Playfair; a saída agrupa-se em blocos de 2 (sem espaços)."""
    alphabet = _playfair_alphabet(key)
    positions = _playfair_positions(alphabet)
    prepared = _playfair_prepare(text)
    out: list[str] = []
    for index in range(0, len(prepared), 2):
        a, b = prepared[index], prepared[index + 1]
        row_a, col_a = positions[a]
        row_b, col_b = positions[b]
        if row_a == row_b:
            out.extend([alphabet[row_a * 5 + (col_a + 1) % 5],
                        alphabet[row_b * 5 + (col_b + 1) % 5]])
        elif col_a == col_b:
            out.extend([alphabet[((row_a + 1) % 5) * 5 + col_a],
                        alphabet[((row_b + 1) % 5) * 5 + col_b]])
        else:
            out.extend([alphabet[row_a * 5 + col_b], alphabet[row_b * 5 + col_a]])
    return "".join(out)


def playfair_decrypt(text: str, key: str) -> str:
    """Decifra Playfair (o resultado mantém os X de enchimento históricos)."""
    alphabet = _playfair_alphabet(key)
    positions = _playfair_positions(alphabet)
    letters = [c for c in strip_accents(text or "").upper().replace("J", "I")
               if c in _letters]
    if len(letters) % 2:
        letters.append("X")
    out: list[str] = []
    for index in range(0, len(letters), 2):
        a, b = letters[index], letters[index + 1]
        row_a, col_a = positions[a]
        row_b, col_b = positions[b]
        if row_a == row_b:
            out.extend([alphabet[row_a * 5 + (col_a - 1) % 5],
                        alphabet[row_b * 5 + (col_b - 1) % 5]])
        elif col_a == col_b:
            out.extend([alphabet[((row_a - 1) % 5) * 5 + col_a],
                        alphabet[((row_b - 1) % 5) * 5 + col_b]])
        else:
            out.extend([alphabet[row_a * 5 + col_b], alphabet[row_b * 5 + col_a]])
    return "".join(out)
