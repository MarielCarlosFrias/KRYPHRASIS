"""Regressões de conflitos, formatos, Unicode e falhas de persistência."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from storage.alphabet_repository import (
    AlphabetRepository,
    StorageConflictError,
    UnsupportedStorageVersionError,
)


class AdvancedStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "alfabetos.json"
        self.repo = AlphabetRepository(self.path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def write_payload(self, payload):
        self.path.write_text(json.dumps(payload), encoding="utf-8")

    def test_stale_second_writer_is_rejected_without_lost_update(self):
        first = AlphabetRepository(self.path)
        second = AlphabetRepository(self.path)
        first.load()
        second.load()

        first.save({"Um": {"A": "1"}}, "Um")
        with self.assertRaises(StorageConflictError):
            second.save({"Dois": {"B": "2"}}, "Dois")

        saved, active = self.repo.load()
        self.assertEqual(active, "Um")
        self.assertEqual(saved, {"Um": {"A": "1"}})

    def test_simultaneous_writers_have_one_winner_and_one_explicit_conflict(self):
        first = AlphabetRepository(self.path)
        second = AlphabetRepository(self.path)
        first.load()
        second.load()
        barrier = threading.Barrier(3)
        outcomes = []

        def write(repo, name):
            barrier.wait()
            try:
                repo.save({name: {"A": name}}, name)
                outcomes.append(("saved", name))
            except StorageConflictError:
                outcomes.append(("conflict", name))

        threads = [
            threading.Thread(target=write, args=(first, "Um")),
            threading.Thread(target=write, args=(second, "Dois")),
        ]
        for thread in threads:
            thread.start()
        barrier.wait()
        for thread in threads:
            thread.join(timeout=10)
            self.assertFalse(thread.is_alive())

        self.assertEqual(sorted(status for status, _ in outcomes), ["conflict", "saved"])
        saved, _ = self.repo.load()
        self.assertEqual(len(saved), 1)

    def test_transient_read_failure_blocks_overwrite(self):
        self.write_payload({
            "version": 2,
            "active": "Precioso",
            "alphabets": {"Precioso": {"A": "X"}},
        })
        original = self.path.read_bytes()
        with patch("storage.alphabet_repository.Path.read_bytes", side_effect=OSError("falha")):
            self.repo.load()
        self.assertIn("protegidos", self.repo.last_load_error)
        with self.assertRaises(UnsupportedStorageVersionError):
            self.repo.save({"Cifra inicial": {}}, "Cifra inicial")
        self.assertEqual(self.path.read_bytes(), original)

    def test_unparseable_file_is_not_overwritten_by_default_state(self):
        self.path.write_text("JSON incompleto {", encoding="utf-8")
        original = self.path.read_bytes()
        self.repo.load()
        with self.assertRaises(UnsupportedStorageVersionError):
            self.repo.save({"Cifra inicial": {}}, "Cifra inicial")
        self.assertEqual(self.path.read_bytes(), original)

    def test_future_local_version_is_read_only_and_unchanged(self):
        self.write_payload({
            "version": 999,
            "future_critical": {"keep": True},
            "active": "Nova",
            "alphabets": {"Nova": {"A": "X"}},
        })
        original = self.path.read_bytes()
        saved, active = self.repo.load()
        self.assertEqual(active, "Nova")
        self.assertIn("protegido", self.repo.last_load_error)
        with self.assertRaises(UnsupportedStorageVersionError):
            self.repo.save(saved, active)
        self.assertEqual(self.path.read_bytes(), original)

    def test_active_name_is_normalized_on_local_load(self):
        self.write_payload({
            "active": " Foo ",
            "alphabets": {"Bar": {"B": "2"}, " Foo ": {"A": "1"}},
        })
        _, active = self.repo.load()
        self.assertEqual(active, "Foo")

    def test_active_name_is_normalized_on_backup(self):
        raw = json.dumps({
            "active": " Foo ",
            "alphabets": {"Bar": {"B": "2"}, " Foo ": {"A": "1"}},
        })
        _, active, _ = AlphabetRepository.import_full_backup_data(raw)
        self.assertEqual(active, "Foo")

    def test_full_backup_roundtrip_preserves_invalid_drafts(self):
        collection = {
            "Duplicado": {"A": "X", "B": "X"},
            "Vazio": {},
        }
        raw = AlphabetRepository.export_full_backup(collection, "Vazio")
        restored, active, _ = AlphabetRepository.import_full_backup_data(raw)
        self.assertEqual(restored, collection)
        self.assertEqual(active, "Vazio")

    def test_individual_export_rejects_states_import_would_reject(self):
        for mapping in ({}, {"A": "X", "B": "X"}):
            with self.subTest(mapping=mapping):
                with self.assertRaises(ValueError):
                    AlphabetRepository.export_json("Inválido", mapping)

    def test_local_load_preserves_invalid_draft_for_later_correction(self):
        self.write_payload({
            "active": "Rascunho",
            "alphabets": {"Rascunho": {"A": "X", "B": "X"}},
        })
        saved, active = self.repo.load()
        self.assertEqual(active, "Rascunho")
        self.assertEqual(saved["Rascunho"], {"A": "X", "B": "X"})
        self.assertIsNone(self.repo.last_load_error)

    def test_surrogate_import_is_rejected_before_persistence(self):
        payloads = (
            {"name": "\ud800", "mapping": {"A": "X"}},
            {"name": "Unicode", "mapping": {"\ud800": "X"}},
            {"name": "Unicode", "mapping": {"A": "\ud800"}},
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    AlphabetRepository.import_json(json.dumps(payload))

    def test_surrogate_backup_is_rejected(self):
        raw = json.dumps({"alphabets": {"Unicode": {"A": "\ud800"}}})
        with self.assertRaises(ValueError):
            AlphabetRepository.import_full_backup_data(raw)

    def test_local_surrogate_entry_is_reported_not_persisted(self):
        self.write_payload({
            "active": "Bom",
            "alphabets": {"Bom": {"A": "X"}, "Mau": {"A": "\ud800"}},
        })
        saved, active = self.repo.load()
        self.assertEqual(active, "Bom")
        self.assertNotIn("Mau", saved)
        self.assertIn("Mau", self.repo.last_load_error)

    def test_discarded_guesses_are_explicitly_reported(self):
        self.write_payload({
            "active": "A",
            "alphabets": {"A": {"A": "X"}},
            "guesses": {"A": {"X": None, "Y": "B"}, "Órfão": {"Z": "C"}},
        })
        self.repo.load()
        self.assertEqual(self.repo.saved_guesses, {"A": {"Y": "B"}})
        self.assertIn("palpite inválido", self.repo.last_load_error)
        self.assertIn("órfãos", self.repo.last_load_error)

    def test_individual_export_rejects_long_name(self):
        with self.assertRaises(ValueError):
            AlphabetRepository.export_json("N" * 81, {"A": "X"})

    def test_full_backup_accepts_legacy_long_name(self):
        name = "N" * 81
        raw = AlphabetRepository.export_full_backup({name: {"A": "X"}}, name)
        saved, active, _ = AlphabetRepository.import_full_backup_data(raw)
        self.assertEqual(active, name)
        self.assertIn(name, saved)

    def test_import_rejects_long_or_nontext_names(self):
        for name in ("x" * 81, 123):
            with self.subTest(name=name):
                raw = json.dumps({"name": name, "mapping": {"A": "X"}})
                with self.assertRaises(ValueError):
                    AlphabetRepository.import_json(raw)

    def test_atomic_failure_preserves_old_file_and_cleans_temporary(self):
        self.repo.save({"Antigo": {"A": "1"}}, "Antigo")
        original = self.path.read_bytes()
        with patch("storage.alphabet_repository.Path.replace", side_effect=OSError("falha")):
            with self.assertRaises(IOError):
                self.repo.save({"Novo": {"B": "2"}}, "Novo")
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(list(self.path.parent.glob("*.tmp")), [])

    def test_partially_discarded_data_is_read_only_until_explicit_restore(self):
        self.write_payload({
            "active": "Bom",
            "alphabets": {
                "Bom": {"A": "X"},
                "Mau": {"A": None, "B": "valor que não pode ser perdido"},
            },
            "guesses": {"Bom": {"X": None}},
        })
        original = self.path.read_bytes()
        saved, active = self.repo.load()

        self.assertEqual(active, "Bom")
        self.assertEqual(saved, {"Bom": {"A": "X"}})
        self.assertIn("Mau", self.repo.last_load_error)
        with self.assertRaises(UnsupportedStorageVersionError):
            self.repo.save(saved, active, self.repo.saved_guesses)
        self.assertEqual(self.path.read_bytes(), original)

        self.repo.save(
            {"Recuperado": {"A": "Y"}},
            "Recuperado",
            allow_unsupported=True,
        )
        restored, active = self.repo.load()
        self.assertEqual(restored, {"Recuperado": {"A": "Y"}})
        self.assertEqual(active, "Recuperado")
        self.assertIsNone(self.repo.last_load_error)

    def test_explicit_restore_can_replace_future_version(self):
        self.write_payload({
            "version": 999,
            "future_critical": {"keep": True},
            "active": "Nova",
            "alphabets": {"Nova": {"A": "X"}},
        })
        self.repo.load()
        self.repo.save(
            {"Restaurado": {"B": "Y"}},
            "Restaurado",
            allow_unsupported=True,
        )
        saved, active = self.repo.load()
        self.assertEqual(active, "Restaurado")
        self.assertEqual(saved, {"Restaurado": {"B": "Y"}})
        self.assertIsNone(self.repo.last_load_error)
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(payload["version"], 2)

    def test_backup_rejects_boolean_version(self):
        raw = json.dumps({"version": True, "alphabets": {"A": {"A": "X"}}})
        with self.assertRaises(ValueError):
            AlphabetRepository.import_full_backup_data(raw)


if __name__ == "__main__":
    unittest.main()
