"""Validação de alfabetos e correspondências de substituição."""
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache

from .constants import CASE_ESCAPE_MARKER, WHITESPACE_ESCAPE_PREFIX
from .i18n import tr


@dataclass
class ValidationResult:
    """Resultado da inspeção de um alfabeto secreto."""

    is_valid: bool
    errors: list[str] = field(default_factory=list)
    conflict_keys: set[str] = field(default_factory=set)
    mapped_count: int = 0

    @property
    def summary(self) -> str:
        """Mensagem resumida para exibição na interface."""
        if not self.is_valid:
            return "; ".join(tr(error) for error in self.errors)
        return f"Mapeamento válido ({self.mapped_count} símbolos)"


def contains_surrogate(value: str) -> bool:
    """Deteta código units isolados que não podem ser gravados em UTF-8."""
    return any(0xD800 <= ord(char) <= 0xDFFF for char in value)


@lru_cache(maxsize=4096)
def fold_source_key(value: str) -> str:
    """Caseless matching com equivalência canónica NFC/NFD partilhada."""
    normalized = unicodedata.normalize("NFC", value)
    return unicodedata.normalize("NFC", normalized.casefold())


def inspect_mapping(mapping: dict[str, str]) -> ValidationResult:
    """Analisa duplicados, ambiguidades do protocolo e Unicode inválido."""
    token_to_keys: dict[str, list[str]] = {}
    key_casefold_buckets: dict[str, list[str]] = {}
    malformed_keys: list[str] = []
    whitespace_only_tokens: list[str] = []
    invalid_unicode_keys: list[str] = []

    for raw_key, raw_value in mapping.items():
        key = str(raw_key)
        raw_token = str(raw_value)
        token = raw_token.strip()
        if raw_token and not token:
            whitespace_only_tokens.append(key)

        # Apenas o espaço simples é uma origem válida com whitespace.
        if not key or (key != " " and any(char.isspace() for char in key)):
            malformed_keys.append(key or "(vazio)")

        key_casefold_buckets.setdefault(fold_source_key(key), []).append(key)
        if contains_surrogate(key) or contains_surrogate(raw_token):
            invalid_unicode_keys.append(key or "(vazio)")

        if token:
            token_to_keys.setdefault(token, []).append(key)

    duplicate_tokens = [t for t, keys in token_to_keys.items() if len(keys) > 1]
    duplicate_keys = [keys for keys in key_casefold_buckets.values() if len(keys) > 1]
    spaced_tokens = [t for t in token_to_keys if any(char.isspace() for char in t)]
    reserved_tokens = [
        t
        for t in token_to_keys
        if t.startswith(WHITESPACE_ESCAPE_PREFIX) or CASE_ESCAPE_MARKER in t
    ]

    conflict_keys: set[str] = {k for t in duplicate_tokens for k in token_to_keys[t]}
    conflict_keys.update(k for t in spaced_tokens for k in token_to_keys[t])

    errors: list[str] = []
    if duplicate_keys:
        errors.append("Símbolos de origem repetidos (sem distinguir maiúsculas)")
        conflict_keys.update(k for keys in duplicate_keys for k in keys)

    if duplicate_tokens:
        tokens_preview = ", ".join(duplicate_tokens[:4])
        if len(duplicate_tokens) > 4:
            tokens_preview += "..."
        errors.append(f"Tokens cifrados repetidos: {tokens_preview}")

    if spaced_tokens:
        errors.append("Tokens cifrados não podem conter espaços internos")

    if reserved_tokens:
        errors.append(
            "Tokens não podem usar os códigos reservados "
            f"{WHITESPACE_ESCAPE_PREFIX} ou {CASE_ESCAPE_MARKER}"
        )
        conflict_keys.update(k for t in reserved_tokens for k in token_to_keys[t])

    if malformed_keys:
        errors.append("Símbolos de origem inválidos (vazios ou com espaços)")
        conflict_keys.update(malformed_keys)

    if whitespace_only_tokens:
        errors.append("Tokens cifrados não podem ser apenas espaços")
        conflict_keys.update(whitespace_only_tokens)

    if invalid_unicode_keys:
        errors.append("O alfabeto contém códigos Unicode inválidos para UTF-8")
        conflict_keys.update(invalid_unicode_keys)

    return ValidationResult(
        is_valid=not errors,
        errors=errors,
        conflict_keys=conflict_keys,
        mapped_count=len(token_to_keys),
    )
