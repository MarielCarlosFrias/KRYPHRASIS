"""Ecrã de cifras clássicas autónomas: Vigenère e Playfair por chave."""

from pathlib import Path

from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from core.classical import (
    playfair_decrypt,
    playfair_encrypt,
    playfair_square,
    vigenere_decrypt,
    vigenere_encrypt,
)
from ui.components.buttons import AppButton
from ui.components.dialogs import show_file_picker, show_info_dialog
from ui.components.inputs import AppTextInput
from ui.theme import THEME, apply_surface, make_label, make_wrapping_label


class ClassicalScreen(Screen):
    """Vigenère/Playfair com chave, ficheiros .txt e copiar/colar."""

    def __init__(self, app_controller, **kwargs):
        super().__init__(**kwargs)
        self.app = app_controller
        self.cipher_name = "vigenere"
        self.mode = "encrypt"
        self._build_ui()
        Window.bind(width=self._on_window_width)

    def _on_window_width(self, _window=None, width=None):
        current = Window.width if width is None else width
        self.selector_grid.cols = 2 if current < dp(600) else 4

    def _build_ui(self):
        scroll = ScrollView(bar_width=dp(6), scroll_type=["bars", "content"])
        body = BoxLayout(orientation="vertical", padding=[dp(12), dp(10)],
                         spacing=dp(10), size_hint_y=None)
        body.bind(minimum_height=body.setter("height"))

        self.selector_grid = GridLayout(
            cols=2 if Window.width < dp(600) else 4,
            spacing=dp(8), size_hint_y=None, height=dp(48))
        self.btn_vigenere = AppButton(text="Vigenère", variant="primary", height=48, font_size=12)
        self.btn_playfair = AppButton(text="Playfair", variant="secondary", height=48, font_size=12)
        self.btn_encrypt = AppButton(text="Cifrar", icon_name="lock", variant="secondary", height=48, font_size=12)
        self.btn_decrypt = AppButton(text="Decifrar", icon_name="unlock", variant="secondary", height=48, font_size=12)
        self.btn_vigenere.bind(on_release=lambda *_: self._set_cipher("vigenere"))
        self.btn_playfair.bind(on_release=lambda *_: self._set_cipher("playfair"))
        self.btn_encrypt.bind(on_release=lambda *_: self._set_mode("encrypt"))
        self.btn_decrypt.bind(on_release=lambda *_: self._set_mode("decrypt"))
        for btn in (self.btn_vigenere, self.btn_playfair, self.btn_encrypt, self.btn_decrypt):
            self.selector_grid.add_widget(btn)
        body.add_widget(self.selector_grid)

        key_card = BoxLayout(orientation="vertical", size_hint_y=None,
                             padding=[dp(12), dp(10)], spacing=dp(8))
        key_card.bind(minimum_height=key_card.setter("height"))
        apply_surface(key_card, THEME["bg_surface"], radius=10, outline_color=THEME["border"])
        key_card.add_widget(make_label("PALAVRA-CHAVE", height=24,
                                       color=THEME["text_primary"], font_size=12, bold=True))
        self.key_input = AppTextInput(text="", hint="palavra-chave (ex.: segredo)",
                                      multiline=False, height=48, font_size=13)
        self.key_input.bind(text=lambda *_: self.run())
        key_card.add_widget(self.key_input)
        self.square_label = make_wrapping_label("", color=THEME["text_secondary"], font_size=11)
        key_card.add_widget(self.square_label)
        body.add_widget(key_card)

        text_card = BoxLayout(orientation="vertical", size_hint_y=None,
                              padding=[dp(12), dp(10)], spacing=dp(8))
        text_card.bind(minimum_height=text_card.setter("height"))
        apply_surface(text_card, THEME["bg_surface"], radius=10, outline_color=THEME["border"])
        text_card.add_widget(make_label("TEXTO", height=24,
                                        color=THEME["text_primary"], font_size=12, bold=True))
        self.input_field = AppTextInput(text="", hint="Escreva ou cole o texto...",
                                        multiline=True, height=110, font_size=14)
        self.input_field.bind(text=lambda *_: self.run())
        text_card.add_widget(self.input_field)
        file_row = GridLayout(cols=3, spacing=dp(8), size_hint_y=None, height=dp(48))
        btn_open = AppButton(text="Abrir .txt", variant="secondary", height=48, font_size=11)
        btn_save = AppButton(text="Guardar .txt", variant="secondary", height=48, font_size=11)
        btn_paste = AppButton(text="Colar", icon_name="paste", variant="secondary", height=48, font_size=11)
        btn_open.bind(on_release=lambda *_: self.open_file())
        btn_save.bind(on_release=lambda *_: self.save_file())
        btn_paste.bind(on_release=lambda *_: self.paste_text())
        for btn in (btn_open, btn_save, btn_paste):
            file_row.add_widget(btn)
        text_card.add_widget(file_row)
        body.add_widget(text_card)

        out_card = BoxLayout(orientation="vertical", size_hint_y=None,
                             padding=[dp(12), dp(10)], spacing=dp(8))
        out_card.bind(minimum_height=out_card.setter("height"))
        apply_surface(out_card, THEME["bg_surface"], radius=10, outline_color=THEME["emerald"])
        out_card.add_widget(make_label("RESULTADO", height=24,
                                       color=THEME["emerald"], font_size=12, bold=True))
        self.output_field = AppTextInput(text="", multiline=True, height=110,
                                         readonly=True, font_size=14)
        out_card.add_widget(self.output_field)
        self.error_label = make_wrapping_label("", color=THEME["crimson"], font_size=11)
        out_card.add_widget(self.error_label)
        actions = GridLayout(cols=2, spacing=dp(8), size_hint_y=None, height=dp(48))
        btn_run = AppButton(text="Executar", icon_name="lock", variant="primary", height=48, font_size=12)
        btn_copy = AppButton(text="Copiar Resultado", icon_name="copy", variant="secondary", height=48, font_size=12)
        btn_run.bind(on_release=lambda *_: self.run())
        btn_copy.bind(on_release=lambda *_: self.copy_result())
        actions.add_widget(btn_run)
        actions.add_widget(btn_copy)
        out_card.add_widget(actions)
        body.add_widget(out_card)

        scroll.add_widget(body)
        self.add_widget(scroll)
        self._sync_selector()

    def _sync_selector(self):
        self.btn_vigenere.set_variant("primary" if self.cipher_name == "vigenere" else "secondary")
        self.btn_playfair.set_variant("primary" if self.cipher_name == "playfair" else "secondary")
        self.btn_encrypt.set_variant("primary" if self.mode == "encrypt" else "secondary")
        self.btn_decrypt.set_variant("primary" if self.mode == "decrypt" else "secondary")
        if self.cipher_name == "playfair" and self.key_input.text.strip():
            try:
                rows = playfair_square(self.key_input.text)
                self.square_label.text = "Grelha Playfair: " + " / ".join(rows)
            except ValueError:
                self.square_label.text = ""
        else:
            self.square_label.text = ""

    def _set_cipher(self, name):
        self.cipher_name = name
        self._sync_selector()
        self.run()

    def _set_mode(self, mode):
        self.mode = mode
        self._sync_selector()
        self.run()

    def run(self, _dt=None):
        self._sync_selector()
        text = self.input_field.text
        key = self.key_input.text
        if not text:
            self.output_field.text = ""
            self.error_label.text = ""
            return ""
        try:
            if self.cipher_name == "vigenere":
                result = (vigenere_encrypt(text, key) if self.mode == "encrypt"
                          else vigenere_decrypt(text, key))
            else:
                result = (playfair_encrypt(text, key) if self.mode == "encrypt"
                          else playfair_decrypt(text, key))
        except ValueError as exc:
            self.output_field.text = ""
            self.error_label.text = str(exc)
            return ""
        self.output_field.text = result
        self.error_label.text = ""
        return result

    def paste_text(self):
        try:
            text = Clipboard.paste() or ""
        except Exception as exc:
            show_info_dialog("Erro", f"Não foi possível aceder à área de transferência: {exc}")
            return
        self.input_field.text = text
        self.run()

    def copy_result(self):
        result = self.run()
        if not result:
            self.app.notify("Não há resultado para copiar", error=True)
            return
        try:
            Clipboard.copy(result)
            self.app.notify("Resultado copiado")
        except Exception as exc:
            show_info_dialog("Erro", f"Não foi possível aceder à área de transferência: {exc}")

    def open_file(self):
        def _on_select(path):
            try:
                self.input_field.text = Path(path).read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                show_info_dialog("Não foi possível ler o ficheiro", str(exc))
                return
            self.run()

        show_file_picker("Abrir Ficheiro de Texto", _on_select,
                         filters=[("Texto", ["*.txt"])])

    def save_file(self):
        result = self.run()
        if not result:
            self.app.notify("Não há resultado para guardar", error=True)
            return

        def _on_select(path):
            try:
                Path(path).write_text(result, encoding="utf-8")
            except OSError as exc:
                show_info_dialog("Não foi possível guardar o ficheiro", str(exc))
                return
            self.app.notify("Resultado guardado em ficheiro")

        show_file_picker("Guardar Resultado", _on_select, save_mode=True,
                         default_filename="kryphrasis_classica.txt")
