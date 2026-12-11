"""Cifragem autenticada com palavra-passe, só com a biblioteca padrão.

Dois formatos textuais de uma linha:

- ``KRYPH2:`` (atual) — ChaCha20-Poly1305 (AEAD, RFC 8439) com chave
  derivada por PBKDF2-HMAC-SHA256 (600 mil iterações, sal aleatório por
  mensagem). O MAC cobre o cabeçalho (magic, iterações, sal, nonce) e o
  texto cifrado, e é verificado em tempo constante antes de descifrar.
  ChaCha20/Poly1305 são implementados aqui em Python puro (sem
  dependências externas, portável para Android/Buildozer) e testados
  contra os vetores oficiais do RFC 8439.
- ``KRYPH1:`` (legado, só leitura) — construção encrypt-then-MAC anterior
  (fluxo HMAC-SHA256 + HMAC). Continua a abrir para compatibilidade.

A segurança depende apenas da entropia da palavra-passe.
"""

import base64
import hashlib
import hmac
import os
import struct

SEAL_PREFIX = "KRYPH2:"
LEGACY_SEAL_PREFIX = "KRYPH1:"
SEAL_PREFIXES = (SEAL_PREFIX, LEGACY_SEAL_PREFIX)
_MAGIC_V1 = b"KV1"
_MAGIC_V2 = b"KV2"
_SALT_LEN = 16
_NONCE_LEN_V1 = 16
_NONCE_LEN_V2 = 12
_TAG_LEN_V1 = hashlib.sha256().digest_size
_TAG_LEN_V2 = 16
_KEY_LEN = 32
DEFAULT_ITERATIONS = 600_000
_MAC_CONTEXT = b"KRYPHRASIS-KV1"
_ERROR = "Palavra-passe incorreta ou mensagem selada adulterada."


def is_sealed_token(text: str) -> bool:
    """True se o texto (sozinho) é um selo KRYPH1/KRYPH2."""
    stripped = text.strip()
    return stripped.startswith(SEAL_PREFIXES) and " " not in stripped and "\n" not in stripped


# ------------------------- ChaCha20 / Poly1305 (RFC 8439) -------------------------

def _rotl32(value: int, shift: int) -> int:
    return ((value << shift) & 0xFFFFFFFF) | (value >> (32 - shift))


def _quarter_round(state: list[int], a: int, b: int, c: int, d: int) -> None:
    state[a] = (state[a] + state[b]) & 0xFFFFFFFF
    state[d] ^= state[a]
    state[d] = _rotl32(state[d], 16)
    state[c] = (state[c] + state[d]) & 0xFFFFFFFF
    state[b] ^= state[c]
    state[b] = _rotl32(state[b], 12)
    state[a] = (state[a] + state[b]) & 0xFFFFFFFF
    state[d] ^= state[a]
    state[d] = _rotl32(state[d], 8)
    state[c] = (state[c] + state[d]) & 0xFFFFFFFF
    state[b] ^= state[c]
    state[b] = _rotl32(state[b], 7)


def _chacha20_block(key: bytes, nonce: bytes, counter: int) -> bytes:
    constants = b"expand 32-byte k"
    state = list(struct.unpack("<4I", constants))
    state += list(struct.unpack("<8I", key))
    state.append(counter & 0xFFFFFFFF)
    state += list(struct.unpack("<3I", nonce))
    working = list(state)
    for _ in range(10):
        _quarter_round(working, 0, 4, 8, 12)
        _quarter_round(working, 1, 5, 9, 13)
        _quarter_round(working, 2, 6, 10, 14)
        _quarter_round(working, 3, 7, 11, 15)
        _quarter_round(working, 0, 5, 10, 15)
        _quarter_round(working, 1, 6, 11, 12)
        _quarter_round(working, 2, 7, 8, 13)
        _quarter_round(working, 3, 4, 9, 14)
    out = [(working[i] + state[i]) & 0xFFFFFFFF for i in range(16)]
    return struct.pack("<16I", *out)


def _chacha20_xor(key: bytes, nonce: bytes, counter: int, data: bytes) -> bytes:
    output = bytearray()
    block_counter = counter
    for offset in range(0, len(data), 64):
        chunk = data[offset:offset + 64]
        keystream = _chacha20_block(key, nonce, block_counter)
        output.extend(a ^ b for a, b in zip(chunk, keystream[:len(chunk)], strict=True))
        block_counter += 1
    return bytes(output)


def _poly1305_mac(data: bytes, key: bytes) -> bytes:
    r = int.from_bytes(key[:16], "little") & 0x0FFFFFFC0FFFFFFC0FFFFFFC0FFFFFFF
    s = int.from_bytes(key[16:32], "little")
    p = (1 << 130) - 5
    acc = 0
    for offset in range(0, len(data), 16):
        chunk = data[offset:offset + 16]
        n = int.from_bytes(chunk, "little") + (1 << (8 * len(chunk)))
        acc = ((acc + n) * r) % p
    tag = (acc + s) % (1 << 128)
    return tag.to_bytes(16, "little")


def _pad16(data: bytes) -> bytes:
    remainder = len(data) % 16
    return b"" if remainder == 0 else b"\x00" * (16 - remainder)


def _aead_encrypt(key: bytes, nonce: bytes, aad: bytes, plaintext: bytes) -> tuple[bytes, bytes]:
    poly_key = _chacha20_block(key, nonce, 0)[:32]
    ciphertext = _chacha20_xor(key, nonce, 1, plaintext)
    mac_data = aad + _pad16(aad) + ciphertext + _pad16(ciphertext)
    mac_data += struct.pack("<Q", len(aad)) + struct.pack("<Q", len(ciphertext))
    tag = _poly1305_mac(mac_data, poly_key)
    return ciphertext, tag


def _aead_decrypt(key: bytes, nonce: bytes, aad: bytes,
                  ciphertext: bytes, tag: bytes) -> bytes:
    poly_key = _chacha20_block(key, nonce, 0)[:32]
    mac_data = aad + _pad16(aad) + ciphertext + _pad16(ciphertext)
    mac_data += struct.pack("<Q", len(aad)) + struct.pack("<Q", len(ciphertext))
    expected = _poly1305_mac(mac_data, poly_key)
    if not hmac.compare_digest(expected, tag):
        raise ValueError(_ERROR)
    return _chacha20_xor(key, nonce, 1, ciphertext)


# ------------------------- KDF -------------------------

def _derive_key(passphrase: str, salt: bytes, iterations: int, dklen: int = _KEY_LEN) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt, iterations, dklen=dklen)


# ------------------------- KRYPH2 (atual) -------------------------

def _encrypt_v2(text: str, passphrase: str, iterations: int) -> str:
    plaintext = text.encode("utf-8")
    salt = os.urandom(_SALT_LEN)
    nonce = os.urandom(_NONCE_LEN_V2)
    key = _derive_key(passphrase, salt, iterations)
    header = _MAGIC_V2 + struct.pack(">I", iterations) + salt + nonce
    ciphertext, tag = _aead_encrypt(key, nonce, header, plaintext)
    payload = header + ciphertext + tag
    return SEAL_PREFIX + base64.b64encode(payload).decode("ascii")


def _decrypt_v2(token: str, passphrase: str) -> str:
    try:
        payload = base64.b64decode(token.strip()[len(SEAL_PREFIX):], validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError(_ERROR) from exc
    header_len = len(_MAGIC_V2) + 4 + _SALT_LEN + _NONCE_LEN_V2
    if len(payload) < header_len + _TAG_LEN_V2 or not payload.startswith(_MAGIC_V2):
        raise ValueError(_ERROR)
    offset = len(_MAGIC_V2)
    (iterations,) = struct.unpack(">I", payload[offset:offset + 4])
    offset += 4
    salt = payload[offset:offset + _SALT_LEN]
    offset += _SALT_LEN
    nonce = payload[offset:offset + _NONCE_LEN_V2]
    offset += _NONCE_LEN_V2
    header = payload[:header_len]
    ciphertext = payload[offset:-_TAG_LEN_V2]
    tag = payload[-_TAG_LEN_V2:]
    if iterations < 1:
        raise ValueError(_ERROR)
    key = _derive_key(passphrase, salt, iterations)
    plaintext = _aead_decrypt(key, nonce, header, ciphertext, tag)
    try:
        return plaintext.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(_ERROR) from exc


# ------------------------- KRYPH1 (legado, só leitura) -------------------------

def _derive_keys_v1(passphrase: str, salt: bytes, iterations: int) -> tuple[bytes, bytes]:
    material = hashlib.pbkdf2_hmac(
        "sha256", passphrase.encode("utf-8"), salt, iterations, dklen=2 * _KEY_LEN
    )
    return material[:_KEY_LEN], material[_KEY_LEN:]


def _keystream_v1(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    output = bytearray()
    counter = 0
    while len(output) < length:
        output.extend(hmac.new(enc_key, nonce + struct.pack(">Q", counter),
                               hashlib.sha256).digest())
        counter += 1
    return bytes(output[:length])


def _mac_v1(mac_key: bytes, salt: bytes, nonce: bytes, ciphertext: bytes) -> bytes:
    return hmac.new(mac_key, _MAC_CONTEXT + salt + nonce + ciphertext,
                    hashlib.sha256).digest()


def _encrypt_v1(text: str, passphrase: str, iterations: int) -> str:
    plaintext = text.encode("utf-8")
    salt = os.urandom(_SALT_LEN)
    nonce = os.urandom(_NONCE_LEN_V1)
    enc_key, mac_key = _derive_keys_v1(passphrase, salt, iterations)
    stream = _keystream_v1(enc_key, nonce, len(plaintext))
    ciphertext = bytes(p ^ k for p, k in zip(plaintext, stream, strict=True))
    tag = _mac_v1(mac_key, salt, nonce, ciphertext)
    payload = _MAGIC_V1 + struct.pack(">I", iterations) + salt + nonce + ciphertext + tag
    return LEGACY_SEAL_PREFIX + base64.b64encode(payload).decode("ascii")


def _decrypt_v1(token: str, passphrase: str) -> str:
    try:
        payload = base64.b64decode(token.strip()[len(LEGACY_SEAL_PREFIX):], validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError(_ERROR) from exc
    header_len = len(_MAGIC_V1) + 4 + _SALT_LEN + _NONCE_LEN_V1
    if len(payload) < header_len + _TAG_LEN_V1 or not payload.startswith(_MAGIC_V1):
        raise ValueError(_ERROR)
    offset = len(_MAGIC_V1)
    (iterations,) = struct.unpack(">I", payload[offset:offset + 4])
    offset += 4
    salt = payload[offset:offset + _SALT_LEN]
    offset += _SALT_LEN
    nonce = payload[offset:offset + _NONCE_LEN_V1]
    offset += _NONCE_LEN_V1
    ciphertext = payload[offset:-_TAG_LEN_V1]
    tag = payload[-_TAG_LEN_V1:]
    if iterations < 1:
        raise ValueError(_ERROR)
    enc_key, mac_key = _derive_keys_v1(passphrase, salt, iterations)
    expected = _mac_v1(mac_key, salt, nonce, ciphertext)
    if not hmac.compare_digest(expected, tag):
        raise ValueError(_ERROR)
    stream = _keystream_v1(enc_key, nonce, len(ciphertext))
    plaintext = bytes(c ^ k for c, k in zip(ciphertext, stream, strict=True))
    try:
        return plaintext.decode("utf-8")
    except UnicodeDecodeError as exc:  # pragma: no cover - MAC já protegeu
        raise ValueError(_ERROR) from exc


# ------------------------- API pública -------------------------

def encrypt_with_passphrase(text: str, passphrase: str,
                            iterations: int = DEFAULT_ITERATIONS,
                            version: int = 2) -> str:
    """Sela `text` com `passphrase`; cada chamada produz um selo distinto.

    `version=2` (predefinido) emite ``KRYPH2:`` (ChaCha20-Poly1305);
    `version=1` emite o formato legado ``KRYPH1:``.
    """
    if not passphrase:
        raise ValueError("A palavra-passe do selo não pode estar vazia.")
    if iterations < 1:
        raise ValueError("O número de iterações tem de ser positivo.")
    if version == 2:
        return _encrypt_v2(text, passphrase, iterations)
    if version == 1:
        return _encrypt_v1(text, passphrase, iterations)
    raise ValueError("Versão de selo não suportada.")


def decrypt_with_passphrase(token: str, passphrase: str) -> str:
    """Abre um selo KRYPH1 ou KRYPH2; erro/palavra-passe errada: ValueError."""
    stripped = token.strip() if isinstance(token, str) else ""
    if stripped.startswith(SEAL_PREFIX) and " " not in stripped and "\n" not in stripped:
        return _decrypt_v2(stripped, passphrase)
    if stripped.startswith(LEGACY_SEAL_PREFIX) and " " not in stripped and "\n" not in stripped:
        return _decrypt_v1(stripped, passphrase)
    raise ValueError("Este texto não é uma mensagem selada do KRYPHRASIS (KRYPH1:/KRYPH2:).")


# ------------------------- Força da palavra-passe -------------------------

_COMMON = {
    "password", "palavra", "senha", "secret", "segredo", "kryphrasis", "123456",
    "admin", "letmein", "qwerty", "abcd1234", "iloveyou", "monkey", "dragon",
    "freedom", "hello", "welcome", "deus", "jesus", "futebol", "portugal",
}


def passphrase_strength(passphrase: str) -> tuple[int, str]:
    """Pontuação heurística 0–4 (muito fraca … excelente) e rótulo em PT.

    Heurística simples e honesta (comprimento, classes, repetições e
    palavras comuns) — não é um estimador zxcdb sofisticado, mas apanha
    os erros comuns: curta, óbvia ou repetitiva.
    """
    if not passphrase:
        return 0, "vazia"
    score = 0
    length = len(passphrase)
    if length >= 8:
        score += 1
    if length >= 14:
        score += 1
    if length >= 20:
        score += 1
    classes = sum([
        any(c.islower() for c in passphrase),
        any(c.isupper() for c in passphrase),
        any(c.isdigit() for c in passphrase),
        any(not c.isalnum() for c in passphrase),
    ])
    if classes >= 3:
        score += 1
    lowered = passphrase.lower()
    unique_ratio = len(set(lowered)) / max(1, len(lowered))
    if unique_ratio < 0.4 and length >= 6:
        score = max(0, score - 2)  # ex.: "aaaaaa…"
    if any(word in lowered for word in _COMMON):
        score = max(0, score - 2)
    if length < 8:
        score = min(score, 1)
    elif length < 12:
        score = min(score, 2)
    labels = ["muito fraca", "fraca", "média", "forte", "excelente"]
    return score, labels[min(score, 4)]
