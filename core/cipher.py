"""Cifra de substituição com tokens, Unicode e preservação da escrita."""
import itertools
import random
import string
import unicodedata
from collections import Counter
from typing import Literal, cast

from .constants import (
    BASE_CHARS,
    CASE_ESCAPE_MARKER,
    RANDOM_SYMBOLS_POOL,
    WHITESPACE_ESCAPE_PREFIX,
)
from .validator import contains_surrogate, fold_source_key, inspect_mapping


def strip_accents(text: str) -> str:
    """Remove só diacríticos, sem decompor sílabas ou outros caracteres."""
    if not text:
        return ""
    result: list[str] = []
    for char in text:
        decomposed = unicodedata.normalize("NFD", char)
        without_marks = "".join(
            part for part in decomposed if unicodedata.category(part) != "Mn"
        )
        # Hangul, por exemplo, decompõe-se sem conter acentos: nesse caso o
        # carácter original deve permanecer exatamente como foi escrito.
        result.append(char if without_marks == decomposed else without_marks)
    return "".join(result)


def _split_case_metadata(token: str) -> tuple[str, str, str] | None:
    """Separa caixa e forma Unicode sem ambiguar máscaras hexadecimais antigas."""
    base, separator, metadata = token.rpartition(CASE_ESCAPE_MARKER)
    if not separator or not base or not metadata:
        return None
    form = ""
    digits = metadata
    if metadata[:3] in ("NFC", "NFD"):
        form = metadata[:3]
        digits = metadata[3:]
    if digits and all(char in string.hexdigits for char in digits):
        return base, form, digits
    return None


def _case_base_token(token: str) -> str:
    """Remove metadados válidos para análise de frequência."""
    metadata = _split_case_metadata(token)
    return metadata[0] if metadata is not None else token


def base_token(token: str) -> str:
    """Versão pública de `_case_base_token`, para o solvedor e a UI."""
    return _case_base_token(token)


def count_token_frequencies(text: str) -> list[tuple[str, int]]:
    """Conta tokens, agrupando variantes que só diferem nos metadados de caixa."""
    if not text:
        return []
    counts = Counter(_case_base_token(token) for token in text.split() if token)
    return counts.most_common()


PORTUGUESE_FREQUENCY_ORDER = "AEOSRINDMUTCLPVGHQBFZJXKYW"


def suggest_frequency_guesses(
    frequencies: list[tuple[str, int]], existing: dict[str, str] | None = None
) -> dict[str, str]:
    """Sugere letras frequentes sem substituir nem repetir escolhas manuais."""
    suggested = dict(existing or {})
    used_letters = {
        value.upper()
        for value in suggested.values()
        if isinstance(value, str) and len(value) == 1 and value.strip()
    }
    candidates = iter(PORTUGUESE_FREQUENCY_ORDER)
    for token, _count in frequencies:
        if suggested.get(token):
            continue
        letter = next((item for item in candidates if item not in used_letters), None)
        if letter is None:
            break
        suggested[token] = letter
        used_letters.add(letter)
    return suggested


def _build_match_trie(valid_pairs: dict[str, str]) -> dict[str, object]:
    """Indexa origens por casefold+NFC; cada terminal guarda a chave original."""
    root: dict[str, object] = {}
    for key in valid_pairs:
        node = root
        for symbol in fold_source_key(key):
            child = node.get(symbol)
            if not isinstance(child, dict):
                child = {}
                node[symbol] = child
            node = child
        # A string vazia é um terminal seguro: ramos têm sempre um caractere.
        node[""] = key
    return root


def _text_segments(text: str) -> list[tuple[int, int, str]]:
    """Agrupa composições canónicas e conserva os intervalos originais."""
    if not text:
        return []
    boundaries = [0]
    start = 0
    for index in range(1, len(text)):
        current = text[index]
        if unicodedata.combining(current) != 0:
            continue
        normalized_prefix = unicodedata.normalize("NFC", text[start:index])
        # A composição pode unir starters (Tamil) ou usar o LV já composto
        # antes de um T coreano. Testar o último carácter normalizado cobre ambos.
        composes_with_previous = bool(normalized_prefix) and len(
            unicodedata.normalize("NFC", normalized_prefix[-1] + current)
        ) == 1
        if not composes_with_previous:
            boundaries.append(index)
            start = index
    boundaries.append(len(text))
    return [
        (start, end, fold_source_key(text[start:end]))
        for start, end in itertools.pairwise(boundaries)
    ]


def _longest_segment_match(
    trie: dict[str, object], segments: list[tuple[int, int, str]], start: int
) -> tuple[str | None, int, int]:
    """Procura segmentos completos e informa até onde a trie foi examinada."""
    node = trie
    matched: str | None = None
    matched_segment = start
    examined_stop = segments[start][1]
    for index in range(start, len(segments)):
        examined_stop = segments[index][1]
        interrupted = False
        for symbol in segments[index][2]:
            child = node.get(symbol)
            if not isinstance(child, dict):
                interrupted = True
                break
            node = child
        if interrupted:
            break
        terminal = node.get("")
        if isinstance(terminal, str):
            matched = terminal
            matched_segment = index + 1
    return matched, matched_segment, examined_stop


def _longest_composed_prefix_match(
    trie: dict[str, object], text: str, start: int, stop: int, source_limit: int
) -> tuple[str | None, int]:
    """Reconhece prefixos canónicos sem varrer sufixos longos irrelevantes."""
    # NFD limita a decomposição; casefold expande um carácter em no máximo 3.
    # Origens maiores que esse limite não podem ser equivalentes a nenhuma chave.
    stop = min(stop, start + source_limit)
    for end in range(stop - 1, start, -1):
        node = trie
        matched: str | None = None
        for symbol in fold_source_key(text[start:end]):
            child = node.get(symbol)
            if not isinstance(child, dict):
                matched = None
                break
            node = child
        else:
            terminal = node.get("")
            if isinstance(terminal, str):
                matched = terminal
        if matched is not None:
            return matched, end
    return None, start


def _longest_character_match(
    trie: dict[str, object], text: str, start: int, stop: int
) -> tuple[str | None, int]:
    """Fallback para correspondências parciais antes de marcas combinantes."""
    node = trie
    matched: str | None = None
    matched_end = start
    cursor = start
    while cursor < stop:
        folded = fold_source_key(text[cursor])
        cursor += 1
        interrupted = False
        for symbol in folded:
            child = node.get(symbol)
            if not isinstance(child, dict):
                interrupted = True
                break
            node = child
        if interrupted:
            break
        terminal = node.get("")
        if isinstance(terminal, str):
            matched = terminal
            matched_end = cursor
    return matched, matched_end


def _lowercase_mask(text: str) -> int:
    if len(text) == 1:
        return int(text == text.lower() and text != text.upper())
    mask = 0
    for index, char in enumerate(text):
        if char == char.lower() and char != char.upper():
            mask |= 1 << index
    return mask


def _restore_case(source: str, mask: int) -> str:
    if len(source) == 1:
        return source.lower() if mask & 1 else source.upper()
    return "".join(
        char.lower() if mask & (1 << index) else char.upper()
        for index, char in enumerate(source)
    )


def _encode_matched_token(token: str, raw: str, source: str) -> str | None:
    """Guarda caixa e forma Unicode apenas quando a origem for reconstruível."""
    if raw == source:
        return token
    mask = _lowercase_mask(raw)
    if _restore_case(source, mask) == raw:
        return f"{token}{CASE_ESCAPE_MARKER}{mask:X}"
    form_pairs: tuple[tuple[str, Literal["NFC", "NFD"]], ...] = (("NFC", "NFC"), ("NFD", "NFD"))
    for prefix, form in form_pairs:
        normalized_source = unicodedata.normalize(form, source)
        if _restore_case(normalized_source, mask) == raw:
            return f"{token}{CASE_ESCAPE_MARKER}{prefix}{mask:X}"
    # Expansões como SS/ß e formas não normalizadas usam escape literal.
    return None


def _escape_literal(char: str) -> str:
    return f"{WHITESPACE_ESCAPE_PREFIX}{ord(char):X}"


def encrypt_text_with_mapping(
    mapping: dict[str, str],
    text: str,
    remove_accents: bool = False,
) -> str:
    """Cifra com correspondência Unicode e roundtrip de maiúsculas/minúsculas.

    Tokens são separados por espaços. O formato antigo permanece compatível;
    o marcador de caixa só é adicionado quando a origem difere da chave guardada.
    Caracteres sem correspondência no alfabeto (acentos, emoji, pontuação não
    mapeada, espaços) nunca aparecem em claro: saem como escape reservado
    "␟XX", que a decifragem volta a converter no carácter original.
    """
    if not text:
        return ""
    if remove_accents:
        text = strip_accents(text)

    valid_pairs = {
        str(key): str(value).strip()
        for key, value in mapping.items()
        if str(key) and str(value).strip()
    }
    trie = _build_match_trie(valid_pairs)

    out: list[str] = []
    if text.isascii():
        # NFC/NFD não alteram ASCII: evite segmentação e normalize só as chaves.
        pos = 0
        while pos < len(text):
            matched, matched_end = _longest_character_match(trie, text, pos, len(text))
            if matched is not None:
                raw = text[pos:matched_end]
                encoded = _encode_matched_token(valid_pairs[matched], raw, matched)
                if encoded is None:
                    out.extend(_escape_literal(char) for char in raw)
                else:
                    out.append(encoded)
                pos = matched_end
                continue
            # Sem correspondência, nada fica em claro: o carácter sai como
            # escape reservado (␟XX) e volta a ser legível na decifragem.
            out.append(_escape_literal(text[pos]))
            pos += 1
        return " ".join(out)

    segments = _text_segments(text)
    source_limit = max(
        (3 * len(unicodedata.normalize("NFD", key)) for key in valid_pairs),
        default=0,
    )
    segment_index = 0
    pos = 0
    while pos < len(text):
        while segment_index < len(segments) and pos >= segments[segment_index][1]:
            segment_index += 1
        start, end, _ = segments[segment_index]
        full_match = None
        full_end = pos
        if pos == start:
            full_match, next_segment, examined_stop = _longest_segment_match(
                trie, segments, segment_index
            )
            if full_match is not None:
                full_end = segments[next_segment - 1][1]
        else:
            examined_stop = end

        matched, matched_end = _longest_composed_prefix_match(
            trie, text, pos, examined_stop, source_limit
        )
        char_matched, char_end = _longest_character_match(trie, text, pos, examined_stop)
        if char_end > matched_end:
            matched, matched_end = char_matched, char_end
        if full_end > matched_end:
            matched, matched_end = full_match, full_end
        if matched is not None:
            raw = text[pos:matched_end]
            encoded = _encode_matched_token(valid_pairs[matched], raw, matched)
            if encoded is None:
                out.extend(_escape_literal(char) for char in raw)
            else:
                out.append(encoded)
            pos = matched_end
            continue

        # Sem correspondência, nada fica em claro: o carácter sai como escape
        # reservado (␟XX) e volta a ser legível na decifragem.
        out.append(_escape_literal(text[pos]))
        pos += 1

    return " ".join(out)


def _decode_literal(token: str) -> str | None:
    if not token.startswith(WHITESPACE_ESCAPE_PREFIX):
        return None
    digits = token[len(WHITESPACE_ESCAPE_PREFIX):]
    if not digits or len(digits) > 6 or any(char not in string.hexdigits for char in digits):
        return None
    try:
        codepoint = int(digits, 16)
        if codepoint > 0x10FFFF or 0xD800 <= codepoint <= 0xDFFF:
            return None
        return chr(codepoint)
    except ValueError:
        return None


def _decode_token(token: str, reverse_map: dict[str, str]) -> str:
    # A intenção explícita do utilizador precede a interpretação de escapes.
    if token in reverse_map:
        return reverse_map[token]

    literal = _decode_literal(token)
    if literal is not None:
        return literal

    metadata = _split_case_metadata(token)
    if metadata is not None:
        base, form, mask_digits = metadata
        if base in reverse_map:
            source = reverse_map[base]
            if form in ("NFC", "NFD"):
                source = unicodedata.normalize(cast(Literal["NFC", "NFD"], form), source)
            try:
                return _restore_case(source, int(mask_digits, 16))
            except ValueError:
                pass
    return token


def decrypt_text_with_mapping(text: str, reverse_map: dict[str, str]) -> str:
    """Decifra tokens novos ou antigos e desfaz escapes sem perdas."""
    if not text:
        return ""
    # A validação e a cifra removem espaços periféricos dos tokens. Aceitar a
    # mesma forma na reversão direta evita dois contratos divergentes; uma
    # correspondência exata continua a ter precedência em caso de colisão.
    if any(token != token.strip() for token in reverse_map):
        normalized_reverse = dict(reverse_map)
        for token, value in reverse_map.items():
            stripped = token.strip()
            if stripped and stripped not in normalized_reverse:
                normalized_reverse[stripped] = value
        reverse_map = normalized_reverse
    return "".join(_decode_token(token, reverse_map) for token in text.split())


def invert_mapping(mapping: dict[str, str]) -> dict[str, str] | None:
    """Inverte o mapeamento apenas se o resultado continuar válido."""
    if not inspect_mapping(mapping).is_valid:
        return None

    inverted: dict[str, str] = {}
    for key, value in mapping.items():
        token = str(value).strip()
        if token:
            if token in inverted:
                return None
            inverted[token] = str(key)

    if not inspect_mapping(inverted).is_valid:
        return None
    return inverted


def _clean_source_chars(chars: list[str] | None) -> list[str]:
    source = BASE_CHARS if chars is None else chars
    clean: list[str] = []
    seen = set()
    for raw_char in source:
        char = str(raw_char)
        folded = fold_source_key(char)
        if (
            not char
            or folded in seen
            or contains_surrogate(char)
            or (char != " " and any(c.isspace() for c in char))
        ):
            continue
        seen.add(folded)
        clean.append(char)
    return clean


def _is_safe_token(token: str) -> bool:
    return bool(
        token
        and not any(char.isspace() for char in token)
        and not token.startswith(WHITESPACE_ESCAPE_PREFIX)
        and CASE_ESCAPE_MARKER not in token
        and not contains_surrogate(token)
    )


def generate_random_mapping(
    chars: list[str] | None = None,
    pool: list[str] | None = None,
) -> dict[str, str]:
    """Gera tokens únicos e seguros, mesmo com pools personalizadas adversas."""
    target_chars = _clean_source_chars(chars)
    symbols: list[str] = []
    seen = set()
    for raw_symbol in (RANDOM_SYMBOLS_POOL if pool is None else pool):
        token = str(raw_symbol).strip()
        if _is_safe_token(token) and token not in seen:
            symbols.append(token)
            seen.add(token)

    extras = [f"{a}{b}" for a in string.ascii_uppercase for b in string.digits]
    for extra in extras:
        if extra not in seen:
            symbols.append(extra)
            seen.add(extra)

    serial = 0
    while len(symbols) < len(target_chars):
        candidate = f"X{serial:04X}"
        serial += 1
        if candidate not in seen:
            symbols.append(candidate)
            seen.add(candidate)

    random.SystemRandom().shuffle(symbols)
    return {char: symbols[index] for index, char in enumerate(target_chars)}


def generate_identity_mapping(chars: list[str] | None = None) -> dict[str, str]:
    """Cria o mapeamento normal 1:1 com tokens sempre válidos e únicos."""
    target_chars = _clean_source_chars(chars)
    result: dict[str, str] = {}
    used = set()
    serial = 0

    for char in target_chars:
        preferred = "/" if char == " " else char
        token = preferred
        while not _is_safe_token(token) or token in used or (
            char == " " and token in target_chars
        ):
            token = f"ESP{serial}" if char == " " else f"S{serial}"
            serial += 1
        result[char] = token
        used.add(token)
    return result


def _assign_unique_tokens(
    target_chars: list[str], preferred_fn
) -> dict[str, str]:
    """Atribui tokens únicos garantindo segurança contra colisões e escapes."""
    result: dict[str, str] = {}
    used = set()
    serial = 0

    for char in target_chars:
        token = preferred_fn(char)
        while not _is_safe_token(token) or token in used or (
            char == " " and token in target_chars
        ):
            token = f"ESP{serial}" if char == " " else f"S{serial}"
            serial += 1
        result[char] = token
        used.add(token)
    return result


def generate_caesar_mapping(
    shift: int = 3, chars: list[str] | None = None
) -> dict[str, str]:
    """Gera cifra de César deslocando letras A-Z e dígitos 0-9."""
    target_chars = _clean_source_chars(chars)
    letters = string.ascii_uppercase
    digits = string.digits

    def _shift_char(char: str) -> str:
        if char == " ":
            return "/"
        upper = char.upper()
        if upper in letters:
            return letters[(letters.index(upper) + shift) % len(letters)]
        if char in digits:
            return digits[(digits.index(char) + shift) % len(digits)]
        return char

    return _assign_unique_tokens(target_chars, _shift_char)


def generate_atbash_mapping(chars: list[str] | None = None) -> dict[str, str]:
    """Gera cifra Atbash espelhando A<->Z e 0<->9."""
    target_chars = _clean_source_chars(chars)
    letters = string.ascii_uppercase
    digits = string.digits

    def _mirror_char(char: str) -> str:
        if char == " ":
            return "/"
        upper = char.upper()
        if upper in letters:
            return letters[len(letters) - 1 - letters.index(upper)]
        if char in digits:
            return digits[len(digits) - 1 - digits.index(char)]
        return char

    return _assign_unique_tokens(target_chars, _mirror_char)


def generate_keyword_mapping(keyword: str, chars: list[str] | None = None) -> dict[str, str]:
    """Alfabeto misto derivado de uma palavra-chave (cifra clássica).

    A palavra-chave (sem acentos, só letras, duplicados removidos) abre o
    alfabeto cifrado, seguido das restantes letras A-Z por ordem; dígitos
    mantêm o seu lugar e os restantes caracteres usam o token seguro
    habitual, de modo que o resultado passa sempre em `inspect_mapping`.
    """
    target_chars = _clean_source_chars(chars)
    letters = string.ascii_uppercase
    key_letters: list[str] = []
    for char in strip_accents(keyword or "").upper():
        if char in letters and char not in key_letters:
            key_letters.append(char)
    if not key_letters:
        raise ValueError("A palavra-chave precisa de pelo menos uma letra.")
    mixed = key_letters + [c for c in letters if c not in key_letters]

    def _keyword_char(char: str):
        if char == " ":
            return "/"
        upper = char.upper()
        if upper in letters:
            return mixed[letters.index(upper)]
        return char

    return _assign_unique_tokens(target_chars, _keyword_char)


def generate_affine_mapping(a: int, b: int, chars: list[str] | None = None) -> dict[str, str]:
    """Cifra afim: ``c = (a·x + b) mod 26`` (e mod 10 nos dígitos).

    `a` tem de ser coprimo com 26 (e com 10 para os dígitos permutarem
    sem colisões); caso contrário levanta ValueError com o motivo.
    """
    import math

    a26, b26 = a % 26, b % 26
    if math.gcd(a26, 26) != 1:
        raise ValueError("O fator 'a' tem de ser coprimo com 26 (1, 3, 5, 7, 9, 11, 15, 17, 19, 21, 23 ou 25).")
    target_chars = _clean_source_chars(chars)
    letters = string.ascii_uppercase
    digits = string.digits
    a10, b10 = a % 10, b % 10
    use_digits = math.gcd(a10, 10) == 1

    def _affine_char(char: str):
        if char == " ":
            return "/"
        upper = char.upper()
        if upper in letters:
            return letters[(a26 * letters.index(upper) + b26) % 26]
        if char in digits and use_digits:
            return digits[(a10 * digits.index(char) + b10) % 10]
        return char

    return _assign_unique_tokens(target_chars, _affine_char)


def guesses_from_known_plaintext(ciphertext: str, plaintext: str) -> dict[str, str]:
    """Palpites por texto conhecido: alinha tokens e deriva token→letra.

    Exige o mesmo número de tokens (contando uma letra por token, como
    na cifra de substituição da app). Conflitos entre o texto conhecido e
    os pares já derivados são ignorados (mantém-se o primeiro).
    """
    cipher_tokens = ciphertext.split()
    plain_tokens = plaintext.split()
    if len(cipher_tokens) != len(plain_tokens):
        raise ValueError(
            "O texto conhecido tem de ter o mesmo número de tokens que o texto cifrado."
        )
    guesses: dict[str, str] = {}
    used: set[str] = set()
    for token, plain in zip(cipher_tokens, plain_tokens, strict=True):
        base = _case_base_token(token)
        letter = plain.strip().upper()
        if not base or len(letter) != 1 or letter in used:
            continue
        if base in guesses:
            continue
        guesses[base] = letter
        used.add(letter)
    return guesses
