"""Módulo Core do KRYPHRASIS."""

__version__ = "1.3.0"
from .cipher import (
    count_token_frequencies,
    decrypt_text_with_mapping,
    encrypt_text_with_mapping,
    generate_identity_mapping,
    generate_random_mapping,
    invert_mapping,
    strip_accents,
    suggest_frequency_guesses,
)
from .constants import BASE_CHARS, CHAR_NAMES, RANDOM_SYMBOLS_POOL, WHITESPACE_ESCAPE_PREFIX
from .i18n import get_language, set_language, tr
from .secure_cipher import decrypt_with_passphrase, encrypt_with_passphrase, is_sealed_token
from .solver import solve_substitution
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
    "generate_identity_mapping",
    "generate_random_mapping",
    "get_language",
    "inspect_mapping",
    "invert_mapping",
    "is_sealed_token",
    "set_language",
    "solve_substitution",
    "strip_accents",
    "suggest_frequency_guesses",
    "tr",
]
