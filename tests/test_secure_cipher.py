"""Testes da cifragem autenticada com palavra-passe (core.secure_cipher)."""

import unittest

from core.secure_cipher import (
    decrypt_with_passphrase,
    encrypt_with_passphrase,
    is_sealed_token,
)

FAST = {"iterations": 2_000}
PASSPHRASE = "frase de teste longa e secreta"


class SecureCipherTests(unittest.TestCase):
    def test_roundtrip_unicode(self):
        token = encrypt_with_passphrase("Olá, segredo! ção, ␟ e emoji 🔒", PASSPHRASE, **FAST)
        self.assertTrue(is_sealed_token(token))
        self.assertEqual(decrypt_with_passphrase(token, PASSPHRASE),
                         "Olá, segredo! ção, ␟ e emoji 🔒")

    def test_each_seal_is_distinct(self):
        first = encrypt_with_passphrase("mesmo texto", PASSPHRASE, **FAST)
        second = encrypt_with_passphrase("mesmo texto", PASSPHRASE, **FAST)
        self.assertNotEqual(first, second)

    def test_wrong_passphrase_is_rejected(self):
        token = encrypt_with_passphrase("segredo", PASSPHRASE, **FAST)
        with self.assertRaises(ValueError):
            decrypt_with_passphrase(token, "palavra-passe errada")

    def test_tampered_token_is_rejected(self):
        token = encrypt_with_passphrase("segredo", PASSPHRASE, **FAST)
        replacement = "A" if token[20] != "A" else "B"
        tampered = token[:20] + replacement + token[21:]
        with self.assertRaises(ValueError):
            decrypt_with_passphrase(tampered, PASSPHRASE)

    def test_non_sealed_text_is_rejected(self):
        self.assertFalse(is_sealed_token("texto normal cifrado"))
        with self.assertRaises(ValueError):
            decrypt_with_passphrase("texto normal", PASSPHRASE)

    def test_empty_passphrase_and_text(self):
        with self.assertRaises(ValueError):
            encrypt_with_passphrase("segredo", "", **FAST)
        token = encrypt_with_passphrase("", PASSPHRASE, **FAST)
        self.assertEqual(decrypt_with_passphrase(token, PASSPHRASE), "")


if __name__ == "__main__":
    unittest.main()
