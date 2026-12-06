"""Testes unitários para validação de mapeamentos e alfabetos."""
import unittest

from core.constants import WHITESPACE_ESCAPE_PREFIX
from core.validator import inspect_mapping


class TestValidator(unittest.TestCase):
    def test_valid_mapping(self):
        mapping = {"A": "α", "B": "β", "C": "γ"}
        res = inspect_mapping(mapping)
        self.assertTrue(res.is_valid)
        self.assertEqual(len(res.errors), 0)
        self.assertEqual(res.mapped_count, 3)

    def test_duplicate_tokens(self):
        mapping = {"A": "X", "B": "X", "C": "Z"}
        res = inspect_mapping(mapping)
        self.assertFalse(res.is_valid)
        self.assertIn("A", res.conflict_keys)
        self.assertIn("B", res.conflict_keys)
        self.assertTrue(any("repetidos" in err for err in res.errors))

    def test_spaced_tokens(self):
        mapping = {"A": "TOKEN COM ESPAÇO", "B": "OK"}
        res = inspect_mapping(mapping)
        self.assertFalse(res.is_valid)
        self.assertIn("A", res.conflict_keys)
        self.assertTrue(any("espaços" in err for err in res.errors))

    def test_reserved_whitespace_token(self):
        mapping = {"A": f"{WHITESPACE_ESCAPE_PREFIX}20", "B": "OK"}
        res = inspect_mapping(mapping)
        self.assertFalse(res.is_valid)
        self.assertIn("A", res.conflict_keys)

    def test_case_insensitive_duplicate_source_keys(self):
        mapping = {"a": "1", "A": "2"}
        res = inspect_mapping(mapping)
        self.assertFalse(res.is_valid)
        self.assertTrue(any("origem repetidos" in err for err in res.errors))


if __name__ == "__main__":
    unittest.main()
