"""Testes unitários para encriptação, desencriptação e inversão de cifras."""
import unittest

from core.cipher import (
    count_token_frequencies,
    decrypt_text_with_mapping,
    encrypt_text_with_mapping,
    generate_atbash_mapping,
    generate_caesar_mapping,
    generate_identity_mapping,
    generate_random_mapping,
    invert_mapping,
    strip_accents,
)
from core.constants import BASE_CHARS, WHITESPACE_ESCAPE_PREFIX


class TestCipher(unittest.TestCase):
    def setUp(self):
        self.mapping = {
            "A": "Δ",
            "B": "Ω",
            "C": "Ψ",
            " ": "/",
            "!": "★"
        }
        self.reverse_mapping = {v: k for k, v in self.mapping.items()}

    def test_encrypt_basic(self):
        encrypted = encrypt_text_with_mapping(self.mapping, "ABC !")
        self.assertEqual(encrypted, "Δ Ω Ψ / ★")

    def test_decrypt_basic(self):
        decrypted = decrypt_text_with_mapping("Δ Ω Ψ / ★", self.reverse_mapping)
        self.assertEqual(decrypted, "ABC !")

    def test_encrypt_decrypt_roundtrip(self):
        text = "CAB"
        encrypted = encrypt_text_with_mapping(self.mapping, text)
        decrypted = decrypt_text_with_mapping(encrypted, self.reverse_mapping)
        self.assertEqual(decrypted, text)

    def test_strip_accents_portuguese(self):
        self.assertEqual(strip_accents("Ação rápida às 21h!"), "Acao rapida as 21h!")
        self.assertEqual(strip_accents("você é incrível"), "voce e incrivel")

    def test_encrypt_with_remove_accents(self):
        # 'AÇÃO' vira 'ACAO' -> 'Δ Ψ Δ O'
        mapping_full = dict(self.mapping)
        mapping_full["O"] = "⊙"
        encrypted = encrypt_text_with_mapping(mapping_full, "AÇÃO", remove_accents=True)
        self.assertEqual(encrypted, "Δ Ψ Δ ⊙")

    def test_count_token_frequencies(self):
        cipher_text = "Δ Ω Δ Ψ Δ Ω ★"
        freqs = count_token_frequencies(cipher_text)
        self.assertEqual(freqs[0], ("Δ", 3))
        self.assertEqual(freqs[1], ("Ω", 2))
        self.assertIn(("Ψ", 1), freqs)
        self.assertIn(("★", 1), freqs)

    def test_unmapped_characters_are_escaped_and_roundtrip(self):
        # Caracteres sem correspondência nunca aparecem em claro: saem como
        # escape reservado e voltam ao original na decifragem.
        encrypted = encrypt_text_with_mapping(self.mapping, "AXZ")
        self.assertEqual(encrypted, f"Δ {WHITESPACE_ESCAPE_PREFIX}58 {WHITESPACE_ESCAPE_PREFIX}5A")
        self.assertEqual(decrypt_text_with_mapping(encrypted, self.reverse_mapping), "AXZ")

    def test_unmapped_whitespace_escape(self):
        text = "A\nB"
        encrypted = encrypt_text_with_mapping(self.mapping, text)
        self.assertIn(f"{WHITESPACE_ESCAPE_PREFIX}A", encrypted)
        decrypted = decrypt_text_with_mapping(encrypted, self.reverse_mapping)
        self.assertEqual(decrypted, text)

    def test_invert_mapping_success(self):
        inverted = invert_mapping({"A": "1", "B": "2"})
        self.assertEqual(inverted, {"1": "A", "2": "B"})

    def test_invert_mapping_fails_on_duplicate(self):
        inverted = invert_mapping({"A": "1", "B": "1"})
        self.assertIsNone(inverted)

    def test_generate_random_mapping_covers_all_chars(self):
        mapping = generate_random_mapping()
        for char in BASE_CHARS:
            self.assertIn(char, mapping)
        self.assertEqual(len(set(mapping.values())), len(BASE_CHARS))

    def test_generate_identity_mapping(self):
        mapping = generate_identity_mapping(["A", "B", " "])
        self.assertEqual(mapping["A"], "A")
        self.assertEqual(mapping["B"], "B")
        self.assertEqual(mapping[" "], "/")

    def test_generate_caesar_mapping_rot13(self):
        mapping = generate_caesar_mapping(13, ["A", "N", "0", " "])
        self.assertEqual(mapping["A"], "N")
        self.assertEqual(mapping["N"], "A")
        self.assertEqual(mapping["0"], "3")
        self.assertEqual(mapping[" "], "/")

    def test_generate_atbash_mapping(self):
        mapping = generate_atbash_mapping(["A", "Z", "0", "9", " "])
        self.assertEqual(mapping["A"], "Z")
        self.assertEqual(mapping["Z"], "A")
        self.assertEqual(mapping["0"], "9")
        self.assertEqual(mapping["9"], "0")
        self.assertEqual(mapping[" "], "/")


if __name__ == "__main__":
    unittest.main()
