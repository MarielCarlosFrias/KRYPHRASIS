"""Módulo Core do KRYPHRASIS."""

__version__ = "1.4.1"
from .cipher import (
    count_token_frequencies,
    decrypt_text_with_mapping,
    encrypt_text_with_mapping,
    generate_affine_mapping,
    generate_identity_mapping,
    generate_keyword_mapping,
    generate_random_mapping,
    guesses_from_known_plaintext,
    invert_mapping,
    strip_accents,
    suggest_frequency_guesses,
)
from .classical import (
    playfair_decrypt,
    playfair_encrypt,
    vigenere_decrypt,
    vigenere_encrypt,
)
from .constants import BASE_CHARS, CHAR_NAMES, RANDOM_SYMBOLS_POOL, WHITESPACE_ESCAPE_PREFIX
from .i18n import get_language, set_language, tr
from .secure_cipher import (
    decrypt_with_passphrase,
    encrypt_with_passphrase,
    is_sealed_token,
    passphrase_strength,
)
from .solver import guess_confidence, solve_substitution, solve_with_confidence
from .validator import ValidationResult, inspect_mapping

__all__ = [
    "BASE_CHARS",
    "CHAR_NAMES",
    "RANDOM_SYMBOLS_POOL",
    "WHITESPACE_ESCAPE_PREFIX",
    "ValidationResult",
    "__version__",
    "count_token_frequencies",
    "decrypt_text_with_mapping",
    "decrypt_with_passphrase",
    "encrypt_text_with_mapping",
    "encrypt_with_passphrase",
    "generate_affine_mapping",
    "generate_identity_mapping",
    "generate_keyword_mapping",
    "generate_random_mapping",
    "get_language",
    "guess_confidence",
    "guesses_from_known_plaintext",
    "inspect_mapping",
    "invert_mapping",
    "is_sealed_token",
    "passphrase_strength",
    "playfair_decrypt",
    "playfair_encrypt",
    "set_language",
    "solve_substitution",
    "solve_with_confidence",
    "strip_accents",
    "suggest_frequency_guesses",
    "tr",
    "vigenere_decrypt",
    "vigenere_encrypt",
]
