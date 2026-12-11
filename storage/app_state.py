"""Helpers puros de estado da aplicação (snapshots, nomes, cópias).

Extraídos de `main.py` para poderem ser testados sem Kivy nem App: não
fazem I/O, não tocam em widgets e não dependem do relógio. O controlador
continua dono do estado vivo; estas funções apenas o copiam, validam e
propõem nomes únicos.
"""

import json
from datetime import datetime, timezone

from storage.alphabet_repository import ACCEPTED_BACKUP_TYPES

MAX_ALPHABET_NAME_LENGTH = 80


def classify_import_text(text: str) -> str:
    """Classifica um texto importado: "backup" (coleção) ou "alphabet".

    Levanta ValueError com mensagem legível se não for JSON válido.
    Selos KRYPH1: não são JSON e devem ser tratados antes, pela UI.
    """
    try:
        payload = json.loads(text)
    except (json.JSONDecodeError, TypeError) as exc:
        raise ValueError("O ficheiro não contém JSON válido.") from exc
    if isinstance(payload, dict) and (
        "alphabets" in payload or payload.get("type") in ACCEPTED_BACKUP_TYPES
    ):
        return "backup"
    return "alphabet"


def copy_collection(collection: dict[str, dict[str, str]]) -> dict[str, dict[str, str]]:
    """Cópia profunda (um nível) de alfabetos/palpites guardados."""
    return {name: dict(values) for name, values in collection.items()}


def build_snapshot(*, saved_alphabets: dict[str, dict[str, str]],
                   saved_guesses: dict[str, dict[str, str]],
                   active: str, mapping: dict[str, str],
                   guesses: dict[str, str], prefs: dict[str, object],
                   dirty: bool, revision: int,
                   metadata: dict[str, dict[str, str]] | None = None) -> dict[str, object]:
    """Fotografia completa do estado, para rollback em caso de falha."""
    return {
        "saved_alphabets": copy_collection(saved_alphabets),
        "saved_guesses": copy_collection(saved_guesses),
        "active": active,
        "mapping": dict(mapping),
        "guesses": dict(guesses),
        "prefs": dict(prefs),
        "dirty": dirty,
        "revision": revision,
        "metadata": {name: dict(entry) for name, entry in (metadata or {}).items()},
    }


SHARE_TEXT_EXTRA = "android.intent.extra.TEXT"


def shared_text_from_intent(intent) -> str:
    """Extrai o texto de um intent ACTION_SEND (ou "" se não houver).

    Aceita o objeto Java via pyjnius (`getStringExtra`) ou qualquer objeto
    com esse método — o que permite testar a lógica sem dispositivo.
    Nunca levanta: intent ausente/sem extra é apenas "nada partilhado".
    """
    if intent is None:
        return ""
    getter = getattr(intent, "getStringExtra", None)
    if not callable(getter):
        return ""
    try:
        value = getter(SHARE_TEXT_EXTRA)
    except Exception:
        return ""
    return str(value) if value else ""


def now_iso() -> str:
    """Instante atual UTC em ISO-8601 (segundos), para metadados."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def touch_metadata(metadata: dict[str, dict[str, str]], name: str) -> None:
    """Marca `name` como modificado agora (cria o registo se faltar)."""
    entry = dict(metadata.get(name, {}))
    entry.setdefault("created", now_iso())
    entry["modified"] = now_iso()
    metadata[name] = entry


MAX_HISTORY_ENTRIES = 20


def append_history(history: list[dict], kind: str, text: str,
                   alphabet: str = "") -> list[dict]:
    """Acrescenta uma entrada ao histórico (mais recente primeiro, teto fixo)."""
    entry = {"kind": kind, "text": text, "alphabet": alphabet, "ts": now_iso()}
    return [entry, *history][:MAX_HISTORY_ENTRIES]


def validate_alphabet_name(name: str) -> str | None:
    """Erro legível ou `None` se o nome for aceitável."""
    if not name:
        return "Escreva um nome para o alfabeto."
    if len(name) > MAX_ALPHABET_NAME_LENGTH:
        return "O nome do alfabeto deve ter no máximo 80 caracteres."
    return None


def unique_alphabet_name(base_name: str, existing: dict[str, object]) -> str:
    """Nome derivado sem colisão, respeitando o limite de comprimento."""
    suffix = 1
    while True:
        suffix_text = "" if suffix == 1 else f" ({suffix})"
        name = f"{base_name[:MAX_ALPHABET_NAME_LENGTH - len(suffix_text)]}{suffix_text}"
        if name not in existing:
            return name
        suffix += 1
