"""Contratos de persistência sem perdas nem importações assimétricas."""
import json
import tempfile
import unittest
from pathlib import Path

from storage.alphabet_repository import AlphabetRepository, UnsupportedStorageVersionError


class StorageContractTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "alfabetos.json"
        self.repo = AlphabetRepository(self.path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def write_payload(self, payload):
        self.path.write_text(json.dumps(payload), encoding="utf-8")

    def test_existing_file_without_alphabets_is_protected(self):
        self.write_payload({
            "version": 2,
            "active": "Precioso",
            "future_data": {"keep": True},
        })
        original = self.path.read_bytes()

        saved, active = self.repo.load()
        self.assertEqual(active, "Cifra inicial")
        self.assertIn("Cifra inicial", saved)
        self.assertIsNotNone(self.repo.last_load_error)
        with self.assertRaises(UnsupportedStorageVersionError):
            self.repo.save(saved, active)
        self.assertEqual(self.path.read_bytes(), original)

    def test_local_guesses_follow_normalized_alphabet_names(self):
        self.repo.save(
            {" Foo ": {"A": "X"}},
            " Foo ",
            {" Foo ": {"X": "A"}},
        )
        saved, active = self.repo.load()

        self.assertEqual(active, "Foo")
        self.assertEqual(saved, {"Foo": {"A": "X"}})
        self.assertEqual(self.repo.saved_guesses, {"Foo": {"X": "A"}})
        self.assertIsNone(self.repo.last_load_error)

    def test_backup_guesses_follow_normalized_alphabet_names(self):
        raw = AlphabetRepository.export_full_backup(
            {" Foo ": {"A": "X"}},
            " Foo ",
            {" Foo ": {"X": "A"}},
        )
        saved, active, guesses = AlphabetRepository.import_full_backup_data(raw)

        self.assertEqual(active, "Foo")
        self.assertEqual(saved, {"Foo": {"A": "X"}})
        self.assertEqual(guesses, {"Foo": {"X": "A"}})

    def test_duplicate_normalized_guess_collections_are_rejected(self):
        self.write_payload({
            "active": "Foo",
            "alphabets": {"Foo": {"A": "X"}},
            "guesses": {"Foo": {"X": "A"}, " Foo ": {"X": "B"}},
        })
        original = self.path.read_bytes()
        saved, active = self.repo.load()

        self.assertEqual(self.repo.saved_guesses, {})
        self.assertIn("normalizado", self.repo.last_load_error)
        with self.assertRaises(UnsupportedStorageVersionError):
            self.repo.save(saved, active)
        self.assertEqual(self.path.read_bytes(), original)

        raw = json.dumps({
            "alphabets": {"Foo": {"A": "X"}},
            "guesses": {"Foo": {"X": "A"}, " Foo ": {"X": "B"}},
        })
        with self.assertRaisesRegex(ValueError, "normalizado"):
            AlphabetRepository.import_full_backup_data(raw)

    def test_local_and_backup_preserve_empty_draft_tokens(self):
        raw_mapping = {"A": "", "B": "X", "C": "   "}
        expected = {"A": "", "B": "X", "C": ""}
        self.write_payload({
            "active": "Rascunho",
            "alphabets": {"Rascunho": raw_mapping},
        })
        saved, active = self.repo.load()
        self.assertEqual(active, "Rascunho")
        self.assertEqual(saved["Rascunho"], expected)
        self.assertIsNone(self.repo.last_load_error)

        self.repo.save(saved, active)
        reloaded, _ = self.repo.load()
        self.assertEqual(reloaded["Rascunho"], expected)

        raw = AlphabetRepository.export_full_backup({"Rascunho": raw_mapping}, "Rascunho")
        restored, active, _ = AlphabetRepository.import_full_backup_data(raw)
        self.assertEqual(active, "Rascunho")
        self.assertEqual(restored["Rascunho"], expected)

    def test_individual_export_rejects_empty_or_nontext_tokens(self):
        invalid_mappings = (
            {"A": ""},
            {"A": "X", "B": ""},
            {"A": "   "},
            {"A": None},
            {1: "X"},
        )
        for mapping in invalid_mappings:
            with self.subTest(mapping=mapping):
                with self.assertRaises(ValueError):
                    AlphabetRepository.export_json("Inválido", mapping)

    def test_individual_import_rejects_instead_of_dropping_empty_tokens(self):
        for mapping in ({"A": ""}, {"A": "X", "B": ""}, {"A": "   "}):
            with self.subTest(mapping=mapping):
                raw = json.dumps({"name": "Inválido", "mapping": mapping})
                with self.assertRaisesRegex(ValueError, "vazio"):
                    AlphabetRepository.import_json(raw)

    def test_import_rejects_every_nontext_falsy_name(self):
        for name in (0, False, [], {}):
            with self.subTest(name=name):
                raw = json.dumps({"name": name, "mapping": {"A": "X"}})
                with self.assertRaisesRegex(ValueError, "nome"):
                    AlphabetRepository.import_json(raw)

        for name in (None, "", "   "):
            with self.subTest(name=name):
                raw = json.dumps({"name": name, "mapping": {"A": "X"}})
                imported_name, _ = AlphabetRepository.import_json(raw)
                self.assertEqual(imported_name, "Alfabeto importado")


if __name__ == "__main__":
    unittest.main()
