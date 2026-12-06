"""Testes de fluxo de dados e operações da aplicação."""
import tempfile
import unittest
from pathlib import Path

from core.cipher import generate_random_mapping
from core.validator import inspect_mapping
from storage.alphabet_repository import AlphabetRepository


class TestAppFlow(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = Path(self.temp_dir.name) / "alfabetos_app_flow.json"
        self.repo = AlphabetRepository(self.file_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_full_alphabet_lifecycle(self):
        # 1. Carregamento inicial
        saved, active = self.repo.load()
        self.assertEqual(active, "Cifra inicial")
        self.assertIn("Cifra inicial", saved)

        # 2. Criação de novo alfabeto aleatório
        new_map = generate_random_mapping()
        val = inspect_mapping(new_map)
        self.assertTrue(val.is_valid)

        saved["Cifra Cripto"] = new_map
        self.repo.save(saved, "Cifra Cripto")

        # 3. Recarrega do disco
        reloaded_saved, reloaded_active = self.repo.load()
        self.assertEqual(reloaded_active, "Cifra Cripto")
        self.assertEqual(len(reloaded_saved), 2)

        # 4. Exportação e importação
        exported_json = AlphabetRepository.export_json("Cifra Cripto", new_map)
        name, imported_map = AlphabetRepository.import_json(exported_json)
        self.assertEqual(name, "Cifra Cripto")
        self.assertEqual(imported_map, new_map)

        # 5. Exclusão de alfabeto
        del saved["Cifra Cripto"]
        self.repo.save(saved, "Cifra inicial")
        final_saved, final_active = self.repo.load()
        self.assertNotIn("Cifra Cripto", final_saved)
        self.assertEqual(final_active, "Cifra inicial")


if __name__ == "__main__":
    unittest.main()
