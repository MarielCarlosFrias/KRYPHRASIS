"""Cobertura avançada de Unicode, compatibilidade e geração de alfabetos."""
import unittest

from core.cipher import (
    count_token_frequencies,
    decrypt_text_with_mapping,
    encrypt_text_with_mapping,
    generate_identity_mapping,
    generate_random_mapping,
)
from core.constants import CASE_ESCAPE_MARKER
from core.validator import inspect_mapping


class AdvancedCipherTests(unittest.TestCase):
    def setUp(self):
        self.mapping = generate_identity_mapping()
        self.reverse = {value: key for key, value in self.mapping.items()}

    def assertRoundTrip(self, text):
        encrypted = encrypt_text_with_mapping(self.mapping, text)
        self.assertEqual(decrypt_text_with_mapping(encrypted, self.reverse), text)
        return encrypted

    def test_mixed_case_roundtrip(self):
        for text in (
            "Mundo",
            "Frases Secretas",
            "Caixa d’Água",
            "minúsculas e MAIÚSCULAS",
            "AbaCaDaBra",
        ):
            with self.subTest(text=text):
                self.assertRoundTrip(text)

    def test_reserved_markers_whitespace_and_emoji_roundtrip(self):
        encrypted = self.assertRoundTrip("␞ ␟ \n\t / 😀")
        self.assertNotIn(" ␞ ", encrypted)

    def test_lowercase_metadata_is_only_added_when_needed(self):
        encrypted = encrypt_text_with_mapping(self.mapping, "Aa")
        first, second = encrypted.split()
        self.assertEqual(first, "A")
        self.assertEqual(second, f"A{CASE_ESCAPE_MARKER}1")

    def test_legacy_uppercase_ciphertext_remains_readable(self):
        self.assertEqual(decrypt_text_with_mapping("A B C / D", self.reverse), "ABC D")

    def test_casefold_variants_are_rejected_together(self):
        self.assertFalse(inspect_mapping({"ß": "X", "SS": "Y"}).is_valid)
        self.assertFalse(inspect_mapping({"ß": "X", "ẞ": "Y"}).is_valid)

    def test_unicode_expansions_do_not_lose_source_text(self):
        for text in ("ß", "ẞ", "SS", "Ss", "ss"):
            with self.subTest(text=text):
                encrypted = encrypt_text_with_mapping({"ß": "X"}, text)
                self.assertEqual(decrypt_text_with_mapping(encrypted, {"X": "ß"}), text)

    def test_casefold_ligature_match_is_lossless(self):
        encrypted = encrypt_text_with_mapping({"ﬃ": "X"}, "FFI")
        self.assertEqual(decrypt_text_with_mapping(encrypted, {"X": "ﬃ"}), "FFI")

    def test_polygram_mixed_case_roundtrip(self):
        mapping = {"AB": "X", "A": "Y", "B": "Z"}
        reverse = {value: key for key, value in mapping.items()}
        for text in ("AB", "Ab", "aB", "ab", "ABa"):
            with self.subTest(text=text):
                encrypted = encrypt_text_with_mapping(mapping, text)
                self.assertEqual(decrypt_text_with_mapping(encrypted, reverse), text)

    def test_frequency_analysis_groups_case_metadata(self):
        frequencies = count_token_frequencies(f"A A{CASE_ESCAPE_MARKER}1 B A")
        self.assertEqual(frequencies, [("A", 3), ("B", 1)])

    def test_case_metadata_can_be_used_with_manual_guesses(self):
        encrypted = f"X{CASE_ESCAPE_MARKER}1 X"
        self.assertEqual(decrypt_text_with_mapping(encrypted, {"X": "A"}), "aA")

    def test_exact_manual_guess_precedes_literal_escape(self):
        self.assertEqual(decrypt_text_with_mapping("␟41", {"␟41": "Z"}), "Z")
        self.assertEqual(decrypt_text_with_mapping("␟20", {"␟20": "Z"}), "Z")
        self.assertEqual(decrypt_text_with_mapping("␟41", {}), "A")

    def test_case_mask_has_no_arbitrary_length_limit(self):
        size = 17000
        source = "A" * size
        plain = "a" * size
        encrypted = encrypt_text_with_mapping({source: "X"}, plain)
        self.assertEqual(decrypt_text_with_mapping(encrypted, {"X": source}), plain)

    def test_invalid_case_and_literal_markers_remain_literal(self):
        self.assertEqual(decrypt_text_with_mapping("␟GG ␟110000 ␟D800", {}), "␟GG␟110000␟D800")
        self.assertEqual(decrypt_text_with_mapping(f"X{CASE_ESCAPE_MARKER}Z", {"X": "A"}), f"X{CASE_ESCAPE_MARKER}Z")

    def test_surrogates_are_not_valid_alphabet_text(self):
        self.assertFalse(inspect_mapping({"A": "\ud800"}).is_valid)
        self.assertFalse(inspect_mapping({"\udfff": "X"}).is_valid)

    def test_adversarial_random_pool_still_generates_valid_mapping(self):
        chars = [f"K{index}" for index in range(400)]
        pool = ["␟20", " ", CASE_ESCAPE_MARKER, "\ud800", "OK", "OK"]
        mapping = generate_random_mapping(chars, pool)
        self.assertEqual(len(mapping), len(chars))
        self.assertEqual(len(set(mapping.values())), len(chars))
        self.assertTrue(inspect_mapping(mapping).is_valid)

    def test_generators_deduplicate_casefold_source_keys(self):
        for generator in (generate_random_mapping, generate_identity_mapping):
            with self.subTest(generator=generator.__name__):
                mapping = generator(["A", "a", "B"])
                self.assertEqual(len(mapping), 2)
                self.assertTrue(inspect_mapping(mapping).is_valid)

    def test_identity_escapes_reserved_source_token(self):
        mapping = generate_identity_mapping(["␟20", CASE_ESCAPE_MARKER, " "])
        self.assertTrue(inspect_mapping(mapping).is_valid)
        self.assertEqual(len(set(mapping.values())), 3)

    def test_empty_generator_input_is_not_replaced_by_default_alphabet(self):
        self.assertEqual(generate_identity_mapping([]), {})
        self.assertEqual(generate_random_mapping([]), {})



    def test_every_unmapped_character_is_escaped_not_shown(self):
        """Nada do texto original pode aparecer em claro dentro da cifra."""
        mapping = generate_identity_mapping()
        reverse = {value: key for key, value in mapping.items()}
        for text in ("ação 100%", "Olá 😀", "你好", "custo: 5€"):
            with self.subTest(text=text):
                encrypted = encrypt_text_with_mapping(mapping, text)
                # Os caracteres sem mapeamento desaparecem do texto cifrado.
                for char in text:
                    if char.isascii() and (char.isalnum() or char == " "):
                        continue
                    self.assertNotIn(char, encrypted)
                self.assertEqual(decrypt_text_with_mapping(encrypted, reverse), text)

    def test_unmapped_characters_do_not_break_frequency_analysis(self):
        mapping = generate_identity_mapping()
        encrypted = encrypt_text_with_mapping(mapping, "AÇÃO AÇÃO")
        frequencies = count_token_frequencies(encrypted)
        # Os escapes de caracteres únicos contam como tokens próprios e estáveis.
        self.assertTrue(frequencies)
        for _token, count in frequencies:
            self.assertGreaterEqual(count, 1)


if __name__ == "__main__":
    unittest.main()
