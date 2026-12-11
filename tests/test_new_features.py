"""Testes das funcionalidades adicionadas: KRYPH2, clássicas, solver EN,
CLI, metadados e cofre cifrado em repouso."""

import json
import random
import tempfile
import unittest
from pathlib import Path

from core.cipher import (
    encrypt_text_with_mapping,
    generate_affine_mapping,
    generate_keyword_mapping,
    guesses_from_known_plaintext,
)
from core.classical import (
    playfair_decrypt,
    playfair_encrypt,
    playfair_square,
    vigenere_decrypt,
    vigenere_encrypt,
)
from core.secure_cipher import (
    _aead_decrypt,
    _aead_encrypt,
    decrypt_with_passphrase,
    encrypt_with_passphrase,
    is_sealed_token,
    passphrase_strength,
)
from core.solver import guess_confidence, solve_substitution
from core.validator import inspect_mapping as _inspect
from storage.alphabet_repository import AlphabetRepository
from storage.app_state import append_history

FAST = {"iterations": 2_000}
PASSPHRASE = "frase de teste longa e secreta"


class Kryph2Tests(unittest.TestCase):
    def test_rfc8439_aead_vector(self):
        key = bytes.fromhex("808182838485868788898a8b8c8d8e8f909192939495969798999a9b9c9d9e9f")
        nonce = bytes.fromhex("070000004041424344454647")
        aad = bytes.fromhex("50515253c0c1c2c3c4c5c6c7")
        plaintext = (
            b"Ladies and Gentlemen of the class of '99: If I could offer you "
            b"only one tip for the future, sunscreen would be it."
        )
        ciphertext, tag = _aead_encrypt(key, nonce, aad, plaintext)
        self.assertTrue(ciphertext.hex().startswith("d31a8d34648e60db7b86afbc53ef7ec2"))
        self.assertEqual(tag.hex(), "1ae10b594f09e26a7e902ecbd0600691")
        self.assertEqual(_aead_decrypt(key, nonce, aad, ciphertext, tag), plaintext)

    def test_default_token_is_kryph2_and_roundtrips(self):
        token = encrypt_with_passphrase("segredo ção 🔒", PASSPHRASE, **FAST)
        self.assertTrue(token.startswith("KRYPH2:"))
        self.assertTrue(is_sealed_token(token))
        self.assertEqual(decrypt_with_passphrase(token, PASSPHRASE), "segredo ção 🔒")

    def test_legacy_v1_still_opens(self):
        token = encrypt_with_passphrase("antigo", PASSPHRASE, version=1, **FAST)
        self.assertTrue(token.startswith("KRYPH1:"))
        self.assertEqual(decrypt_with_passphrase(token, PASSPHRASE), "antigo")

    def test_tampered_kryph2_rejected(self):
        token = encrypt_with_passphrase("segredo", PASSPHRASE, **FAST)
        tampered = token[:25] + ("A" if token[25] != "A" else "B") + token[26:]
        with self.assertRaises(ValueError):
            decrypt_with_passphrase(tampered, PASSPHRASE)

    def test_strength_labels(self):
        self.assertEqual(passphrase_strength("123456")[0], 0)
        self.assertEqual(passphrase_strength("aaaaaaa")[0], 0)
        self.assertEqual(passphrase_strength("correct horse battery staple 7!")[0], 4)
        self.assertEqual(passphrase_strength("")[0], 0)


class PresetMappingTests(unittest.TestCase):
    def test_keyword_mapping_is_valid_and_deterministic(self):
        mapping = generate_keyword_mapping("segredo")
        self.assertTrue(_inspect(mapping).is_valid)
        self.assertEqual(generate_keyword_mapping("SEGREDO"), mapping)
        # A primeira letra da palavra-chave abre o alfabeto cifrado.
        self.assertEqual(mapping["A"], "S")

    def test_keyword_without_letters_rejected(self):
        with self.assertRaises(ValueError):
            generate_keyword_mapping("123 !")

    def test_affine_roundtrip_and_validation(self):
        mapping = generate_affine_mapping(5, 8)
        self.assertTrue(_inspect(mapping).is_valid)
        # A -> (5*0+8) = I
        self.assertEqual(mapping["A"], "I")

    def test_affine_rejects_non_coprime(self):
        for a in (0, 2, 4, 6, 13, 26):
            with self.assertRaises(ValueError):
                generate_affine_mapping(a, 3)

    def test_known_plaintext_guesses(self):
        guesses = guesses_from_known_plaintext("Δ Ω Ψ Δ", "a b a a")
        self.assertEqual(guesses["Δ"], "A")  # primeiro par vence o conflito
        self.assertEqual(guesses["Ω"], "B")
        with self.assertRaises(ValueError):
            guesses_from_known_plaintext("Δ Ω", "a")


class ClassicalTests(unittest.TestCase):
    def test_vigenere_known_vector(self):
        self.assertEqual(vigenere_encrypt("ATTACKATDAWN", "LEMON"), "LXFOPVEFRNHR")
        self.assertEqual(vigenere_decrypt("LXFOPVEFRNHR", "LEMON"), "ATTACKATDAWN")

    def test_vigenere_preserves_case_and_non_letters(self):
        cipher = vigenere_encrypt("Ataque, às 9!", "sol")
        self.assertEqual(vigenere_decrypt(cipher, "sol"), "Ataque, às 9!")

    def test_vigenere_key_without_letters_rejected(self):
        with self.assertRaises(ValueError):
            vigenere_encrypt("texto", "123")

    def test_playfair_square_from_keyword(self):
        self.assertEqual(playfair_square("playfair example")[0], "PLAYF")

    def test_playfair_roundtrip_recovers_text(self):
        cipher = playfair_encrypt("hide the gold", "playfair example")
        recovered = playfair_decrypt(cipher, "playfair example").replace("X", "")
        self.assertEqual(recovered, "HIDETHEGOLD")

    def test_playfair_same_letter_pair_roundtrip(self):
        cipher = playfair_encrypt("balloon", "chave")
        self.assertEqual(len(cipher) % 2, 0)
        self.assertIn("L", playfair_decrypt(cipher, "chave"))


ENGLISH_PLAINTEXT = (
    "THE TOWN WOKE EARLY TO THE SOUND OF BUSES AND THE SMELL OF WARM BREAD "
    "COMING FROM THE BAKERY ON THE CORNER WHERE THE OLD MAN BOUGHT HIS "
    "BREAD EVERY MORNING BEFORE GOING TO WORK AT THE OFFICE NEAR THE "
    "STATION AND IN THE EVENING HE RETURNED HOME TO REST AND READ THE "
    "NEWSPAPER WHILE THE RAIN FELL AGAINST THE WINDOWS OF THE OLD HOUSE"
)


class SolverUpgradeTests(unittest.TestCase):
    def _cipher(self, text):
        symbols = ["Δ", "Ω", "Ψ", "Φ", "Σ", "Λ", "Θ", "Ξ", "Π", "¥", "€", "£",
                   "¢", "§", "¶", "†", "‡", "★", "☆", "♦", "♠", "♣", "♥", "⚡", "⚙", "⚓", "⚔", "⚖"]
        random.Random(3).shuffle(symbols)
        chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZÇ "
        mapping = {char: symbols[i] for i, char in enumerate(chars)}
        return encrypt_text_with_mapping(mapping, text), mapping

    def test_english_solver_recovers_text(self):
        cipher, _mapping = self._cipher(ENGLISH_PLAINTEXT)
        solved = solve_substitution(cipher, language="en")
        from core.cipher import decrypt_text_with_mapping

        decrypted = decrypt_text_with_mapping(cipher, solved)
        accuracy = sum(a == b for a, b in zip(decrypted, ENGLISH_PLAINTEXT, strict=False)) / len(ENGLISH_PLAINTEXT)
        self.assertGreaterEqual(accuracy, 0.85)

    def test_confidence_shape_and_range(self):
        cipher, mapping = self._cipher(ENGLISH_PLAINTEXT)
        reverse = {token: letter for letter, token in mapping.items()}
        confidence = guess_confidence(cipher, reverse, language="en")
        self.assertTrue(confidence)
        for token, value in confidence.items():
            self.assertIn(token, cipher.split())
            self.assertGreaterEqual(value, 0.05)
            self.assertLessEqual(value, 0.99)
        # Tokens frequentes (ex.: o espaço) têm confiança alta.
        space_token = mapping[" "]
        self.assertGreater(confidence[space_token], 0.5)


class CliTests(unittest.TestCase):
    def _run_cli(self, argv):
        import contextlib
        import io

        import cli

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(argv)
        return code, out.getvalue().strip(), err.getvalue()

    def test_caesar_and_vigenere_commands(self):
        code, out, _err = self._run_cli(["caesar", "3", "--text", "ATAQUE"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "D W D T X H")  # tokens da substituição, separados
        code, out, _err = self._run_cli(["vigenere", "--key", "lemon", "--text", "attackatdawn"])
        self.assertEqual((code, out), (0, "lxfopvefrnhr"))

    def test_seal_open_roundtrip_via_cli(self):
        code, sealed, _err = self._run_cli(
            ["seal", "--passphrase", PASSPHRASE, "--text", "segredo de teste"])
        self.assertEqual(code, 0)
        self.assertTrue(sealed.startswith("KRYPH2:"))
        code, opened, _err = self._run_cli(
            ["open", "--passphrase", PASSPHRASE, "--text", sealed])
        self.assertEqual((code, opened), (0, "segredo de teste"))

    def test_encrypt_decrypt_with_mapping_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            mapping_path = Path(tmp) / "mapa.json"
            mapping_path.write_text(json.dumps(
                {"name": "T", "mapping": generate_keyword_mapping("sol")}),
                encoding="utf-8")
            code, cipher, err = self._run_cli(
                ["encrypt", "--mapping", str(mapping_path), "--text", "ola mundo"])
            self.assertEqual(code, 0, err)
            code, plain, err = self._run_cli(
                ["decrypt", "--mapping", str(mapping_path), "--text", cipher])
            self.assertEqual((code, plain), (0, "ola mundo"))

    def test_validate_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text(json.dumps({"A": "X", "B": "X"}), encoding="utf-8")
            code, _out, _err = self._run_cli(["validate", str(bad)])
            self.assertEqual(code, 1)


class RepositoryUpgradeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "data.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_metadata_roundtrip(self):
        repo = AlphabetRepository(self.path)
        saved, active = repo.load()
        metadata = {active: {"created": "2026-01-01T10:00:00+00:00",
                             "modified": "2026-01-02T11:00:00+00:00"}}
        repo.save(saved, active, {}, {}, metadata=metadata)
        reloaded = AlphabetRepository(self.path)
        reloaded.load()
        self.assertEqual(reloaded.saved_metadata[active]["created"],
                         "2026-01-01T10:00:00+00:00")

    def test_encrypted_vault_roundtrip_and_wrong_passphrase(self):
        repo = AlphabetRepository(self.path)
        saved, active = repo.load()
        repo.enable_encryption(PASSPHRASE)
        repo.save(saved, active, {}, {"language": "pt"})
        raw = self.path.read_text(encoding="utf-8")
        self.assertIn("kryphrasis_encrypted_vault", raw)
        self.assertNotIn("Cifra inicial", raw)  # nada em claro

        locked = AlphabetRepository(self.path)
        locked_saved, _locked_active = locked.load()
        self.assertTrue(locked.needs_passphrase)
        self.assertEqual(set(locked_saved), {"Cifra inicial"})

        with self.assertRaises(ValueError):
            locked.unlock("passphrase errada qualquer")
        self.assertTrue(self.path.read_text(encoding="utf-8").startswith("{"))

        unlocked_saved, unlocked_active = locked.unlock(PASSPHRASE)
        self.assertEqual(unlocked_active, active)
        self.assertIn(active, unlocked_saved)
        # Continua cifrado em disco depois do desbloqueio.
        self.assertIn("kryphrasis_encrypted_vault",
                      self.path.read_text(encoding="utf-8"))

        locked.disable_encryption()
        locked.save(unlocked_saved, unlocked_active, {}, {})
        self.assertNotIn("kryphrasis_encrypted_vault",
                         self.path.read_text(encoding="utf-8"))

    def test_backup_metadata(self):
        repo = AlphabetRepository(self.path)
        saved, active = repo.load()
        text = AlphabetRepository.export_full_backup(
            saved, active, {},
            metadata={active: {"created": "2026-01-01T10:00:00+00:00"}})
        metadata = AlphabetRepository.import_backup_metadata(text)
        self.assertEqual(metadata[active]["created"], "2026-01-01T10:00:00+00:00")


class HistoryHelperTests(unittest.TestCase):
    def test_append_history_caps_and_orders(self):
        history = []
        for index in range(25):
            history = append_history(history, "cifrado", f"texto {index}")
        self.assertEqual(len(history), 20)
        self.assertEqual(history[0]["text"], "texto 24")
        self.assertIn("ts", history[0])


class ThemeTests(unittest.TestCase):
    def test_light_theme_and_font_scale(self):
        import importlib.util

        if importlib.util.find_spec("kivy") is None:
            self.skipTest("kivy não instalado neste ambiente (testado via UI/execução real)")
        from ui.theme import THEME, get_font_scale, set_font_scale, set_theme

        try:
            self.assertEqual(set_theme("light"), "light")
            self.assertNotEqual(THEME["bg_window"], (0.051, 0.067, 0.090, 1.0))
            self.assertEqual(set_theme("dark"), "dark")
            self.assertEqual(set_theme("bogus"), "dark")
            self.assertEqual(set_font_scale(1.15), 1.15)
            self.assertEqual(get_font_scale(), 1.15)
            self.assertEqual(set_font_scale(99), 1.5)
        finally:
            set_theme("dark")
            set_font_scale(1.0)


class QrTests(unittest.TestCase):
    def _libs_available(self):
        import importlib.util

        return all(importlib.util.find_spec(name) is not None
                   for name in ("segno", "zxingcpp", "PIL"))

    def test_qr_image_roundtrip(self):
        if not self._libs_available():
            self.skipTest("segno/zxing-cpp/Pillow não instalados neste ambiente")
        import io

        import segno

        from core.qr import decode_qr_from_image_bytes, qr_matrix

        content = '{"name": "TesteQR", "mapping": {"A": "Δ", "B": "Ω"}}'
        matrix = qr_matrix(content)
        self.assertTrue(matrix and matrix[0] and set(matrix[0]) <= {0, 1})
        buffer = io.BytesIO()
        segno.make(content, error="m").save(buffer, kind="png", scale=10, border=4)
        self.assertEqual(decode_qr_from_image_bytes(buffer.getvalue()), content)

    def test_qr_decode_rejects_blank_image(self):
        if not self._libs_available():
            self.skipTest("segno/zxing-cpp/Pillow não instalados neste ambiente")
        import io

        from PIL import Image

        from core.qr import decode_qr_from_image_bytes

        buffer = io.BytesIO()
        Image.new("RGB", (200, 200), "white").save(buffer, format="PNG")
        with self.assertRaises(ValueError):
            decode_qr_from_image_bytes(buffer.getvalue())

    def test_qr_cli_make_and_read(self):
        if not self._libs_available():
            self.skipTest("segno/zxing-cpp/Pillow não instalados neste ambiente")
        import contextlib
        import io

        import cli

        with tempfile.TemporaryDirectory() as tmp:
            out_path = str(Path(tmp) / "cod.png")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(
                    ["qr-make", "--text", "texto do qr", "--out", out_path]), 0)
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                self.assertEqual(cli.main(["qr-read", out_path]), 0)
            self.assertEqual(buffer.getvalue().strip(), "texto do qr")


class AndroidIntentTests(unittest.TestCase):
    def test_shared_text_from_fake_intent(self):
        from storage.app_state import SHARE_TEXT_EXTRA, shared_text_from_intent

        class FakeIntent:
            def __init__(self, value):
                self.value = value

            def getStringExtra(self, key):
                return self.value if key == SHARE_TEXT_EXTRA else None

        self.assertEqual(shared_text_from_intent(FakeIntent("cifrado Δ")), "cifrado Δ")
        self.assertEqual(shared_text_from_intent(FakeIntent(None)), "")
        self.assertEqual(shared_text_from_intent(None), "")
        self.assertEqual(shared_text_from_intent(object()), "")

    def test_intent_filters_xml_and_buildozer_wiring(self):
        import xml.etree.ElementTree as ET

        root = Path(__file__).resolve().parents[1]
        ns = "{http://schemas.android.com/apk/res/android}"
        tree = ET.parse(root / "intent_filters.xml")
        actions = [el.get(f"{ns}name") for el in tree.iter("action")]
        mime = [el.get(f"{ns}mimeType") for el in tree.iter("data")]
        self.assertIn("android.intent.action.SEND", actions)
        self.assertIn("text/plain", mime)
        spec = (root / "buildozer.spec").read_text(encoding="utf-8")
        self.assertIn("android.manifest.intent_filters = intent_filters.xml", spec)
        # O p4a insere o ficheiro no corpo do manifesto: declaração
        # <?xml?> a meio do documento tornaria o manifesto inválido
        # (foi o que fez falhar o job Android da v1.4.1).
        self.assertFalse((root / "intent_filters.xml").read_text(
            encoding="utf-8").lstrip().startswith("<?xml"))


class ReleaseWorkflowTests(unittest.TestCase):
    def test_macos_desktop_job_is_wired(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("macos-latest", workflow)
        self.assertIn("kryphrasis-macos.zip", workflow)
        self.assertIn("runner.os == 'macOS'", workflow)
        # Fórmulas Homebrew atuais (sdl2/libgl/libglib já não existem).
        self.assertIn("brew install sdl2-compat sdl2_image sdl2_mixer sdl2_ttf glib\n",
                      workflow)
        # gstreamer fora: symlink libgstnice partido abortava o PyInstaller.
        self.assertNotIn("brew install sdl2-compat sdl2_image sdl2_mixer sdl2_ttf glib gstreamer",
                         workflow)
        # O job desktop continua dependente da verificação completa.
        self.assertIn("needs: verify", workflow)


if __name__ == "__main__":
    unittest.main()
