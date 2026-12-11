"""Ecrã de escrita e cifragem reativa com trabalho adiado por tecla."""
from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from core.i18n import tr
from core.secure_cipher import encrypt_with_passphrase
from ui.components.buttons import AppButton
from ui.components.dialogs import show_file_picker, show_info_dialog, show_input_dialog
from ui.components.inputs import AppTextInput
from ui.theme import THEME, apply_surface, format_count, make_label, make_wrapping_label


class EncryptScreen(Screen):
    """Cifra mensagens sem recalcular texturas em cada evento de teclado."""

    def __init__(self, app_controller, **kwargs):
        super().__init__(**kwargs)
        self.app = app_controller
        # A remoção de acentos destrói informação (ção → cao): só acontece se o
        # utilizador a pedir, e a escolha fica guardada entre sessões.
        self.remove_accents = bool(app_controller.prefs.get("remove_accents", False))
        self._encrypt_event = None
        self._last_encryption_key = None
        self._build_ui()

    def _build_ui(self):
        scroll = ScrollView(bar_width=dp(6), scroll_type=["bars", "content"])
        body = BoxLayout(
            orientation="vertical",
            padding=[dp(12), dp(10)],
            spacing=dp(12),
            size_hint_y=None,
        )
        body.bind(minimum_height=body.setter("height"))

        self.cards_grid = GridLayout(
            cols=2 if Window.width >= dp(720) else 1,
            size_hint_y=None,
            spacing=dp(12),
        )
        self.cards_grid.bind(minimum_height=self.cards_grid.setter("height"))

        input_card = BoxLayout(
            orientation="vertical", size_hint_y=None,
            padding=[dp(12), dp(10)], spacing=dp(8),
        )
        input_card.bind(minimum_height=input_card.setter("height"))
        apply_surface(input_card, THEME["bg_surface"], radius=10, outline_color=THEME["border"])

        input_header = BoxLayout(size_hint_y=None, height=dp(26))
        input_header.add_widget(
            make_label("TEXTO ORIGINAL", height=26, color=THEME["text_primary"], font_size=13, bold=True)
        )
        self.char_count_label = make_label(
            "0 caracteres", height=26, color=THEME["text_secondary"], font_size=11, halign="right"
        )
        input_header.add_widget(self.char_count_label)
        input_card.add_widget(input_header)

        self.input_field = AppTextInput(
            text=self.app.encrypt_source_text,
            hint="Escreva ou cole a mensagem a ser cifrada...",
            multiline=True,
            height=130,
            font_size=14,
        )
        self.input_field.bind(text=self._on_input_change)
        input_card.add_widget(self.input_field)

        opts_row = BoxLayout(size_hint_y=None, height=dp(48))
        self.btn_accents_toggle = AppButton(
            text="Remover acentos (Á→A, Ç→C): ON",
            variant="emerald_subtle",
            height=48,
            font_size=11,
        )
        self.btn_accents_toggle.bind(on_release=lambda *_: self._toggle_accents())
        opts_row.add_widget(self.btn_accents_toggle)
        input_card.add_widget(opts_row)
        quick_actions = GridLayout(cols=4, size_hint_y=None, height=dp(48), spacing=dp(8))
        self.btn_paste_input = AppButton(
            text="Colar", icon_name="paste", variant="secondary", height=48, font_size=12
        )
        self.btn_paste_input.bind(on_release=lambda *_: self.paste_input())
        self.btn_clear_input = AppButton(
            text="Limpar", icon_name="eraser", variant="ghost", height=48, font_size=12
        )
        self.btn_clear_input.bind(on_release=lambda *_: self.clear_input())
        btn_open_file = AppButton(
            text="Abrir .txt", variant="secondary", height=48, font_size=11
        )
        btn_open_file.bind(on_release=lambda *_: self.open_text_file())
        btn_save_file = AppButton(
            text="Guardar .txt", variant="secondary", height=48, font_size=11
        )
        btn_save_file.bind(on_release=lambda *_: self.save_text_file())
        quick_actions.add_widget(self.btn_paste_input)
        quick_actions.add_widget(self.btn_clear_input)
        quick_actions.add_widget(btn_open_file)
        quick_actions.add_widget(btn_save_file)
        input_card.add_widget(quick_actions)
        self.cards_grid.add_widget(input_card)

        output_card = BoxLayout(
            orientation="vertical", size_hint_y=None,
            padding=[dp(12), dp(10)], spacing=dp(8),
        )
        output_card.bind(minimum_height=output_card.setter("height"))
        apply_surface(output_card, THEME["bg_surface"], radius=10, outline_color=THEME["border"])
        out_header = BoxLayout(size_hint_y=None, height=dp(26))
        out_header.add_widget(
            make_label("RESULTADO CIFRADO", height=26, color=THEME["emerald"], font_size=13, bold=True)
        )
        self.token_count_label = make_label(
            "0 tokens", height=26, color=THEME["text_secondary"], font_size=11, halign="right"
        )
        out_header.add_widget(self.token_count_label)
        output_card.add_widget(out_header)

        self.output_field = AppTextInput(
            text="", multiline=True, height=130, readonly=True, font_size=14
        )
        output_card.add_widget(self.output_field)
        self.encrypt_error_label = make_wrapping_label("", color=THEME["crimson"], font_size=11)
        output_card.add_widget(self.encrypt_error_label)
        btn_copy = AppButton(
            text="Copiar Resultado Cifrado", icon_name="copy", variant="secondary", height=48, font_size=12
        )
        btn_copy.bind(on_release=lambda *_: self.copy_result())
        output_card.add_widget(btn_copy)
        self.cards_grid.add_widget(output_card)

        body.add_widget(self.cards_grid)

        actions_grid = GridLayout(cols=2, size_hint_y=None, height=dp(48), spacing=dp(10))
        btn_encrypt = AppButton(
            text="Cifrar Texto", icon_name="lock", variant="primary", height=48, font_size=13
        )
        btn_encrypt.bind(on_release=lambda *_: self.encrypt_now())
        btn_send_decrypt = AppButton(
            text="Enviar para Decifrar", icon_name="send", variant="indigo", height=48, font_size=13
        )
        btn_send_decrypt.bind(on_release=lambda *_: self.send_to_decrypt())
        actions_grid.add_widget(btn_encrypt)
        actions_grid.add_widget(btn_send_decrypt)
        body.add_widget(actions_grid)

        btn_seal = AppButton(
            text="Selar com Palavra-passe (cifragem autenticada real)",
            icon_name="lock", variant="emerald_subtle", height=48, font_size=12,
        )
        btn_seal.bind(on_release=lambda *_: self.ask_passphrase_and_seal())
        body.add_widget(btn_seal)

        scroll.add_widget(body)
        self.add_widget(scroll)
        Window.bind(width=self._on_window_width)
        self._sync_accents_button()

    def _on_window_width(self, _window, width: int):
        self.cards_grid.cols = 2 if width >= dp(720) else 1

    def cancel_pending(self):
        if self._encrypt_event is not None:
            self._encrypt_event.cancel()
            self._encrypt_event = None

    def _toggle_accents(self):
        self.remove_accents = not self.remove_accents
        self._sync_accents_button()
        self.app.set_preference("remove_accents", self.remove_accents)
        self.encrypt_now()

    def _sync_accents_button(self):
        if self.remove_accents:
            self.btn_accents_toggle.text = tr("Remover acentos (Á→A, Ç→C): ON")
            self.btn_accents_toggle.set_variant("emerald_subtle")
        else:
            self.btn_accents_toggle.text = tr("Remover acentos: OFF (Manter originais)")
            self.btn_accents_toggle.set_variant("outline")

    def _on_input_change(self, _instance, value: str):
        self.app.encrypt_source_text = value
        self.app.set_draft("encrypt", value)
        self.update_counts()
        self.cancel_pending()
        self._encrypt_event = Clock.schedule_once(self.encrypt_now, 0.12)

    def update_counts(self):
        self.char_count_label.text = format_count(
            len(self.input_field.text), "carácter", "caracteres"
        )

    def encrypt_now(self, _dt=None):
        self.cancel_pending()
        self.update_counts()
        key = (self.input_field.text, self.remove_accents, dict(self.app.mapping))
        if key == self._last_encryption_key:
            return
        error = self.app.get_mapping_error()
        if error:
            if self.output_field.text:
                self.output_field.text = ""
            self.encrypt_error_label.text = error
            self.token_count_label.text = "0 tokens"
            self._last_encryption_key = key
            return

        value = self.app.run_encryption(
            self.input_field.text, remove_accents=self.remove_accents
        )
        if self.output_field.text != value:
            self.output_field.text = value
        self.encrypt_error_label.text = ""
        self.token_count_label.text = format_count(len(value.split()), "token", "tokens")
        self._last_encryption_key = key

    def seal_with_passphrase(self, passphrase: str) -> str | None:
        """Sela o texto atual; erro legível ou None. Substitui o resultado.

        Fixa a chave da última cifragem de substituição para que um
        `encrypt_now` imediato (ex.: copiar) não volte a mostrar o
        texto cifrado por substituição em vez do selo.
        """
        text = self.input_field.text
        if not text:
            return "Escreva uma mensagem antes de selar."
        if len(passphrase) < 8:
            return "Use uma palavra-passe de pelo menos 8 caracteres."
        sealed = encrypt_with_passphrase(text, passphrase)
        if self.output_field.text != sealed:
            self.output_field.text = sealed
        self.encrypt_error_label.text = ""
        self.token_count_label.text = format_count(1, "token selado", "tokens selados")
        self._last_encryption_key = (text, self.remove_accents, dict(self.app.mapping))
        return None

    def ask_passphrase_and_seal(self):
        if not self.input_field.text:
            self.app.notify("Escreva uma mensagem antes de selar", error=True)
            return

        def _confirm(passphrase: str) -> str | None:
            error = self.seal_with_passphrase(passphrase)
            if error:
                return error
            self.app.notify("Mensagem selada; só abre com esta palavra-passe")
            return None

        show_input_dialog(
            "Selar Mensagem",
            "Palavra-passe do selo (mín. 8 caracteres):",
            "",
            _confirm,
            confirm_text="Selar",
            hint="frase longa e única...",
            password=True,
            confirm_password=True,
            strength=True,
        )

    def paste_input(self):
        try:
            text = Clipboard.paste() or ""
        except Exception as exc:
            show_info_dialog("Erro", f"Não foi possível aceder à área de transferência: {exc}")
            return
        if not text:
            self.app.notify("A área de transferência está vazia", error=True)
            return
        self.input_field.text = text
        self.encrypt_now()
        self.app.notify("Texto original colado")

    def clear_input(self):
        self.input_field.text = ""
        self.encrypt_now()

    def open_text_file(self):
        def _on_select(path):
            try:
                from pathlib import Path as _Path

                self.input_field.text = _Path(path).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                show_info_dialog("Não foi possível ler o ficheiro", str(exc))
                return
            self.encrypt_now()
            self.app.notify("Ficheiro de texto carregado")

        show_file_picker("Abrir Ficheiro de Texto", _on_select,
                         filters=[("Texto", ["*.txt"])])

    def save_text_file(self):
        self.encrypt_now()
        content = self.output_field.text.strip()
        if not content:
            self.app.notify("Não há resultado cifrado para guardar", error=True)
            return

        def _on_select(path):
            try:
                from pathlib import Path as _Path

                _Path(path).write_text(content, encoding="utf-8")
            except OSError as exc:
                show_info_dialog("Não foi possível guardar o ficheiro", str(exc))
                return
            self.app.notify("Resultado cifrado guardado em ficheiro")

        show_file_picker("Guardar Resultado Cifrado", _on_select, save_mode=True,
                         default_filename="kryphrasis_cifrado.txt")

    def send_to_decrypt(self):
        self.encrypt_now()
        if self.encrypt_error_label.text:
            show_info_dialog("Alfabeto inválido", self.encrypt_error_label.text)
            return
        if not self.output_field.text:
            self.app.notify("Escreva uma mensagem antes de enviar", error=True)
            return
        self.app.record_history("cifrado", self.output_field.text)
        self.app.transfer_to_decrypt(self.output_field.text)

    def copy_result(self):
        self.encrypt_now()
        text_to_copy = self.output_field.text.strip()
        if not text_to_copy:
            self.app.notify("Não há resultado cifrado para copiar", error=True)
            return
        try:
            Clipboard.copy(text_to_copy)
            self.app.record_history("cifrado", text_to_copy)
            self.app.notify("Resultado cifrado copiado")
        except Exception as exc:
            show_info_dialog("Erro", f"Não foi possível aceder à área de transferência: {exc}")
