"""Módulo Core do Frases Secretas."""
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
from .validator import ValidationResult, inspect_mapping

__all__ = [
    "BASE_CHARS",
    "CHAR_NAMES",
    "RANDOM_SYMBOLS_POOL",
    "WHITESPACE_ESCAPE_PREFIX",
    "ValidationResult",
    "inspect_mapping",
    "encrypt_text_with_mapping",
    "decrypt_text_with_mapping",
    "invert_mapping",
    "generate_random_mapping",
    "generate_identity_mapping",
    "strip_accents",
    "count_token_frequencies",
    "suggest_frequency_guesses",
]
