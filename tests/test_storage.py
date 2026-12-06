"""Testes unitários para o repositório de alfabetos."""
import json
import tempfile
import unittest
from pathlib import Path

from storage.alphabet_repository import AlphabetRepository


class TestAlphabetRepository(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = Path(self.temp_dir.name) / "alfabetos_test.json"
        self.repo = AlphabetRepository(self.file_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_load_non_existent_file_returns_defaults(self):
        saved, active = self.repo.load()
        self.assertIn("Cifra inicial", saved)
        self.assertEqual(active, "Cifra inicial")

    def test_save_and_load(self):
        data = {
            "Meu Alfabeto": {"A": "1", "B": "2"}
        }
        self.repo.save(data, "Meu Alfabeto")

        saved, active = self.repo.load()
        self.assertIn("Meu Alfabeto", saved)
        self.assertEqual(active, "Meu Alfabeto")
        self.assertEqual(saved["Meu Alfabeto"]["A"], "1")

    def test_load_corrupted_json_recovers_gracefully(self):
        self.file_path.write_text("ISSO NÃO É JSON VÁLIDO {", encoding="utf-8")
        saved, active = self.repo.load()
        self.assertIn("Cifra inicial", saved)
        self.assertEqual(active, "Cifra inicial")

    def test_export_and_import_json(self):
        original_map = {"A": "α", "B": "β"}
        exported = AlphabetRepository.export_json("Grego", original_map)

        name, imported_map = AlphabetRepository.import_json(exported)
        self.assertEqual(name, "Grego")
        self.assertEqual(imported_map, original_map)

    def test_full_backup_export_and_restore(self):
        collection = {
            "Alfa": {"A": "1", "B": "2"},
            "Beta": {"A": "9", "B": "8"},
        }
        backup_str = AlphabetRepository.export_full_backup(collection, "Beta")
        restored, active = AlphabetRepository.import_full_backup(backup_str)

        self.assertEqual(active, "Beta")
        self.assertIn("Alfa", restored)
        self.assertIn("Beta", restored)
        self.assertEqual(restored["Alfa"]["A"], "1")
        self.assertEqual(restored["Beta"]["A"], "9")

    def test_import_invalid_json_raises_error(self):
        invalid_json = json.dumps({"name": "Inv", "mapping": {"A": "X", "B": "X"}})
        with self.assertRaises(ValueError):
            AlphabetRepository.import_json(invalid_json)


if __name__ == "__main__":
    unittest.main()
