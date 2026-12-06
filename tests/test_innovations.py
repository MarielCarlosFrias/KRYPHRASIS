"""Testes das inovações de criptoanálise assistida."""
import unittest

from core.cipher import PORTUGUESE_FREQUENCY_ORDER, suggest_frequency_guesses


class FrequencySuggestionTests(unittest.TestCase):
    def test_frequency_order_preserves_manual_choices_and_used_letters(self):
        existing = {"X": "E", "ANTIGO": "palavra"}
        original = dict(existing)
        result = suggest_frequency_guesses(
            [("X", 12), ("Y", 8), ("Z", 3)], existing
        )
        self.assertEqual(existing, original)
        self.assertEqual(result["X"], "E")
        self.assertEqual(result["Y"], "A")
        self.assertEqual(result["Z"], "O")
        self.assertEqual(result["ANTIGO"], "palavra")

    def test_manual_letters_are_case_insensitive_for_uniqueness(self):
        result = suggest_frequency_guesses(
            [("X", 2), ("Y", 1)], {"USADO_A": "a", "USADO_E": "e"}
        )
        self.assertEqual(result["X"], "O")
        self.assertEqual(result["Y"], "S")

    def test_suggestions_cover_all_tokens_but_stop_after_unique_alphabet(self):
        frequencies = [(f"T{index}", 100 - index) for index in range(45)]
        result = suggest_frequency_guesses(frequencies)
        self.assertEqual(len(result), len(PORTUGUESE_FREQUENCY_ORDER))
        self.assertEqual(set(result.values()), set(PORTUGUESE_FREQUENCY_ORDER))
        self.assertNotIn("T44", result)

    def test_empty_frequencies_keep_existing_guesses(self):
        existing = {"X": "A"}
        self.assertEqual(suggest_frequency_guesses([], existing), existing)


if __name__ == "__main__":
    unittest.main()
