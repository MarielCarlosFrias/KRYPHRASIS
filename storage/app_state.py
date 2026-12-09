"""Helpers puros de estado da aplicação (snapshots, nomes, cópias).

Extraídos de `main.py` para poderem ser testados sem Kivy nem App: não
fazem I/O, não tocam em widgets e não dependem do relógio. O controlador
continua dono do estado vivo; estas funções apenas o copiam, validam e
propõem nomes únicos.
"""

MAX_ALPHABET_NAME_LENGTH = 80


def copy_collection(collection: dict[str, dict[str, str]]) -> dict[str, dict[str, str]]:
    """Cópia profunda (um nível) de alfabetos/palpites guardados."""
    return {name: dict(values) for name, values in collection.items()}


def build_snapshot(*, saved_alphabets: dict[str, dict[str, str]],
                   saved_guesses: dict[str, dict[str, str]],
                   active: str, mapping: dict[str, str],
                   guesses: dict[str, str], prefs: dict[str, object],
                   dirty: bool, revision: int) -> dict[str, object]:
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
    }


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
