"""Testes da localização PT/EN e da cobertura do catálogo."""

import ast
import unittest
from pathlib import Path

from core.i18n import CATALOG_EN, get_language, other_language, set_language, tr

ROOT = Path(__file__).resolve().parents[1]
ALLOWLIST = {"", "...", "→", "X", "KRYPHRASIS", "A / #"}


class LanguageStateTests(unittest.TestCase):
    def tearDown(self):
        set_language("pt")

    def test_english_translation_and_fallback(self):
        set_language("en")
        self.assertEqual(get_language(), "en")
        self.assertEqual(tr("Guardar"), "Save")
        self.assertEqual(tr("cadeia não catalogada"), "cadeia não catalogada")

    def test_portuguese_is_identity(self):
        set_language("pt")
        self.assertEqual(tr("Guardar"), "Guardar")

    def test_unknown_language_falls_back_to_portuguese(self):
        self.assertEqual(set_language("xx"), "pt")

    def test_other_language(self):
        self.assertEqual(other_language("pt"), "en")
        self.assertEqual(other_language("en"), "pt")

    def test_dynamic_patterns_translate(self):
        set_language("en")
        cases = {
            'Alfabeto "Um" guardado e ativo': 'Alphabet "Um" saved and active',
            "Modelo César (+3) aplicado e guardado": "Caesar (+3) model applied and saved",
            "3 solved guesses automaticamente; reveja antes de confiar": "3 solved guesses automatically; review before trusting it",
            "Tokens cifrados repetidos: Δ, Ω": "Repeated cipher tokens: Δ, Ω",
            'O alfabeto "Um" contém texto inválido.': 'Alphabet "Um" contains invalid text.',
            "Exportar Alfabeto: Um": "Export Alphabet: Um",
            "Página 2/5": "Page 2/5",
            "Mapeamento válido (26 símbolos)": "Valid mapping (26 symbols)",
            "Não foi possível aceder à área de transferência: x": "Could not access the clipboard: x",
            "Palavra-passe incorreta ou mensagem selada adulterada.": "Incorrect passphrase or tampered sealed message.",
        }
        for source, expected in cases.items():
            with self.subTest(source=source):
                self.assertEqual(tr(source), expected)

    def test_patterns_do_not_apply_in_portuguese(self):
        set_language("pt")
        self.assertEqual(tr('Alfabeto "Um" apagado'), 'Alfabeto "Um" apagado')


class CatalogCoverageTests(unittest.TestCase):
    """Toda a string estática dos funnels de UI tem entrada no catálogo."""

    def test_static_funnel_strings_are_catalogued(self):
        funnel_first_arg = {
            "AppButton", "make_label", "make_wrapping_label",
            "show_info_dialog", "show_confirm_dialog", "show_input_dialog",
            "show_json_dialog", "show_file_picker",
        }
        missing: set[str] = set()
        paths = [*list((ROOT / "ui").rglob("*.py")), ROOT / "main.py"]
        for path in paths:
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                func = node.func
                name = func.attr if isinstance(func, ast.Attribute) else (
                    func.id if isinstance(func, ast.Name) else ""
                )
                candidates: list[str] = []
                if name in funnel_first_arg and node.args:
                    first = node.args[0]
                    if isinstance(first, ast.Constant) and isinstance(first.value, str):
                        candidates.append(first.value)
                if name == "AppTextInput":
                    for keyword in node.keywords:
                        if keyword.arg == "hint" and isinstance(
                            keyword.value, ast.Constant
                        ) and isinstance(keyword.value.value, str):
                            candidates.append(keyword.value.value)
                if name in ("AppPopup", "AppButton", "show_confirm_dialog"):
                    for keyword in node.keywords:
                        if keyword.arg in ("title", "confirm_text") and isinstance(
                            keyword.value, ast.Constant
                        ) and isinstance(keyword.value.value, str):
                            candidates.append(keyword.value.value)
                for candidate in candidates:
                    if (
                        candidate not in ALLOWLIST
                        and len(candidate) >= 2
                        and any(char.isalpha() for char in candidate)
                        and candidate not in CATALOG_EN
                    ):
                        missing.add(candidate)
        self.assertEqual(missing, set())


if __name__ == "__main__":
    unittest.main()
