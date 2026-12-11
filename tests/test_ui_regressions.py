"""Testes de integração Kivy; ativar com FRASES_TEST_UI=1 num ambiente com display."""
import os
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

UI_ENABLED = os.environ.get("FRASES_TEST_UI") == "1"
if UI_ENABLED:
    from kivy.metrics import dp
    from kivy.uix.label import Label
    from kivy.uix.modalview import ModalView

    import main
    from ui.components.buttons import AppButton
    from ui.components.inputs import AppTextInput


@unittest.skipUnless(UI_ENABLED, "Defina FRASES_TEST_UI=1 para executar a integração Kivy")
class KivyIntegrationRegressions(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "ui-data.json"
        test_case = self

        class TestableApp(main.KryphrasisApp):
            @property
            def storage_file_path(self):
                return test_case.path

        self.app = TestableApp()
        self.app.root = self.app.build()
        self.app._initial_sync()
        self.info_dialogs = []
        self.original_dialog = main.show_info_dialog
        main.show_info_dialog = lambda title, message, **kwargs: self.info_dialogs.append((title, message))

    def tearDown(self):
        main.show_info_dialog = self.original_dialog
        self.app.on_stop()
        self.temp_dir.cleanup()

    def test_typing_uses_one_debounced_write(self):
        self.app.repository.save = Mock(wraps=self.app.repository.save)
        self.app.set_symbol_token("A", "Z")
        self.assertEqual(self.app.repository.save.call_count, 0)
        self.assertTrue(self.app._dirty)
        self.assertTrue(self.app.flush_autosave())
        self.assertEqual(self.app.repository.save.call_count, 1)
        self.app.flush_autosave()
        self.assertEqual(self.app.repository.save.call_count, 1)

    def test_validation_does_not_rebuild_or_defocus_fields(self):
        field = self.app.editor_screen.editor_fields["A"]
        field.focus = True
        self.app.set_symbol_token("B", "A")
        self.assertIs(self.app.editor_screen.editor_fields["A"], field)
        self.assertTrue(field.focus)
        self.assertTrue(field.has_error)
        self.assertTrue(self.app.editor_screen.editor_fields["B"].has_error)
        field.focus = False
        self.assertTrue(field.has_error)
        self.app.set_symbol_token("B", "B")
        self.assertFalse(field.has_error)

    def test_guesses_survive_save_load_rename_and_delete(self):
        self.app.set_guess("X", "A")
        self.assertIsNone(self.app.save_named_alphabet("Um"))
        self.app.set_guess("Y", "B")
        self.assertTrue(self.app.flush_autosave())
        self.assertIsNone(self.app.save_named_alphabet("Dois"))
        self.app.clear_guesses()
        self.assertTrue(self.app.flush_autosave())

        self.assertIsNone(self.app.load_alphabet("Um"))
        self.assertEqual(self.app.guesses, {"X": "A", "Y": "B"})
        self.assertIsNone(self.app.rename_alphabet("Um", "Renomeado"))
        self.assertNotIn("Um", self.app.saved_guesses)
        self.assertEqual(self.app.saved_guesses["Renomeado"]["Y"], "B")
        self.assertIsNone(self.app.delete_alphabet("Renomeado"))
        self.assertEqual(self.app.active_alphabet_name, "Cifra inicial")
        self.assertEqual(self.app.guesses, self.app.saved_guesses["Cifra inicial"])

        reloaded = main.AlphabetRepository(self.path)
        _, active = reloaded.load()
        self.assertEqual(active, "Cifra inicial")
        self.assertNotIn("Renomeado", reloaded.saved_guesses)

    def test_decrypt_refreshes_name_and_guesses_after_activation(self):
        self.app.save_named_alphabet("Primeiro")
        self.app.set_guess("X", "A")
        self.app.flush_autosave()
        self.app.save_named_alphabet("Segundo")
        self.app.decrypt_screen.switch_mode("B")
        self.app.load_alphabet("Primeiro")
        self.assertEqual(self.app.decrypt_screen.guesses, {"X": "A"})
        self.app.decrypt_screen.switch_mode("A")
        selector_text = self.app.decrypt_screen.mode_config_box.children[0].text
        self.assertIn("Primeiro", selector_text)

    def test_import_collision_creates_unique_name(self):
        original = dict(self.app.mapping)
        raw = self.app.export_active_json()
        self.assertIsNone(self.app.import_json_alphabet(raw))
        self.assertEqual(self.app.active_alphabet_name, "Cifra inicial (2)")
        self.assertEqual(self.app.saved_alphabets["Cifra inicial"], original)

    def test_solver_resolves_cipher_in_decrypt_mode_b(self):
        from core.cipher import encrypt_text_with_mapping

        plaintext = (
            "A CIDADE ACORDOU CEDO COM O BARULHO DOS AUTOCARROS E O CHEIRO "
            "A PAO QUENTE QUE VINHA DA PADARIA DA ESQUINA ONDE O SENHOR "
            "MANUEL COMPRAVA TODAS AS MANHAS O PAO PARA A FAMILIA ANTES DE "
            "IR PARA O TRABALHO PERTO DA ESTACAO DE COMBOIOS DA VILA"
        )
        symbols = ["Δ", "Ω", "Ψ", "Φ", "Σ", "Λ", "Θ", "Ξ", "Π", "¥", "€", "£",
                   "¢", "§", "¶", "†", "‡", "★", "☆", "♦", "♠", "♣", "♥", "⚡",
                   "⚙", "⚓", "⚔", "⚖"]
        import random as _random

        _random.Random(11).shuffle(symbols)
        chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZÇ "
        mapping = {char: symbols[i] for i, char in enumerate(chars)}
        cipher = encrypt_text_with_mapping(mapping, plaintext)

        self.app.decrypt_screen.switch_mode("B")
        self.app.decrypt_screen.set_cipher_text(cipher)
        # O solvedor corre em segundo plano: bombear o relógio até aplicar.
        from kivy.clock import Clock

        self.app.decrypt_screen.solve_automatically()
        deadline = time.time() + 180
        while time.time() < deadline and not self.app.guesses:
            Clock.tick()
            time.sleep(0.02)
        Clock.tick()
        decrypted = self.app.decrypt_screen.decrypted_output.text
        accuracy = sum(a == b for a, b in zip(decrypted, plaintext, strict=False)) / len(plaintext)
        self.assertGreaterEqual(accuracy, 0.9)

    def test_sealed_message_roundtrips_through_decrypt_mode_c(self):
        from core.secure_cipher import is_sealed_token

        original = "Mensagem secreta 123"
        self.app.encrypt_screen.input_field.text = original
        error = self.app.encrypt_screen.seal_with_passphrase("frase longa de teste")
        self.assertIsNone(error)
        sealed = self.app.encrypt_screen.output_field.text
        self.assertTrue(is_sealed_token(sealed))

        self.app.transfer_to_decrypt(sealed)
        self.assertEqual(self.app.decrypt_screen.mode, "C")
        self.app.decrypt_screen.secure_passphrase = "frase longa de teste"
        self.app.decrypt_screen.decrypt_now()
        # O Modo C deriva a chave em segundo plano: bombear o relógio.
        from kivy.clock import Clock

        deadline = time.time() + 60
        while time.time() < deadline and self.app.decrypt_screen.decrypted_output.text != original:
            Clock.tick()
            time.sleep(0.02)
        Clock.tick()
        self.assertEqual(self.app.decrypt_screen.decrypted_output.text, original)

        self.app.decrypt_screen.secure_passphrase = "palavra-passe errada com espaços "
        # A chave de decifragem inclui a passphrase: nova tentativa em background.
        self.app.decrypt_screen._last_decryption_key = None
        self.app.decrypt_screen.decrypt_now()
        deadline = time.time() + 60
        while time.time() < deadline and "incorreta" not in self.app.decrypt_screen.decrypt_error_label.text:
            Clock.tick()
            time.sleep(0.02)
        Clock.tick()
        self.assertIn("incorreta", self.app.decrypt_screen.decrypt_error_label.text)
        self.assertEqual(self.app.decrypt_screen.decrypted_output.text, "")

    def test_undo_redo_typing_burst(self):
        self.assertEqual(self.app.mapping["A"], "A")
        self.app.set_symbol_token("A", "Z")
        self.app.set_symbol_token("B", "Y")
        self.assertTrue(self.app.undo())
        self.assertEqual(self.app.mapping["A"], "A")
        self.assertEqual(self.app.mapping["B"], "B")
        self.assertTrue(self.app.redo())
        self.assertEqual(self.app.mapping["A"], "Z")
        self.assertEqual(self.app.mapping["B"], "Y")

    def test_undo_after_randomize_restores_previous_alphabet(self):
        original = dict(self.app.mapping)
        self.assertTrue(self.app.randomize_alphabet())
        self.assertTrue(self.app.undo())
        self.assertEqual(dict(self.app.mapping), original)

    def test_sealed_backup_roundtrip(self):
        self.app.set_symbol_token("A", "Ω")
        self.assertTrue(self.app.flush_autosave())
        self.assertIsNone(self.app.save_named_alphabet("Secreto"))
        sealed = self.app.export_sealed_full_backup("frase longa de teste")
        self.assertIsNone(self.app.delete_alphabet("Secreto"))
        self.assertNotIn("Secreto", self.app.saved_alphabets)

        error = self.app.restore_sealed_backup(sealed, "palavra-passe errada")
        self.assertIsNotNone(error)
        self.assertNotIn("Secreto", self.app.saved_alphabets)

        self.assertIsNone(self.app.restore_sealed_backup(sealed, "frase longa de teste"))
        self.assertIn("Secreto", self.app.saved_alphabets)
        self.assertEqual(self.app.saved_alphabets["Secreto"]["A"], "Ω")

    def test_language_preference_switches_translation(self):
        from core.i18n import set_language, tr

        try:
            self.app.set_preference("language", "en")
            self.assertTrue(self.app.flush_autosave())
            set_language(str(self.app.prefs.get("language", "pt")))
            self.assertEqual(tr("Guardar"), "Save")
            self.assertEqual(tr("Cancelar"), "Cancel")
        finally:
            set_language("pt")
            self.app.set_preference("language", "pt")
            self.app.flush_autosave()

    def test_import_file_text_and_write_export_file(self):
        from core.secure_cipher import is_sealed_token

        payload = self.app.export_active_json()
        target = Path(self.temp_dir.name) / "alfabeto.json"
        target.write_text(payload, encoding="utf-8")
        self.app.vault_screen._handle_imported_file_text(target.read_text(encoding="utf-8"))
        self.assertEqual(self.app.active_alphabet_name, "Cifra inicial (2)")

        sealed = self.app.export_sealed_full_backup("frase longa de teste")
        out = Path(self.temp_dir.name) / "backup_selado.txt"
        self.app.vault_screen._write_export_file(str(out), sealed)
        self.assertTrue(is_sealed_token(out.read_text(encoding="utf-8").strip()))

    def test_failed_save_returns_error_instead_of_success(self):
        self.app.repository.save = Mock(side_effect=OSError("disco cheio"))
        error = self.app.save_named_alphabet("Novo")
        self.assertIsNotNone(error)
        self.assertIn("Não foi possível", error)
        self.assertFalse(self.app._dirty)
        self.assertEqual(self.app.active_alphabet_name, "Cifra inicial")
        self.assertNotIn("Novo", self.app.saved_alphabets)

    def test_invalid_mapping_clears_result_and_token_count(self):
        self.app.mapping = {"A": "X", "B": "X"}
        self.app.encrypt_screen.input_field.text = "ABC"
        self.app.encrypt_screen.encrypt_now()
        self.assertEqual(self.app.encrypt_screen.output_field.text, "")
        self.assertEqual(self.app.encrypt_screen.token_count_label.text, "0 tokens")
        self.assertTrue(self.app.encrypt_screen.encrypt_error_label.text)

    def test_responsive_layouts_update_without_rebuilding_inputs(self):
        field = self.app.editor_screen.editor_fields["A"]
        self.app.editor_screen._on_window_width(None, 500)
        self.app.vault_screen._on_window_width(None, 500)
        self.assertEqual(self.app.editor_screen.grid_container.cols, 1)
        self.assertEqual(self.app.editor_screen.actions_grid.cols, 2)
        self.assertEqual(self.app.vault_screen.portability_grid.cols, 2)
        self.assertIs(self.app.editor_screen.editor_fields["A"], field)
        self.app.editor_screen._on_window_width(None, 900)
        self.app.vault_screen._on_window_width(None, 900)
        self.assertEqual(self.app.editor_screen.grid_container.cols, 2)
        self.assertEqual(self.app.vault_screen.portability_grid.cols, 4)


    def test_switching_tabs_does_not_write_or_rebuild_editor(self):
        self.app.repository.save = Mock(wraps=self.app.repository.save)
        field = self.app.editor_screen.editor_fields["A"]
        self.app.set_symbol_token("A", "Z")
        self.app.switch_screen("encrypt")
        self.app.switch_screen("editor")
        self.assertEqual(self.app.repository.save.call_count, 0)
        self.assertIs(self.app.editor_screen.editor_fields["A"], field)
        self.assertTrue(self.app._dirty)
        self.assertTrue(self.app.flush_autosave())
        self.assertEqual(self.app.repository.save.call_count, 1)

    def test_noop_edits_do_not_schedule_disk_writes(self):
        self.app.repository.save = Mock(wraps=self.app.repository.save)
        self.app.set_symbol_token("A", self.app.mapping["A"])
        self.app.set_guess("X", "")
        self.app.clear_guesses()
        self.assertFalse(self.app._dirty)
        self.assertIsNone(self.app._autosave_event)
        self.assertEqual(self.app.repository.save.call_count, 0)

    def test_background_autosave_is_nonblocking_and_preserves_latest_edit(self):
        original_save = self.app.repository.save
        gate = threading.Event()
        calls = []

        def slow_save(*args, **kwargs):
            calls.append((args, kwargs))
            self.assertTrue(gate.wait(timeout=3))
            return original_save(*args, **kwargs)

        self.app.repository.save = slow_save
        self.app.set_symbol_token("A", "Z")
        started = time.monotonic()
        self.app._do_autosave(0)
        self.assertLess(time.monotonic() - started, 0.2)
        self.app.set_symbol_token("B", "Y")
        self.assertTrue(self.app._dirty)
        gate.set()
        self.assertTrue(self.app.flush_autosave())
        self.assertGreaterEqual(len(calls), 1)
        saved, _ = self.app.repository.load()
        self.assertEqual(saved["Cifra inicial"]["A"], "Z")
        self.assertEqual(saved["Cifra inicial"]["B"], "Y")

    def test_manual_flush_never_waits_for_a_blocked_worker(self):
        original_save = self.app.repository.save
        gate = threading.Event()

        def blocked_save(*args, **kwargs):
            self.assertTrue(gate.wait(timeout=3))
            return original_save(*args, **kwargs)

        self.app.repository.save = blocked_save
        self.app.set_symbol_token("A", "Z")
        self.app._do_autosave(0)
        future = self.app._autosave_future
        started = time.monotonic()
        self.assertFalse(self.app.flush_autosave(wait=False))
        self.assertLess(time.monotonic() - started, 0.1)
        self.assertTrue(self.app._autosave_pending)
        self.assertIs(self.app._autosave_future, future)
        gate.set()
        self.assertTrue(self.app.flush_autosave())

    def test_pause_and_stop_retry_a_transient_worker_failure(self):
        original_save = self.app.repository.save
        calls = []

        def flaky_save(*args, **kwargs):
            calls.append((args, kwargs))
            if len(calls) in (1, 3):
                raise OSError("falha recuperável")
            return original_save(*args, **kwargs)

        self.app.repository.save = flaky_save
        self.app.set_symbol_token("A", "TOKEN_PAUSE")
        self.app._do_autosave(0)
        self.assertTrue(self.app.on_pause())
        self.assertEqual(len(calls), 2)
        self.assertFalse(self.app._dirty)
        saved, _ = self.app.repository.load()
        self.assertEqual(saved["Cifra inicial"]["A"], "TOKEN_PAUSE")

        self.app.set_symbol_token("A", "TOKEN_STOP")
        self.app._do_autosave(0)
        self.app.on_stop()
        self.assertEqual(len(calls), 4)
        self.assertFalse(self.app._dirty)
        saved, _ = self.app.repository.load()
        self.assertEqual(saved["Cifra inicial"]["A"], "TOKEN_STOP")

    def test_every_failed_vault_operation_rolls_back_model_and_screens(self):
        self.assertIsNone(self.app.save_named_alphabet("Um"))
        self.app.set_symbol_token("A", "TOKEN_A")
        self.assertIsNone(self.app.save_named_alphabet("Dois"))
        self.app.set_guess("TOKEN_A", "A")
        self.assertTrue(self.app.flush_autosave())
        import_raw = self.app.export_active_json()
        restore_raw = main.AlphabetRepository.export_full_backup(
            {"Outro": {"A": "Q"}}, "Outro"
        )
        before = self.app._snapshot_state()
        header_before = self.app.header_status.text
        operations = (
            lambda: self.app.save_named_alphabet("Terceiro"),
            lambda: self.app.load_alphabet("Um"),
            lambda: self.app.rename_alphabet("Dois", "Mudado"),
            lambda: self.app.delete_alphabet("Um"),
            lambda: self.app.import_json_alphabet(import_raw),
            lambda: self.app.restore_full_backup_json(restore_raw),
        )
        self.app.repository.save = Mock(side_effect=OSError("disco cheio"))
        for operation in operations:
            with self.subTest(operation=operation):
                error = operation()
                self.assertIsNotNone(error)
                current = self.app._snapshot_state()
                for key in ("saved_alphabets", "saved_guesses", "active", "mapping", "guesses"):
                    self.assertEqual(current[key], before[key])
                self.assertFalse(self.app._dirty)
                self.assertEqual(self.app.header_status.text, header_before)
                self.assertEqual(self.app.decrypt_screen.guesses, before["guesses"])

    def test_every_mapping_action_persists_the_active_mapping(self):
        def assert_persisted():
            active = self.app.active_alphabet_name
            self.assertEqual(self.app.saved_alphabets[active], self.app.mapping)
            reloaded = main.AlphabetRepository(self.path)
            saved, active_on_disk = reloaded.load()
            self.assertEqual(active_on_disk, active)
            self.assertEqual(saved[active], self.app.mapping)
            self.assertFalse(self.app._dirty)

        self.assertTrue(self.app.randomize_alphabet())
        assert_persisted()
        self.assertTrue(self.app.reset_normal_alphabet())
        assert_persisted()
        self.assertTrue(self.app.clear_current_alphabet())
        assert_persisted()

        self.app.set_symbol_token("Ç", "Ç")
        self.assertTrue(self.app.remove_symbol("Ç"))
        assert_persisted()

        self.app.mapping = {"A": "1", "B": "2"}
        self.assertTrue(self.app.invert_current_alphabet())
        self.assertEqual(self.app.mapping, {"1": "A", "2": "B"})
        assert_persisted()

    def test_failed_mapping_action_restores_fields_and_mapping(self):
        before = dict(self.app.mapping)
        self.app.repository.save = Mock(side_effect=OSError("disco cheio"))
        self.assertFalse(self.app.clear_current_alphabet())
        self.assertEqual(self.app.mapping, before)
        self.assertEqual(self.app.editor_screen.editor_fields["A"].text, before["A"])
        self.assertFalse(self.app._dirty)
        self.assertIn("Não foi possível guardar", self.app.feedback_label.text)
        self.assertEqual(self.info_dialogs, [])

    def test_encrypt_debounce_and_transfer_preserve_mixed_case(self):
        self.app.run_encryption = Mock(wraps=self.app.run_encryption)
        self.app.encrypt_screen.input_field.text = "Mundo"
        self.assertEqual(self.app.run_encryption.call_count, 0)
        self.app.encrypt_screen.encrypt_now()
        self.assertEqual(self.app.run_encryption.call_count, 1)
        result = self.app.encrypt_screen.output_field.text
        self.app.run_decryption_mode_a = Mock(wraps=self.app.run_decryption_mode_a)
        self.app.transfer_to_decrypt(result)
        self.assertEqual(self.app.decrypt_screen.decrypted_output.text, "Mundo")
        self.assertEqual(self.app.run_decryption_mode_a.call_count, 1)

    def test_decrypt_debounce_can_be_flushed_on_demand(self):
        self.app.run_decryption_mode_a = Mock(wraps=self.app.run_decryption_mode_a)
        self.app.decrypt_screen.cipher_input.text = "A B"
        self.assertEqual(self.app.run_decryption_mode_a.call_count, 0)
        self.app.decrypt_screen.decrypt_now()
        self.assertEqual(self.app.run_decryption_mode_a.call_count, 1)
        self.assertEqual(self.app.decrypt_screen.decrypted_output.text, "AB")

    def test_mode_b_paginates_many_unique_tokens(self):
        self.app.decrypt_screen.switch_mode("B")
        self.app.decrypt_screen.cipher_input.text = " ".join(f"T{i}" for i in range(95))
        self.app.decrypt_screen._refresh_guesses(0)
        self.assertEqual(len(self.app.decrypt_screen.guess_inputs), 40)
        self.app.decrypt_screen._change_guess_page(1)
        self.assertEqual(len(self.app.decrypt_screen.guess_inputs), 40)
        self.assertIn("T40", self.app.decrypt_screen.guess_inputs)
        self.app.decrypt_screen._change_guess_page(1)
        self.assertEqual(len(self.app.decrypt_screen.guess_inputs), 15)
        self.assertIn("T94", self.app.decrypt_screen.guess_inputs)

    def test_primary_touch_targets_are_at_least_48dp(self):
        targets = list(self.app.nav_buttons.values())
        targets += list(self.app.editor_screen.actions_grid.children)
        targets += list(self.app.vault_screen.portability_grid.children)
        targets += [
            self.app.encrypt_screen.btn_accents_toggle,
            self.app.encrypt_screen.btn_paste_input,
            self.app.encrypt_screen.btn_clear_input,
            self.app.decrypt_screen.btn_paste_cipher,
            self.app.decrypt_screen.btn_clear_cipher,
        ]
        self.app.decrypt_screen.switch_mode("B")
        self.app.decrypt_screen.cipher_input.text = "X"
        self.app.decrypt_screen._refresh_guesses(0)
        targets.append(self.app.decrypt_screen.btn_suggest_guesses)
        self.app.vault_screen.refresh_list()
        for card in self.app.vault_screen.cards_container.children:
            for child in card.children:
                if isinstance(child, main.GridLayout):
                    targets.extend(child.children)
        for target in targets:
            with self.subTest(target=target.text):
                self.assertGreaterEqual(target.height, dp(48))

    def test_keyboard_shortcuts_switch_tabs_and_flush(self):
        self.assertTrue(self.app._on_window_key_down(None, 50, 0, None, ["ctrl"]))
        self.assertEqual(self.app.current_tab, "encrypt")
        self.assertTrue(self.app._on_window_key_down(None, 52, 0, None, ["ctrl"]))
        self.assertEqual(self.app.current_tab, "vault")
        self.app.repository.save = Mock(wraps=self.app.repository.save)
        self.app.set_symbol_token("A", "Z")
        self.assertTrue(self.app._on_window_key_down(None, 115, 0, None, ["ctrl"]))
        future = self.app._autosave_future
        self.assertIsNotNone(future)
        self.assertTrue(self.app._finish_autosave(future, False, True))
        self.assertEqual(self.app.repository.save.call_count, 1)
        self.assertIn("guardadas", self.app.feedback_label.text)

    def test_search_reuses_rows_and_token_fields(self):
        editor = self.app.editor_screen
        field = editor.editor_fields["A"]
        row_a = editor.row_widgets["A"]
        row_b = editor.row_widgets["B"]

        editor.search_input.text = "A"
        self.assertIs(editor.editor_fields["A"], field)
        self.assertIs(editor.row_widgets["A"], row_a)
        self.assertIs(row_a.parent, editor.grid_container)
        self.assertIsNone(row_b.parent)

        editor.search_input.text = ""
        self.assertIs(editor.editor_fields["A"], field)
        self.assertIs(row_b.parent, editor.grid_container)

    def test_guess_edits_share_one_debounced_decryption(self):
        decrypt = self.app.decrypt_screen
        decrypt.switch_mode("B")
        decrypt.cipher_input.text = "X Y"
        decrypt._refresh_guesses(0)
        self.app.run_decryption_mode_b = Mock(wraps=self.app.run_decryption_mode_b)

        decrypt.guess_inputs["X"].text = "A"
        decrypt.guess_inputs["Y"].text = "B"
        self.assertEqual(self.app.run_decryption_mode_b.call_count, 0)
        decrypt.decrypt_now()
        self.assertEqual(self.app.run_decryption_mode_b.call_count, 1)
        self.assertEqual(decrypt.decrypted_output.text, "AB")

    def test_editor_edit_validates_once_and_skips_unchanged_canvases(self):
        untouched = self.app.editor_screen.editor_fields["C"]
        untouched.set_error_state = Mock(wraps=untouched.set_error_state)
        original_inspect = main.inspect_mapping
        with (
            patch("main.inspect_mapping", wraps=original_inspect) as controller_inspect,
            patch(
                "ui.screens.editor_screen.inspect_mapping",
                wraps=original_inspect,
            ) as editor_inspect,
        ):
            self.app.set_symbol_token("B", "A")

        self.assertEqual(controller_inspect.call_count + editor_inspect.call_count, 1)
        self.assertEqual(untouched.set_error_state.call_count, 0)

    def test_failed_vault_save_preserves_the_typed_name(self):
        draft = "Rascunho que deve sobreviver"
        self.app.vault_screen.name_input.text = draft
        self.app.repository.save = Mock(side_effect=OSError("disco cheio"))

        with patch(
            "ui.screens.vault_screen.show_info_dialog",
            side_effect=lambda title, message, **kwargs: self.info_dialogs.append(
                (title, message)
            ),
        ):
            self.app.vault_screen._perform_save(draft)
        self.assertEqual(self.app.vault_screen.name_input.text, draft)
        self.assertEqual(self.info_dialogs[-1][0], "Erro ao Guardar")

    def test_dialog_fits_landscape_and_escape_closes_with_callback(self):
        from ui.components.dialogs import show_info_dialog

        original_size = main.Window.size
        popup = None
        try:
            main.Window.size = (640, 320)
            closed = []
            popup = show_info_dialog(
                "Teste de landscape",
                "Mensagem longa que precisa de rolagem. " * 30,
                on_close=lambda: closed.append(True),
            )
            popup._on_window_size()
            main.Clock.tick()
            self.assertLessEqual(popup.height, main.Window.height - dp(24) + 0.01)
            self.assertGreaterEqual(popup.y, 0)
            self.assertLessEqual(popup.top, main.Window.height + 0.01)
            self.assertTrue(popup._on_window_key_down(None, 27, 0, None, []))
            self.assertEqual(closed, [True])
        finally:
            if popup is not None and popup.parent is not None:
                popup.dismiss()
            main.Window.size = original_size

    def test_buttons_support_keyboard_focus_and_activation(self):
        button = self.app.nav_buttons["editor"]
        activations = []
        button.bind(on_release=lambda *_: activations.append(True))

        self.assertTrue(button.is_focusable)
        self.assertIsNotNone(button.get_focus_next())
        self.assertTrue(
            button.keyboard_on_key_down(None, (13, "enter"), None, [])
        )
        self.assertEqual(activations, [True])
        button.focus = True
        self.assertEqual(tuple(button._theme_outline_color.rgba), main.THEME["text_primary"])
        button.focus = False

    def test_button_text_contrast_meets_wcag_for_small_text(self):
        def luminance(color):
            channels = []
            for channel in color[:3]:
                channels.append(
                    channel / 12.92
                    if channel <= 0.04045
                    else ((channel + 0.055) / 1.055) ** 2.4
                )
            return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

        for variant in ("primary", "secondary", "indigo", "danger", "outline", "ghost"):
            with self.subTest(variant=variant):
                fill, text, _ = self.app.nav_buttons["editor"]._resolve_colors(variant)
                background = fill if fill[3] == 1 else main.THEME["bg_window"]
                lighter, darker = sorted((luminance(text), luminance(background)), reverse=True)
                contrast = (lighter + 0.05) / (darker + 0.05)
                self.assertGreaterEqual(contrast, 4.5)

    def test_singular_and_plural_counters(self):
        self.app.mapping = {"A": "X"}
        self.app.update_header_status()
        self.assertIn("1 símbolo", self.app.header_status.text)
        self.assertNotIn("1 símbolos", self.app.header_status.text)
        self.app.editor_screen.update_validation()
        self.assertEqual(self.app.editor_screen.count_badge.text, "1 mapeado")

        self.app.encrypt_screen.input_field.text = "A"
        self.app.encrypt_screen.encrypt_now()
        self.assertEqual(self.app.encrypt_screen.char_count_label.text, "1 carácter")
        self.assertEqual(self.app.encrypt_screen.token_count_label.text, "1 token")
        self.app.decrypt_screen.cipher_input.text = "X"
        self.app.decrypt_screen._update_token_count()
        self.assertEqual(self.app.decrypt_screen.cipher_tokens_label.text, "1 token")

    def test_compact_header_navigation_and_feedback(self):
        self.app._update_compact_layout(380)
        self.assertEqual(self.app.brand_title.text, "KRYPHRASIS")
        self.assertEqual(self.app.brand_tagline.text, "")
        self.assertFalse(self.app.header_status.shorten)
        for button in self.app.nav_buttons.values():
            self.assertEqual(button.text, button._btn_text)

        self.app.notify("Não foi possível guardar as edições", error=True)
        self.app.feedback_label.width = 330
        self.app.feedback_label.text_size = (330, None)
        # A altura deve estar correta sem avançar o relógio até expirar o aviso.
        self.assertGreater(
            self.app.feedback_label.height,
            dp(18),
            f"texto={self.app.feedback_label.text!r}; "
            f"altura={self.app.feedback_label.height}; "
            f"textura={self.app.feedback_label.texture_size}; "
            f"evento={self.app._feedback_event}",
        )
        self.app._update_compact_layout(980)

    def test_symbol_font_is_bundled_and_used_for_user_text(self):
        from ui.theme import _FONT_PATH, SYMBOL_FONT

        self.assertTrue(_FONT_PATH.is_file())
        self.assertEqual(
            self.app.editor_screen.editor_fields["A"].font_name,
            SYMBOL_FONT,
        )
        self.assertEqual(self.app.encrypt_screen.output_field.font_name, SYMBOL_FONT)
        self.assertEqual(self.app.nav_buttons["editor"].font_name, SYMBOL_FONT)

    def test_long_import_collision_name_stays_within_limit(self):
        raw = main.AlphabetRepository.export_json("N" * 80, {"A": "X"})
        self.assertIsNone(self.app.import_json_alphabet(raw))
        self.assertIsNone(self.app.import_json_alphabet(raw))
        self.assertLessEqual(len(self.app.active_alphabet_name), 80)
        self.assertTrue(self.app.active_alphabet_name.endswith("(2)"))

    def test_custom_symbols_preserve_unicode_and_receive_safe_tokens(self):
        from core.constants import WHITESPACE_ESCAPE_PREFIX

        editor = self.app.editor_screen

        def add_symbol(value):
            with patch("ui.screens.editor_screen.show_input_dialog") as dialog:
                editor._open_add_custom_dialog()
                callback = dialog.call_args.kwargs["on_confirm"]
            return callback(value)

        self.assertIsNone(add_symbol("ß"))
        self.assertIn("ß", self.app.mapping)
        self.assertNotIn("SS", self.app.mapping)
        self.assertEqual(self.app.mapping["ß"], "ß")

        self.assertIsNone(add_symbol(WHITESPACE_ESCAPE_PREFIX))
        reserved_token = self.app.mapping[WHITESPACE_ESCAPE_PREFIX]
        self.assertFalse(reserved_token.startswith(WHITESPACE_ESCAPE_PREFIX))
        self.assertTrue(main.inspect_mapping(self.app.mapping).is_valid)

        self.assertIsNone(add_symbol("é"))
        duplicate = add_symbol("e\u0301")
        self.assertIn("já existe", duplicate)
        self.assertIn("é", self.app.mapping)
        self.assertNotIn("e\u0301", self.app.mapping)

    def test_unchanged_screens_skip_recalculation_and_widget_rebuilds(self):
        encrypt = self.app.encrypt_screen
        encrypt.input_field.text = "Mundo"
        encrypt.encrypt_now()
        self.app.run_encryption = Mock(wraps=self.app.run_encryption)
        self.app.switch_screen("editor")
        self.app.switch_screen("encrypt")
        self.app.switch_screen("editor")
        self.app.switch_screen("encrypt")
        self.assertEqual(self.app.run_encryption.call_count, 0)

        decrypt = self.app.decrypt_screen
        self.app.switch_screen("decrypt")
        selector = decrypt.mode_config_box.children[0]
        self.app.run_decryption_mode_a = Mock(wraps=self.app.run_decryption_mode_a)
        self.app.switch_screen("editor")
        self.app.switch_screen("decrypt")
        self.app.switch_screen("editor")
        self.app.switch_screen("decrypt")
        self.assertEqual(self.app.run_decryption_mode_a.call_count, 0)
        self.assertIs(decrypt.mode_config_box.children[0], selector)

    def test_vault_preserves_name_draft_and_reuses_unchanged_cards(self):
        vault = self.app.vault_screen
        self.app.switch_screen("vault")
        cards = list(vault.cards_container.children)
        vault.name_input.text = "Rascunho entre separadores"
        self.app.switch_screen("editor")
        self.app.switch_screen("vault")
        self.assertEqual(vault.name_input.text, "Rascunho entre separadores")
        self.assertEqual(list(vault.cards_container.children), cards)

    def test_transient_autosave_failure_retries_without_new_edit(self):
        original_save = self.app.repository.save
        calls = []

        def flaky_save(*args, **kwargs):
            calls.append((args, kwargs))
            if len(calls) == 1:
                raise OSError("falha transitória")
            return original_save(*args, **kwargs)

        self.app.repository.save = flaky_save
        self.app.set_symbol_token("A", "Z")
        self.app._do_autosave(0)
        first = self.app._autosave_future
        self.assertFalse(self.app._finish_autosave(first, False, True))
        self.assertTrue(self.app._dirty)
        self.assertIsNotNone(self.app._autosave_event)
        self.assertEqual(len(calls), 1)

        self.app._cancel_autosave()
        self.app._do_autosave(0)
        second = self.app._autosave_future
        self.assertTrue(self.app._finish_autosave(second, False, True))
        self.assertFalse(self.app._dirty)
        self.assertEqual(len(calls), 2)
        saved, _ = self.app.repository.load()
        self.assertEqual(saved["Cifra inicial"]["A"], "Z")

    def test_frequency_suggestions_work_across_pages_with_one_save(self):
        decrypt = self.app.decrypt_screen
        decrypt.switch_mode("B")
        tokens = [f"T{index}" for index in range(45)]
        tokens[0] = "T0 T0 T0"
        tokens[1] = "T1 T1"
        decrypt.cipher_input.text = " ".join(tokens)
        self.app.set_guess("T0", "E")
        decrypt.guesses = dict(self.app.guesses)
        decrypt._rebuild_guess_fields()
        self.assertTrue(self.app.flush_autosave())

        self.app.repository.save = Mock(wraps=self.app.repository.save)
        self.app.run_decryption_mode_b = Mock(wraps=self.app.run_decryption_mode_b)
        decrypt.btn_suggest_guesses.dispatch("on_release")

        self.assertEqual(self.app.guesses["T0"], "E")
        self.assertEqual(self.app.guesses["T1"], "A")
        self.assertEqual(self.app.guesses["T2"], "O")
        self.assertEqual(len(self.app.guesses), 26)
        self.assertNotIn("T44", self.app.guesses)
        self.assertEqual(self.app.run_decryption_mode_b.call_count, 1)
        self.assertEqual(self.app.repository.save.call_count, 0)
        self.assertTrue(self.app.flush_autosave())
        self.assertEqual(self.app.repository.save.call_count, 1)
        self.app.repository.load()
        self.assertEqual(self.app.repository.saved_guesses["Cifra inicial"]["T1"], "A")
        self.assertEqual(self.app.repository.saved_guesses["Cifra inicial"]["T0"], "E")

        decrypt._change_guess_page(1)
        self.assertIn("T40", decrypt.guess_inputs)
        decrypt.suggest_guesses()
        self.assertEqual(self.app.run_decryption_mode_b.call_count, 1)
        self.assertIn("Não há novos", self.app.feedback_label.text)

    def test_frequency_suggestions_require_cipher_tokens(self):
        decrypt = self.app.decrypt_screen
        decrypt.switch_mode("B")
        decrypt.clear_cipher()
        self.app.set_guess("ANTIGO", "A")
        self.assertTrue(self.app.flush_autosave())
        self.app.repository.save = Mock(wraps=self.app.repository.save)

        decrypt.suggest_guesses()
        self.assertEqual(self.app.guesses, {"ANTIGO": "A"})
        self.assertFalse(self.app._dirty)
        self.assertEqual(self.app.repository.save.call_count, 0)
        self.assertIn("antes de pedir", self.app.feedback_label.text)

    def test_encrypt_paste_and_clear_are_immediate_and_safe(self):
        encrypt = self.app.encrypt_screen
        with patch("ui.screens.encrypt_screen.Clipboard.paste", return_value="Ação"):
            encrypt.btn_paste_input.dispatch("on_release")
        self.assertEqual(self.app.encrypt_source_text, "Ação")
        # Por omissão os acentos são mantidos: nada se perde em silêncio.
        self.assertFalse(encrypt.remove_accents)
        self.assertIn("Remover acentos: OFF", encrypt.btn_accents_toggle.text)
        expected = self.app.run_encryption("Ação", remove_accents=False)
        self.assertEqual(encrypt.output_field.text, expected)

        encrypt.btn_clear_input.dispatch("on_release")
        self.assertEqual(encrypt.input_field.text, "")
        self.assertEqual(encrypt.output_field.text, "")
        self.assertEqual(encrypt.token_count_label.text, "0 tokens")

        encrypt.input_field.text = "Rascunho"
        with patch("ui.screens.encrypt_screen.Clipboard.paste", return_value=""):
            encrypt.paste_input()
        self.assertEqual(encrypt.input_field.text, "Rascunho")
        self.assertIn("vazia", self.app.feedback_label.text)

    def test_decrypt_paste_and_clear_are_immediate_and_safe(self):
        decrypt = self.app.decrypt_screen
        with patch("ui.screens.decrypt_screen.Clipboard.paste", return_value="A B / C"):
            decrypt.btn_paste_cipher.dispatch("on_release")
        self.assertEqual(self.app.decrypt_source_text, "A B / C")
        self.assertEqual(decrypt.decrypted_output.text, "AB C")

        decrypt.btn_clear_cipher.dispatch("on_release")
        self.assertEqual(decrypt.cipher_input.text, "")
        self.assertEqual(decrypt.decrypted_output.text, "")
        self.assertEqual(decrypt.cipher_tokens_label.text, "0 tokens")

        decrypt.cipher_input.text = "A"
        with patch("ui.screens.decrypt_screen.Clipboard.paste", return_value=""):
            decrypt.paste_cipher()
        self.assertEqual(decrypt.cipher_input.text, "A")
        self.assertIn("vazia", self.app.feedback_label.text)

    def test_clipboard_failures_preserve_existing_text(self):
        encrypt = self.app.encrypt_screen
        decrypt = self.app.decrypt_screen
        encrypt.input_field.text = "Rascunho original"
        decrypt.cipher_input.text = "A B"

        with (
            patch("ui.screens.encrypt_screen.Clipboard.paste", side_effect=RuntimeError("sem clipboard")),
            patch("ui.screens.encrypt_screen.show_info_dialog") as dialog,
        ):
            encrypt.paste_input()
        self.assertEqual(encrypt.input_field.text, "Rascunho original")
        self.assertIn("Não foi possível aceder", dialog.call_args.args[1])

        with (
            patch("ui.screens.decrypt_screen.Clipboard.paste", side_effect=RuntimeError("sem clipboard")),
            patch("ui.screens.decrypt_screen.show_info_dialog") as dialog,
        ):
            decrypt.paste_cipher()
        self.assertEqual(decrypt.cipher_input.text, "A B")
        self.assertIn("Não foi possível aceder", dialog.call_args.args[1])


    # ----------------- Portabilidade: exportar e importar pela UI -----------------
    @staticmethod
    def _walk(widget):
        yield widget
        for child in getattr(widget, "children", []):
            yield from KivyIntegrationRegressions._walk(child)

    def _vault_buttons(self):
        return {
            button.text.strip(): button
            for button in self._walk(self.app.vault_screen)
            if isinstance(button, AppButton)
        }

    def _modal_labels(self, modal):
        return [
            label.text
            for label in self._walk(modal)
            if isinstance(label, Label) and label.text
        ]

    def _json_editor(self, modal):
        return next(
            widget for widget in self._walk(modal) if isinstance(widget, AppTextInput)
        )

    def _import_button(self, modal):
        return next(
            button
            for button in self._walk(modal)
            if isinstance(button, AppButton) and "Importar" in button.text
        )

    def _spy_modals(self):
        """Conta os modais realmente abertos: a regressão era o modal nunca abrir."""
        opened = []
        original_open = ModalView.open

        def spy(self, *args, **kwargs):
            opened.append(self)
            return original_open(self, *args, **kwargs)

        patcher = patch.object(ModalView, "open", spy)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self._dismiss_leftovers, opened)
        return opened

    @staticmethod
    def _dismiss_leftovers(opened):
        # ModalView.dismiss() é animado: _is_open passa a False de imediato,
        # enquanto a remoção da Window só termina no fim da animação.
        for modal in opened:
            if getattr(modal, "_is_open", False):
                modal.dismiss()

    @staticmethod
    def _watch_dismiss(modal):
        """Observar on_dismiss evita depender da animação de fecho."""
        dismissed = []
        modal.bind(on_dismiss=lambda *_args: dismissed.append(True))
        return dismissed

    def test_export_buttons_open_the_export_dialog(self):
        """Exportar JSON, Exportar (cartão) e Backup Geral têm de abrir o diálogo."""
        opened = self._spy_modals()
        self.app.switch_screen("vault")
        buttons = self._vault_buttons()
        for label, expected_key in (("Exportar JSON", "mapping"), ("Backup Geral", "alphabets")):
            with self.subTest(button=label):
                buttons[label].dispatch("on_release")
                self.assertTrue(opened, "nenhum diálogo foi aberto")
                self.assertIn(expected_key, self._json_editor(opened[-1]).text)
                opened[-1].dismiss()

        card_export = next(
            button
            for button in self._walk(self.app.vault_screen.cards_container)
            if isinstance(button, AppButton) and "Exportar" in button.text
        )
        card_export.dispatch("on_release")
        self.assertTrue(opened, "o Exportar do cartão não abriu diálogo")
        opened[-1].dismiss()

    def test_export_copy_reports_success_to_the_user(self):
        opened = self._spy_modals()
        self.app.switch_screen("vault")
        self._vault_buttons()["Exportar JSON"].dispatch("on_release")
        modal = opened[-1]
        dismissed = self._watch_dismiss(modal)
        copy_button = next(
            button
            for button in self._walk(modal)
            if isinstance(button, AppButton) and "Copiar" in button.text
        )
        with patch("ui.components.dialogs.Clipboard.copy") as clipboard:
            copy_button.dispatch("on_release")
        clipboard.assert_called_once()
        self.assertIn("JSON copiado", self.app.feedback_label.text)
        self.assertEqual(dismissed, [True], "o diálogo devia fechar após copiar")

    def test_invalid_import_keeps_dialog_open_and_shows_the_reason(self):
        """Importar um JSON inválido não pode fechar em silêncio."""
        opened = self._spy_modals()
        self.app.switch_screen("vault")
        before = dict(self.app.saved_alphabets)
        self.app.vault_screen._open_import_dialog()
        modal = opened[-1]
        dismissed = self._watch_dismiss(modal)
        self._json_editor(modal).text = "[]"
        self._import_button(modal).dispatch("on_release")

        self.assertEqual(dismissed, [], "o diálogo foi fechado apesar do erro")
        self.assertTrue(
            any("objeto" in text for text in self._modal_labels(modal)),
            "o motivo do erro não foi mostrado",
        )
        self.assertEqual(dict(self.app.saved_alphabets), before)
        self.assertEqual(self.app.active_alphabet_name, "Cifra inicial")
        modal.dismiss()

    def test_valid_import_closes_dialog_and_activates_alphabet(self):
        opened = self._spy_modals()
        self.app.switch_screen("vault")
        self.app.vault_screen._open_import_dialog()
        modal = opened[-1]
        dismissed = self._watch_dismiss(modal)
        self._json_editor(modal).text = '{"name":"Chegado","mapping":{"A":"Z"}}'
        self._import_button(modal).dispatch("on_release")

        self.assertEqual(dismissed, [True], "o diálogo devia fechar após importar")
        self.assertIn("Chegado", self.app.saved_alphabets)
        self.assertEqual(self.app.active_alphabet_name, "Chegado")

    def test_invalid_backup_restore_keeps_collection_untouched(self):
        opened = self._spy_modals()
        self.app.switch_screen("vault")
        before = dict(self.app.saved_alphabets)
        self.app.vault_screen._open_restore_backup_dialog()
        confirm_modal = opened[-1]
        confirm = next(
            button
            for button in self._walk(confirm_modal)
            if isinstance(button, AppButton) and "Continuar" in button.text
        )
        confirm.dispatch("on_release")
        confirm_modal.dismiss()
        json_modal = opened[-1]
        dismissed = self._watch_dismiss(json_modal)
        self._json_editor(json_modal).text = "[]"
        self._import_button(json_modal).dispatch("on_release")

        self.assertEqual(dismissed, [], "o diálogo foi fechado apesar do erro")
        self.assertTrue(
            any("backup" in text.lower() for text in self._modal_labels(json_modal)),
            "o motivo do erro não foi mostrado",
        )
        self.assertEqual(dict(self.app.saved_alphabets), before)
        json_modal.dismiss()

    # ----------------- Navegação e performance -----------------
    def test_decrypt_now_does_not_rebuild_the_guess_grid(self):
        """A cada tecla não se pode recriar a grelha de palpites inteira."""
        decrypt = self.app.decrypt_screen
        decrypt.switch_mode("B")
        decrypt.cipher_input.text = " ".join(f"T{i}" for i in range(60))
        decrypt._refresh_guesses(0)
        # Cópia: _rebuild_guess_fields muta o próprio dicionário de campos.
        fields = dict(decrypt.guess_inputs)
        self.assertIn("T0", fields)

        decrypt.cipher_input.text += " U"
        decrypt.decrypt_now()
        # O widget continua o mesmo: a reconstrução fica no debounce de 0,2 s.
        self.assertIs(decrypt.guess_inputs["T0"], fields["T0"])
        self.assertIsNotNone(decrypt._guess_refresh_event)
        self.assertTrue(decrypt.decrypted_output.text)

        decrypt._refresh_guesses(0)
        self.assertIsNot(decrypt.guess_inputs["T0"], fields["T0"])
        self.assertIn("U", decrypt.cipher_input.text)

    def test_guess_fields_keep_focus_while_typing(self):
        """Escrever um palpite não pode destruir o campo que está a receber texto."""
        decrypt = self.app.decrypt_screen
        decrypt.switch_mode("B")
        decrypt.cipher_input.text = "X Y"
        decrypt._refresh_guesses(0)
        field = decrypt.guess_inputs["X"]
        field.text = "A"
        self.assertIs(decrypt.guess_inputs["X"], field)

    def test_escape_returns_to_editor_before_exiting(self):
        """Voltar/Escape deve navegar, não encerrar a app a meio de um fluxo."""
        self.app.switch_screen("vault")
        self.assertTrue(self.app._on_window_key_down(None, 27, 0, None, []))
        self.assertEqual(self.app.current_tab, "editor")
        self.assertFalse(self.app._on_window_key_down(None, 27, 0, None, []))

    def test_escape_does_not_steal_the_event_from_an_open_dialog(self):
        from ui.components.dialogs import has_open_modal, show_confirm_dialog

        modal = show_confirm_dialog("Titulo", "Mensagem", on_confirm=lambda: None)
        self.addCleanup(modal.dismiss)
        self.assertTrue(has_open_modal())
        self.app.switch_screen("vault")
        self.assertFalse(self.app._on_window_key_down(None, 27, 0, None, []))
        self.assertEqual(self.app.current_tab, "vault")
        modal.dismiss()
        self.assertFalse(has_open_modal())

    # ----------------- Estado visual e preferências -----------------
    def test_disabled_button_no_longer_looks_clickable(self):
        """Um botão desativado tem de parecer desativado, não primário."""
        decrypt = self.app.decrypt_screen
        decrypt.switch_mode("B")
        decrypt.cipher_input.text = " ".join(f"T{i}" for i in range(45))
        decrypt._refresh_guesses(0)
        pager_buttons = [
            button
            for button in self._walk(decrypt.guesses_container)
            if isinstance(button, AppButton) and button.text in ("Anterior", "Seguinte")
        ]
        previous = next(b for b in pager_buttons if b.text == "Anterior")
        following = next(b for b in pager_buttons if b.text == "Seguinte")
        self.assertTrue(previous.disabled, "na primeira página não há anterior")
        self.assertFalse(following.disabled)

        fill, text, _ = previous._resolve_colors("secondary")
        self.assertEqual(tuple(text), main.THEME["text_secondary"])
        self.assertEqual(tuple(fill), main.THEME["bg_surface"])
        self.assertEqual(tuple(previous._theme_fill_color.rgba), main.THEME["bg_surface"])

        # Reabilitar tem de devolver a cor da variante.
        following.disabled = True
        self.assertEqual(
            tuple(following._theme_fill_color.rgba), main.THEME["bg_surface"]
        )
        following.disabled = False
        self.assertEqual(
            tuple(following._theme_fill_color.rgba), main.THEME["bg_elevated"]
        )

        previous.dispatch("on_release")
        self.assertEqual(decrypt._guess_page, 0)
        following.dispatch("on_release")
        self.assertEqual(decrypt._guess_page, 1)

    def test_vault_shows_only_the_data_file_name(self):
        self.app.switch_screen("vault")
        self.assertIn(
            self.app.storage_file_path.name, self.app.vault_screen.file_info_label.text
        )
        self.assertNotIn(
            str(self.app.storage_file_path.parent),
            self.app.vault_screen.file_info_label.text,
        )

    def test_accent_preference_defaults_off_and_persists(self):
        encrypt = self.app.encrypt_screen
        self.assertFalse(encrypt.remove_accents)
        self.assertNotIn("ON", encrypt.btn_accents_toggle.text)

        encrypt.btn_accents_toggle.dispatch("on_release")
        self.assertTrue(self.app.prefs["remove_accents"])
        self.assertTrue(self.app.flush_autosave())

        reloaded = main.AlphabetRepository(self.path)
        reloaded.load()
        self.assertTrue(reloaded.saved_prefs.get("remove_accents"))

    def test_classical_screen_vigenere_roundtrip(self):
        screen = self.app.classical_screen
        self.assertEqual(self.app.screen_manager.screen_names.count("classical"), 1)
        screen.key_input.text = "lemon"
        screen.input_field.text = "attackatdawn"
        self.assertEqual(screen.run(), "lxfopvefrnhr")
        screen._set_mode("decrypt")
        screen.input_field.text = "lxfopvefrnhr"
        self.assertEqual(screen.run(), "attackatdawn")

    def test_keyword_and_affine_presets_apply(self):
        self.assertTrue(self.app.apply_keyword_alphabet("segredo"))
        self.assertEqual(self.app.mapping["A"], "S")
        self.assertTrue(self.app.flush_autosave())
        self.assertFalse(self.app.apply_affine_alphabet(2, 3))
        self.assertTrue(self.app.apply_affine_alphabet(5, 8))
        self.assertEqual(self.app.mapping["A"], "I")

    def test_duplicate_search_and_metadata_in_vault(self):
        self.assertIsNone(self.app.save_named_alphabet("BaseDup"))
        self.assertIsNone(self.app.duplicate_alphabet("BaseDup"))
        self.assertIn("BaseDup (2)", self.app.saved_alphabets)
        self.assertIn("BaseDup", self.app.alphabet_metadata)
        self.app.flush_autosave()
        import json as _json

        stored = _json.loads(self.path.read_text(encoding="utf-8"))
        self.assertIn("BaseDup", stored.get("metadata", {}))

        vault = self.app.vault_screen
        vault.search_input.text = "basedup"
        vault.refresh_list()
        self.assertEqual(len(vault.cards_container.children), 2)  # BaseDup + cópia

    def test_master_password_encrypts_and_unlocks_vault(self):
        self.assertIsNone(self.app.save_named_alphabet("CoisaSecreta"))
        passphrase = "frase mestra de teste longa"
        self.assertIsNone(self.app.set_master_passphrase(passphrase))
        raw = self.path.read_text(encoding="utf-8")
        self.assertIn("kryphrasis_encrypted_vault", raw)
        self.assertNotIn("CoisaSecreta", raw)

        self.assertIsNotNone(self.app.unlock_vault("passphrase errada qualquer"))
        self.assertIsNone(self.app.unlock_vault(passphrase))
        self.assertIn("CoisaSecreta", self.app.saved_alphabets)
        self.assertFalse(self.app._vault_locked)
        # continua cifrado em disco
        self.assertIn("kryphrasis_encrypted_vault",
                      self.path.read_text(encoding="utf-8"))

    def test_qr_dialog_opens_for_active_alphabet(self):
        import importlib.util

        if importlib.util.find_spec("segno") is None:
            self.skipTest("segno não instalado")
        from ui.components.dialogs import has_open_modal

        self.app.vault_screen._show_qr_dialog('{"name": "T", "mapping": {"A": "Δ"}}', "QR: T")
        self.assertTrue(has_open_modal())

    def test_qr_image_imports_alphabet(self):
        import importlib.util
        import io as _io

        if importlib.util.find_spec("segno") is None or importlib.util.find_spec("zxingcpp") is None:
            self.skipTest("segno/zxing-cpp não instalados")
        import segno as _segno

        from core.qr import decode_qr_from_image_bytes

        payload = self.app.export_active_json()
        buffer = _io.BytesIO()
        _segno.make(payload, error="m").save(buffer, kind="png", scale=10, border=4)
        text = decode_qr_from_image_bytes(buffer.getvalue())
        self.assertEqual(text, payload)
        self.app.vault_screen._handle_imported_file_text(text)
        self.assertEqual(self.app.active_alphabet_name, "Cifra inicial (2)")

    def test_drafts_not_stored_by_default(self):
        self.app.encrypt_screen.input_field.text = "rascunho que não deve persistir"
        self.assertNotIn("draft_encrypt", self.app.prefs)

    def test_drafts_persist_when_opted_in(self):
        self.app.set_preference("keep_drafts", True)
        self.app.encrypt_screen.input_field.text = "rascunho cifrar 123"
        self.app.decrypt_screen.set_cipher_text("Δ Ω Ψ")
        self.assertTrue(self.app.flush_autosave())
        reloaded = main.AlphabetRepository(self.path)
        reloaded.load()
        self.assertEqual(reloaded.saved_prefs.get("draft_encrypt"), "rascunho cifrar 123")
        self.assertEqual(reloaded.saved_prefs.get("draft_decrypt"), "Δ Ω Ψ")

    def test_drafts_are_sealed_when_master_enabled(self):
        passphrase = "frase mestra de teste longa"
        self.assertIsNone(self.app.set_master_passphrase(passphrase))
        self.assertTrue(self.app.drafts_enabled())
        self.app.set_draft("encrypt", "texto rascunho selado xyz")
        self.assertTrue(self.app.flush_autosave())
        raw = self.path.read_text(encoding="utf-8")
        self.assertIn("kryphrasis_encrypted_vault", raw)
        self.assertNotIn("texto rascunho selado xyz", raw)
        reloaded = main.AlphabetRepository(self.path)
        reloaded.load()
        self.assertTrue(reloaded.needs_passphrase)
        _saved, _active = reloaded.unlock(passphrase)
        self.assertEqual(reloaded.saved_prefs.get("draft_encrypt"),
                         "texto rascunho selado xyz")

    def test_shared_text_opens_decrypt_tab(self):
        # Arranque a frio e on_new_intent partilham o mesmo caminho.
        self.assertTrue(self.app._apply_shared_text("CIFRADO-SHARE-123"))
        self.assertEqual(self.app.decrypt_screen.cipher_input.text, "CIFRADO-SHARE-123")
        self.assertEqual(self.app.current_tab, "decrypt")

        class _FakeIntent:
            def getStringExtra(self, key):
                return "SEGUNDO-TEXTO-999"

        self.assertTrue(self.app._on_new_intent(_FakeIntent()))
        # O callback agenda na thread principal (Clock): bombear o relógio.
        from kivy.clock import Clock

        Clock.tick()
        self.assertEqual(self.app.decrypt_screen.cipher_input.text, "SEGUNDO-TEXTO-999")
        self.assertEqual(self.app.current_tab, "decrypt")
        self.assertFalse(self.app._apply_shared_text(""))

    def test_history_opt_in_records_and_clears(self):
        self.assertEqual(self.app.get_history(), [])
        self.app.record_history("cifrado", "Δ Ω")
        self.assertEqual(self.app.get_history(), [])  # opt-in desligado por omissão
        self.app.set_preference("keep_history", True)
        self.app.record_history("cifrado", "Δ Ω")
        self.assertEqual(self.app.get_history()[0]["text"], "Δ Ω")
        self.app.clear_history()
        self.assertEqual(self.app.get_history(), [])


if __name__ == "__main__":
    unittest.main()
