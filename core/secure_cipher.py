"""Cifragem autenticada com palavra-passe, só com a biblioteca padrão.

Para quem precisa de sigilo real (a cifra de substituição do `cipher.py`
é um enigma e quebra por frequências). Construção *encrypt-then-MAC*
clássica, sem dependências externas — portável para Android/Buildozer:

- chave derivada com PBKDF2-HMAC-SHA256 (600 mil iterações, sal aleatório
  por mensagem) e dividida em chave de cifragem e chave de MAC;
- fluxo de bytes por contadores HMAC-SHA256 (nonce aleatório por mensagem);
- autenticidade total conceito: o MAC cobre sal, nonce e texto cifrado e
  é verificado em tempo constante *antes* de decifrar — palavra-passe
  errada ou qualquer adulteração são rejeitadas com o mesmo erro.

Formato textual (uma linha, copiável): ``KRYPH1:<base64>`` de
``magic(3) | iterações(4 BE) | sal(16) | nonce(16) | ciphertext | tag(32)``.
A segurança depende apenas da entropia da palavra-passe: uma frase longa
vale mais do que qualquer complexidade de formato.
"""

import base64
import hashlib
import hmac
import os
import struct

SEAL_PREFIX = "KRYPH1:"
_MAGIC = b"KV1"
_SALT_LEN = 16
_NONCE_LEN = 16
_TAG_LEN = hashlib.sha256().digest_size
_KEY_LEN = 32
DEFAULT_ITERATIONS = 600_000
_MAC_CONTEXT = b"KRYPHRASIS-KV1"
_ERROR = "Palavra-passe incorreta ou mensagem selada adulterada."


def is_sealed_token(text: str) -> bool:
    """True se o texto (sozinho) é um selo produzido por esta função."""
    stripped = text.strip()
    return stripped.startswith(SEAL_PREFIX) and " " not in stripped and "\n" not in stripped


def _derive_keys(passphrase: str, salt: bytes, iterations: int) -> tuple[bytes, bytes]:
    material = hashlib.pbkdf2_hmac(
        "sha256", passphrase.encode("utf-8"), salt, iterations, dklen=2 * _KEY_LEN
    )
    return material[:_KEY_LEN], material[_KEY_LEN:]


def _keystream(enc_key: bytes, nonce: bytes, length: int) -> bytes:
    output = bytearray()
    counter = 0
    while len(output) < length:
        output.extend(hmac.new(enc_key, nonce + struct.pack(">Q", counter),
                               hashlib.sha256).digest())
        counter += 1
    return bytes(output[:length])


def _mac(mac_key: bytes, salt: bytes, nonce: bytes, ciphertext: bytes) -> bytes:
    return hmac.new(mac_key, _MAC_CONTEXT + salt + nonce + ciphertext,
                    hashlib.sha256).digest()


def encrypt_with_passphrase(text: str, passphrase: str,
                            iterations: int = DEFAULT_ITERATIONS) -> str:
    """Sela `text` com `passphrase`; cada chamada produz um selo distinto."""
    if not passphrase:
        raise ValueError("A palavra-passe do selo não pode estar vazia.")
    if iterations < 1:
        raise ValueError("O número de iterações tem de ser positivo.")
    plaintext = text.encode("utf-8")
    salt = os.urandom(_SALT_LEN)
    nonce = os.urandom(_NONCE_LEN)
    enc_key, mac_key = _derive_keys(passphrase, salt, iterations)
    stream = _keystream(enc_key, nonce, len(plaintext))
    ciphertext = bytes(p ^ k for p, k in zip(plaintext, stream, strict=True))
    tag = _mac(mac_key, salt, nonce, ciphertext)
    payload = _MAGIC + struct.pack(">I", iterations) + salt + nonce + ciphertext + tag
    return SEAL_PREFIX + base64.b64encode(payload).decode("ascii")


def decrypt_with_passphrase(token: str, passphrase: str) -> str:
    """Abre um selo; palavra-passe errada ou adulteração levantam ValueError."""
    if not is_sealed_token(token):
        raise ValueError("Este texto não é uma mensagem selada do KRYPHRASIS (KRYPH1:).")
    try:
        payload = base64.b64decode(token.strip()[len(SEAL_PREFIX):], validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError(_ERROR) from exc
    header_len = len(_MAGIC) + 4 + _SALT_LEN + _NONCE_LEN
    if len(payload) < header_len + _TAG_LEN or not payload.startswith(_MAGIC):
        raise ValueError(_ERROR)
    offset = len(_MAGIC)
    (iterations,) = struct.unpack(">I", payload[offset:offset + 4])
    offset += 4
    salt = payload[offset:offset + _SALT_LEN]
    offset += _SALT_LEN
    nonce = payload[offset:offset + _NONCE_LEN]
    offset += _NONCE_LEN
    ciphertext = payload[offset:-_TAG_LEN]
    tag = payload[-_TAG_LEN:]
    if iterations < 1:
        raise ValueError(_ERROR)
    enc_key, mac_key = _derive_keys(passphrase, salt, iterations)
    expected = _mac(mac_key, salt, nonce, ciphertext)
    if not hmac.compare_digest(expected, tag):
        raise ValueError(_ERROR)
    stream = _keystream(enc_key, nonce, len(ciphertext))
    plaintext = bytes(c ^ k for c, k in zip(ciphertext, stream, strict=True))
    try:
        return plaintext.decode("utf-8")
    except UnicodeDecodeError as exc:  # pragma: no cover - MAC já protegeu
        raise ValueError(_ERROR) from exc
