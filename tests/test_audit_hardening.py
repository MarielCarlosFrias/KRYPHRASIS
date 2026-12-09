"""Regressões das falhas confirmadas na auditoria de robustez adicional."""
import tempfile
import unicodedata
import unittest
from pathlib import Path
from unittest.mock import patch

import core.cipher as cipher
from core.cipher import (
    decrypt_text_with_mapping,
    encrypt_text_with_mapping,
    strip_accents,
)
from core.constants import CASE_ESCAPE_MARKER, WHITESPACE_ESCAPE_PREFIX
from core.validator import inspect_mapping
from storage.alphabet_repository import AlphabetRepository, UnsupportedStorageVersionError


class DuplicateJsonProtectionTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "duplicados.json"
        self.repo = AlphabetRepository(self.path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_local_duplicate_keys_are_reported_and_never_overwritten(self):
        payloads = (
            '{"active":"A","alphabets":{"A":{"A":"1"},"A":{"B":"2"}}}',
            '{"active":"A","alphabets":{"A":{"A":"1","A":"2"}}}',
            '{"active":"A","alphabets":{"A":{"A":"1"}},'
            '"guesses":{"A":{"X":"A","X":"B"}}}',
        )
        for raw in payloads:
            with self.subTest(raw=raw):
                self.path.write_text(raw, encoding="utf-8")
                saved, active = self.repo.load()
                self.assertEqual(active, "Cifra inicial")
                self.assertIn("Cifra inicial", saved)
                self.assertIn("aparece mais de uma vez", self.repo.last_load_error)
                with self.assertRaises(UnsupportedStorageVersionError):
                    self.repo.save(saved, active)
                self.assertEqual(self.path.read_text(encoding="utf-8"), raw)

    def test_extreme_json_nesting_is_a_controlled_read_only_error(self):
        raw = '{"alphabets":[]}'
        self.path.write_text(raw, encoding="utf-8")
        # O limite real varia por versão do Python; force a exceção para
        # verificar deterministicamente o contrato de proteção do ficheiro.
        with patch(
            "storage.alphabet_repository.json.loads",
            side_effect=RecursionError("limite do interpretador"),
        ):
            saved, active = self.repo.load()
        self.assertEqual(active, "Cifra inicial")
        self.assertIn("Cifra inicial", saved)
        self.assertIn("profundidade", self.repo.last_load_error)
        with self.assertRaises(UnsupportedStorageVersionError):
            self.repo.save(saved, active)
        self.assertEqual(self.path.read_text(encoding="utf-8"), raw)

    def test_individual_import_rejects_duplicate_envelope_and_mapping_keys(self):
        payloads = (
            '{"name":"Um","name":"Dois","mapping":{"A":"X"}}',
            '{"mapping":{"A":"X","A":"Y"}}',
        )
        for raw in payloads:
            with self.subTest(raw=raw):
                with self.assertRaisesRegex(ValueError, "aparece mais de uma vez"):
                    AlphabetRepository.import_json(raw)

    def test_full_backup_rejects_duplicate_keys(self):
        payloads = (
            '{"active":"A","alphabets":{"A":{"A":"1"},"A":{"B":"2"}}}',
            '{"active":"A","alphabets":{"A":{"A":"1"}},'
            '"guesses":{"A":{"X":"A"},"A":{"Y":"B"}}}',
        )
        for raw in payloads:
            with self.subTest(raw=raw):
                with self.assertRaisesRegex(ValueError, "aparece mais de uma vez"):
                    AlphabetRepository.import_full_backup_data(raw)


class UnicodeAndTokenContractTests(unittest.TestCase):
    def assertRoundTrip(self, mapping, plain):
        encrypted = encrypt_text_with_mapping(mapping, plain)
        reverse = {value.strip(): key for key, value in mapping.items()}
        self.assertEqual(decrypt_text_with_mapping(encrypted, reverse), plain)
        return encrypted

    def test_canonical_equivalence_is_validated_and_roundtrips_losslessly(self):
        self.assertFalse(inspect_mapping({"é": "X", "e\u0301": "Y"}).is_valid)
        for mapping, plain in (
            ({"é": "X"}, "e\u0301"),
            ({"éA": "X"}, "e\u0301a"),
            ({"e\u0301A": "X"}, "Éa"),
        ):
            with self.subTest(mapping=mapping, plain=plain):
                encrypted = self.assertRoundTrip(mapping, plain)
                self.assertTrue(encrypted.startswith(f"X{CASE_ESCAPE_MARKER}"))

    def test_starter_compositions_and_hangul_prefixes_match_in_nfd(self):
        for source, plain in (
            ("\u0b94", "\u0b92\u0bd7"),
            ("한", unicodedata.normalize("NFD", "한")),
            ("한", unicodedata.normalize("NFD", "한글")),
        ):
            with self.subTest(source=source, plain=plain):
                encrypted = self.assertRoundTrip({source: "X"}, plain)
                self.assertTrue(encrypted.startswith(f"X{CASE_ESCAPE_MARKER}NFD"))

    def test_composed_prefix_before_remaining_marks_is_encrypted(self):
        for source, raw_text in (
            ("â", unicodedata.normalize("NFD", "ấ")),
            ("ê", unicodedata.normalize("NFD", "ế")),
            ("ō", unicodedata.normalize("NFD", "ṓ")),
        ):
            with self.subTest(source=source, raw_text=raw_text):
                encrypted = self.assertRoundTrip({source: "X"}, raw_text)
                self.assertTrue(encrypted.startswith(f"X{CASE_ESCAPE_MARKER}NFD"))

    def test_tibetan_prefix_crosses_segments_without_skipping_marks(self):
        for source in ("\u0f43", "\u0f69"):
            plain = unicodedata.normalize("NFD", source) + "\u0301"
            with self.subTest(source=source):
                encrypted = self.assertRoundTrip({source: "X"}, plain)
                self.assertTrue(encrypted.startswith(f"X{CASE_ESCAPE_MARKER}"))

    def test_long_combining_sequence_has_bounded_prefix_work(self):
        plain = "A" + "\u0301" * 2000
        with patch("core.cipher.fold_source_key", wraps=cipher.fold_source_key) as folded:
            encrypted = encrypt_text_with_mapping({"A": "X"}, plain)
        self.assertLess(folded.call_count, 10000)
        self.assertTrue(encrypted.startswith("X "))
        self.assertEqual(decrypt_text_with_mapping(encrypted, {"X": "A"}), plain)

    def test_base_letter_still_matches_before_combining_mark(self):
        encrypted = self.assertRoundTrip({"A": "X"}, "A\u0301")
        # A marca combinante não tem correspondência e sai como escape reservado,
        # portanto também não aparece em claro no texto cifrado.
        self.assertEqual(encrypted, f"X {WHITESPACE_ESCAPE_PREFIX}301")

    def test_strip_accents_preserves_hangul_and_other_unaccented_text(self):
        for text in ("한", "한글 한", "한", "Æ Ø Ł 😀"):
            with self.subTest(text=text):
                self.assertEqual(strip_accents(text), text)
        self.assertEqual(strip_accents("Ação é"), "Acao e")

    def test_legacy_hex_masks_starting_with_c_or_d_remain_unambiguous(self):
        self.assertEqual(
            decrypt_text_with_mapping(
                f"X{CASE_ESCAPE_MARKER}D1", {"X": "ABCDEFGH"}
            ),
            "aBCDeFgh",
        )
        self.assertEqual(
            decrypt_text_with_mapping(f"X{CASE_ESCAPE_MARKER}C1", {"X": "AB"}),
            "aB",
        )

    def test_direct_reverse_uses_the_same_token_trimming_contract(self):
        mapping = {"A": " X "}
        encrypted = encrypt_text_with_mapping(mapping, "A")
        direct_reverse = {value: key for key, value in mapping.items()}
        self.assertEqual(decrypt_text_with_mapping(encrypted, direct_reverse), "A")
        self.assertEqual(
            decrypt_text_with_mapping("X", {" X ": "errado", "X": "A"}),
            "A",
        )


class AdditionalStorageSafetyTests(unittest.TestCase):
    def test_constructor_read_failure_blocks_direct_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "protegido.json"
            original = b'{"active":"A","alphabets":{"A":{"A":"X"}}}'
            path.write_bytes(original)
            with patch(
                "storage.alphabet_repository.Path.read_bytes",
                side_effect=OSError("falha transitória"),
            ):
                repo = AlphabetRepository(path)
            with self.assertRaises(UnsupportedStorageVersionError):
                repo.save({"Novo": {"B": "Y"}}, "Novo")
            self.assertEqual(path.read_bytes(), original)

    def test_full_backup_never_exports_orphan_guesses(self):
        with self.assertRaisesRegex(ValueError, "órfãos"):
            AlphabetRepository.export_full_backup(
                {"A": {"A": "X"}},
                "A",
                {"B": {"X": "A"}},
            )

    def test_save_rejects_states_that_load_would_discard(self):
        invalid_snapshots = (
            ({"A": {"A": "X"}}, "A", {"B": {"X": "A"}}),
            ({"Foo": {"A": "X"}, " Foo ": {"B": "Y"}}, "Foo", {}),
            ({"A": {"A": None}}, "A", {}),
            ({"A": {"A": "X"}}, "A", {"A": {"X": None}}),
            ({"A": {"A": "X"}}, "A", []),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "validado.json"
            repo = AlphabetRepository(path)
            for saved, active, guesses in invalid_snapshots:
                with self.subTest(saved=saved, guesses=guesses):
                    with self.assertRaises(ValueError):
                        repo.save(saved, active, guesses)
                    self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
