"""Testes de regressão para os defeitos encontrados na auditoria integral."""
import json
import tempfile
import unittest
from pathlib import Path

from core.cipher import (
    decrypt_text_with_mapping,
    encrypt_text_with_mapping,
    generate_identity_mapping,
    generate_random_mapping,
    invert_mapping,
)
from core.validator import inspect_mapping
from storage.alphabet_repository import AlphabetRepository


class CipherRegressions(unittest.TestCase):
    def test_unknown_character_equal_to_token_is_unambiguous(self):
        mapping = {"A": "X"}
        encrypted = encrypt_text_with_mapping(mapping, "AX")
        self.assertEqual(encrypted, "X ␟58")
        self.assertEqual(decrypt_text_with_mapping(encrypted, {"X": "A"}), "AX")

    def test_prefix_and_whitespace_roundtrip(self):
        mapping = {"A": "1"}
        plain = "␟ A\n\t1"
        encrypted = encrypt_text_with_mapping(mapping, plain)
        self.assertEqual(decrypt_text_with_mapping(encrypted, {"1": "A"}), plain)

    def test_longest_match_still_wins(self):
        mapping = {"A": "1", "AB": "2", "B": "3"}
        encrypted = encrypt_text_with_mapping(mapping, "ABa")
        self.assertEqual(encrypted, "2 1␞1")
        reverse = {value: key for key, value in mapping.items()}
        self.assertEqual(decrypt_text_with_mapping(encrypted, reverse), "ABa")

    def test_large_random_alphabet_has_unique_tokens(self):
        chars = [f"K{index}" for index in range(400)]
        mapping = generate_random_mapping(chars)
        self.assertEqual(len(mapping), 400)
        self.assertEqual(len(set(mapping.values())), 400)
        self.assertTrue(inspect_mapping(mapping).is_valid)

    def test_identity_with_slash_custom_character_is_valid(self):
        mapping = generate_identity_mapping([" ", "/"])
        self.assertNotEqual(mapping[" "], mapping["/"])
        self.assertTrue(inspect_mapping(mapping).is_valid)

    def test_invert_rejects_space_as_output_token(self):
        self.assertIsNone(invert_mapping({" ": "/"}))

    def test_invert_rejects_case_collisions(self):
        self.assertIsNone(invert_mapping({"A": "x", "B": "X"}))

    def test_validator_uses_same_unicode_rule_as_cipher(self):
        self.assertFalse(inspect_mapping({"ß": "X", "SS": "Y"}).is_valid)
        self.assertFalse(inspect_mapping({"ß": "X", "ẞ": "Y"}).is_valid)
        encrypted = encrypt_text_with_mapping({"ß": "X"}, "SS")
        self.assertEqual(decrypt_text_with_mapping(encrypted, {"X": "ß"}), "SS")

    def test_whitespace_only_token_is_invalid(self):
        self.assertFalse(inspect_mapping({"/": " "}).is_valid)


class StorageRegressions(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "alfabetos.json"
        self.repo = AlphabetRepository(self.path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_local_guesses_roundtrip(self):
        self.repo.save(
            {"Ativo": {"A": "X"}},
            "Ativo",
            {"Ativo": {"X": "A", "Y": "palavra"}},
        )
        saved, active = self.repo.load()
        self.assertEqual(active, "Ativo")
        self.assertEqual(saved["Ativo"], {"A": "X"})
        self.assertEqual(self.repo.saved_guesses["Ativo"]["Y"], "palavra")

    def test_version_one_file_remains_compatible(self):
        self.path.write_text(json.dumps({
            "version": 1,
            "active": "Antigo",
            "alphabets": {"Antigo": {"A": "1"}},
        }), encoding="utf-8")
        saved, active = self.repo.load()
        self.assertEqual(active, "Antigo")
        self.assertEqual(saved["Antigo"]["A"], "1")
        self.assertEqual(self.repo.saved_guesses, {})
        self.assertIsNone(self.repo.last_load_error)

    def test_partial_load_is_explicitly_reported(self):
        original = json.dumps({
            "active": "Bom",
            "alphabets": {"Bom": {"A": "1"}, "Mau": {"A": None}},
        })
        self.path.write_text(original, encoding="utf-8")
        saved, active = self.repo.load()
        self.assertEqual(active, "Bom")
        self.assertIn("Bom", saved)
        self.assertNotIn("Mau", saved)
        self.assertIn("Mau", self.repo.last_load_error)
        self.assertEqual(self.path.read_text(encoding="utf-8"), original)

    def test_duplicate_normalized_local_names_are_not_silent(self):
        self.path.write_text(json.dumps({
            "alphabets": {"Foo": {"A": "1"}, " Foo ": {"A": "2"}},
        }), encoding="utf-8")
        self.repo.load()
        self.assertIsNotNone(self.repo.last_load_error)

    def test_full_backup_preserves_guesses(self):
        raw = AlphabetRepository.export_full_backup(
            {"Ativo": {"A": "X"}},
            "Ativo",
            {"Ativo": {"X": "A"}},
        )
        saved, active, guesses = AlphabetRepository.import_full_backup_data(raw)
        self.assertEqual(active, "Ativo")
        self.assertEqual(saved["Ativo"], {"A": "X"})
        self.assertEqual(guesses["Ativo"]["X"], "A")

    def test_backup_rejects_malformed_guesses(self):
        raw = json.dumps({
            "type": "secretspeaks_full_backup",
            "version": 2,
            "alphabets": {"Ativo": {"A": "X"}},
            "guesses": {"Ativo": {"X": None}},
        })
        with self.assertRaises(ValueError):
            AlphabetRepository.import_full_backup_data(raw)

    def test_backup_rejects_unknown_envelope(self):
        base = {"alphabets": {"Ativo": {"A": "X"}}}
        with self.assertRaises(ValueError):
            AlphabetRepository.import_full_backup_data(json.dumps({**base, "type": "wrong"}))
        with self.assertRaises(ValueError):
            AlphabetRepository.import_full_backup_data(json.dumps({**base, "version": 999}))

    def test_backup_with_non_string_active_uses_first_alphabet(self):
        raw = json.dumps({
            "active": [],
            "alphabets": {"Primeiro": {"A": "X"}},
        })
        _, active, _ = AlphabetRepository.import_full_backup_data(raw)
        self.assertEqual(active, "Primeiro")


if __name__ == "__main__":
    unittest.main()
