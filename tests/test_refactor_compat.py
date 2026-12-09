"""Testes da extração do autosave, do app_state e da compatibilidade."""

import json
import re
import unittest
from pathlib import Path

from core.constants import SECURITY_NOTICE
from storage.alphabet_repository import (
    ACCEPTED_BACKUP_TYPES,
    BACKUP_TYPE,
    AlphabetRepository,
)
from storage.app_state import build_snapshot, unique_alphabet_name, validate_alphabet_name
from storage.autosave_coordinator import AUTOSAVE_DEBOUNCE, AutosaveCoordinator


class FakeEvent:
    def __init__(self):
        self.cancelled = False

    def cancel(self):
        self.cancelled = True


class CoordinatorTests(unittest.TestCase):
    def test_mark_dirty_increments_revision_and_resets_retry(self):
        coordinator = AutosaveCoordinator()
        coordinator.retry_delay = 8.0
        coordinator.error_active = True
        coordinator.mark_dirty()
        self.assertEqual(coordinator.revision, 1)
        self.assertTrue(coordinator.dirty)
        self.assertEqual(coordinator.retry_delay, 0.8)
        self.assertFalse(coordinator.error_active)

    def test_mark_dirty_without_increment_keeps_revision(self):
        coordinator = AutosaveCoordinator()
        coordinator.mark_dirty(increment=False)
        self.assertEqual(coordinator.revision, 0)
        self.assertTrue(coordinator.dirty)

    def test_retry_backoff_is_capped(self):
        coordinator = AutosaveCoordinator()
        for _ in range(10):
            coordinator.grow_retry()
        self.assertLessEqual(coordinator.retry_delay, 8.0)

    def test_schedule_and_cancel(self):
        coordinator = AutosaveCoordinator()
        scheduled = []

        def fake_schedule_once(callback, delay):
            event = FakeEvent()
            scheduled.append((callback, delay, event))
            return event

        coordinator.schedule(fake_schedule_once, lambda _dt: None)
        self.assertEqual(scheduled[0][1], AUTOSAVE_DEBOUNCE)
        first_event = scheduled[0][2]
        coordinator.cancel_scheduled()
        self.assertTrue(first_event.cancelled)
        self.assertIsNone(coordinator.event)

    def test_schedule_retry_uses_current_delay_then_grows(self):
        coordinator = AutosaveCoordinator()
        delays = []

        def fake_schedule_once(_callback, delay):
            delays.append(delay)
            return FakeEvent()

        coordinator.schedule_retry(fake_schedule_once, lambda _dt: None)
        self.assertEqual(delays, [0.8])
        self.assertGreater(coordinator.retry_delay, 0.8)

    def test_submit_runs_save_and_records_revision(self):
        coordinator = AutosaveCoordinator()
        coordinator.revision = 3
        calls = []

        def save(value):
            calls.append(value)
            return value * 2

        future = coordinator.submit(save, (21,), lambda _f: None)
        self.assertEqual(future.result(timeout=5), 42)
        self.assertEqual(calls, [21])
        self.assertEqual(coordinator.write_revision, 3)
        coordinator.shutdown()
        self.assertTrue(coordinator.stopping)
        self.assertIsNone(coordinator.executor)


class AppStateTests(unittest.TestCase):
    def test_snapshot_is_isolated_from_live_state(self):
        mapping = {"A": "X"}
        snapshot = build_snapshot(
            saved_alphabets={"Um": mapping}, saved_guesses={},
            active="Um", mapping=mapping, guesses={}, prefs={},
            dirty=True, revision=2,
        )
        mapping["A"] = "Z"
        self.assertEqual(snapshot["mapping"], {"A": "X"})
        self.assertEqual(snapshot["revision"], 2)

    def test_validate_and_unique_names(self):
        self.assertIsNotNone(validate_alphabet_name(""))
        self.assertIsNotNone(validate_alphabet_name("x" * 81))
        self.assertIsNone(validate_alphabet_name("Valido"))
        self.assertEqual(unique_alphabet_name("Base", {"Base": {}}), "Base (2)")
        long_name = unique_alphabet_name("x" * 100, {})
        self.assertLessEqual(len(long_name), 80)


class BackupCompatTests(unittest.TestCase):
    def test_export_uses_canonical_type(self):
        raw = AlphabetRepository.export_full_backup({"Um": {"A": "1"}}, "Um", {})
        self.assertEqual(json.loads(raw)["type"], BACKUP_TYPE)
        self.assertIn(BACKUP_TYPE, ACCEPTED_BACKUP_TYPES)

    def test_import_accepts_legacy_type(self):
        payload = {
            "type": "secretspeaks_full_backup",
            "version": 2,
            "active": "Um",
            "alphabets": {"Um": {"A": "1"}},
        }
        saved, active, _guesses = AlphabetRepository.import_full_backup_data(
            json.dumps(payload)
        )
        self.assertEqual(active, "Um")
        self.assertEqual(saved["Um"], {"A": "1"})

    def test_security_notice_is_honest(self):
        self.assertIn("análise de frequências", SECURITY_NOTICE)
        self.assertIn("modo selado com palavra-passe", SECURITY_NOTICE)


class ClassifyImportTests(unittest.TestCase):
    def test_backup_alphabet_and_invalid(self):
        from storage.app_state import classify_import_text

        self.assertEqual(
            classify_import_text('{"alphabets": {"Um": {"A": "1"}}}'), "backup"
        )
        self.assertEqual(
            classify_import_text('{"type": "kryphrasis_full_backup", "alphabets": {}}'),
            "backup",
        )
        self.assertEqual(classify_import_text('{"name": "Um", "mapping": {"A": "1"}}'), "alphabet")
        self.assertEqual(classify_import_text('{"A": "1"}'), "alphabet")
        with self.assertRaises(ValueError):
            classify_import_text("isto não é json")


class VersionConsistencyTests(unittest.TestCase):
    def test_single_version_everywhere(self):
        from core import __version__

        root = Path(__file__).resolve().parents[1]
        pyproject = re.search(
            r'^version = "([^"]+)"', (root / "pyproject.toml").read_text(encoding="utf-8"),
            re.MULTILINE,
        )
        spec = re.search(
            r"^version = (.+)$", (root / "buildozer.spec").read_text(encoding="utf-8"),
            re.MULTILINE,
        )
        self.assertIsNotNone(pyproject)
        self.assertIsNotNone(spec)
        self.assertEqual(pyproject.group(1), __version__)
        self.assertEqual(spec.group(1).strip(), __version__)


if __name__ == "__main__":
    unittest.main()
