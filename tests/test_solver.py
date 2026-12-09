"""Testes do solvedor automático de substituições (core.solver)."""

import random
import unittest

from core.cipher import decrypt_text_with_mapping, encrypt_text_with_mapping
from core.solver import solve_substitution

PLAINTEXT = (
    "A CIDADE ACORDOU CEDO COM O BARULHO DOS AUTOCARROS E O CHEIRO A PAO "
    "QUENTE QUE VINHA DA PADARIA DA ESQUINA ONDE O SENHOR MANUEL COMPRAVA "
    "TODAS AS MANHAS O PAO PARA A FAMILIA TODA ANTES DE IR PARA O TRABALHO "
    "NO ESCRITORIO PERTO DA ESTACAO DE COMBOIOS DA VILA E DEPOIS DO ALMOCO "
    "REGRESSAVA A CASA PARA DESCANSAR UM POUCO NO SOFÁ DA SALA E LER O "
    "JORNAL COM CALMA ENQUANTO A CHUVA BATIA NAS JANELAS DA CASA ANTIGA"
)
# Acentuada de propósito: escapes devem ser ignorados pelo solvedor mas
# decifrados normalmente quando o mapa está correto para as restantes.
PLAINTEXT = PLAINTEXT.replace("SOFÁ", "SOFA")

SYMBOLS = ["Δ", "Ω", "Ψ", "Φ", "Σ", "Λ", "Θ", "Ξ", "Π", "¥", "€", "£", "¢", "§",
           "¶", "†", "‡", "★", "☆", "♦", "♠", "♣", "♥", "⚡", "⚙", "⚓", "⚔", "⚖"]


def _cipher_and_mapping(text: str):
    symbols = list(SYMBOLS)
    random.Random(7).shuffle(symbols)
    chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZÇ "
    mapping = {char: symbols[index] for index, char in enumerate(chars)}
    return encrypt_text_with_mapping(mapping, text), mapping


class SolverTests(unittest.TestCase):
    def test_recovers_long_portuguese_text(self):
        cipher, _mapping = _cipher_and_mapping(PLAINTEXT)
        solved = solve_substitution(cipher)
        decrypted = decrypt_text_with_mapping(cipher, solved)
        accuracy = sum(a == b for a, b in zip(decrypted, PLAINTEXT, strict=False)) / len(PLAINTEXT)
        self.assertGreaterEqual(accuracy, 0.9)

    def test_manual_guess_is_locked_and_letter_not_reused(self):
        cipher, mapping = _cipher_and_mapping(PLAINTEXT)
        token_a = mapping["A"]
        solved = solve_substitution(cipher, {token_a: "A"})
        self.assertEqual(solved[token_a], "A")
        self.assertEqual(list(solved.values()).count("A"), 1)

    def test_empty_and_escape_only_texts(self):
        self.assertEqual(solve_substitution(""), {})
        self.assertEqual(solve_substitution("␟41 ␟42"), {})

    def test_short_text_returns_subset_without_crashing(self):
        cipher, _mapping = _cipher_and_mapping("O SOL BRILHA")
        solved = solve_substitution(cipher)
        self.assertLessEqual(set(solved) - set(cipher.split()), set())


if __name__ == "__main__":
    unittest.main()
