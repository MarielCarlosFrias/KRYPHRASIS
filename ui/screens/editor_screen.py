"""Tela de Edição e Configuração do Alfabeto Secreto."""

from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from core.cipher import generate_identity_mapping
from core.constants import BASE_CHARS, CHAR_NAMES
from core.i18n import tr
from core.validator import fold_source_key, inspect_mapping
from ui.components.buttons import AppButton
from ui.components.dialogs import AppPopup, show_confirm_dialog, show_input_dialog
from ui.components.inputs import AppTextInput
from ui.theme import SYMBOL_FONT, THEME, apply_surface, format_count, make_label


class EditorScreen(Screen):
    """Tela para personalização, geração e validação de correspondências do alfabeto."""

    def __init__(self, app_controller, **kwargs):
        super().__init__(**kwargs)
        self.app = app_controller
        self.editor_fields: dict[str, AppTextInput] = {}
        self.row_widgets: dict[str, BoxLayout] = {}
        self._ordered_chars = []
        self.search_query: str = ""
        self._build_ui()

    def _build_ui(self):
        root = BoxLayout(orientation="vertical", padding=[dp(8), dp(8)], spacing=dp(10))

        # 1. Barra de Ações Rápidas (4 botões principais com ícones reais)
        self.actions_grid = GridLayout(
            cols=2 if Window.width < dp(560) else 4,
            size_hint_y=None,
            height=dp(104) if Window.width < dp(560) else dp(50),
            spacing=dp(8),
        )
        btn_random = AppButton(text="Aleatório", icon_name="dice", variant="primary", height=48)
        btn_random.bind(on_release=lambda *_: self._confirm_mapping_action(
            "Gerar alfabeto aleatório?",
            "Todos os tokens atuais serão substituídos por novos símbolos aleatórios.",
            self.app.randomize_alphabet,
            "Gerar",
        ))

        btn_presets = AppButton(text="Modelos", icon_name="sliders", variant="secondary", height=48)
        btn_presets.bind(on_release=lambda *_: self._open_presets_dialog())

        btn_invert = AppButton(text="Inverter", icon_name="swap", variant="indigo", height=48)
        btn_invert.bind(on_release=lambda *_: self.app.invert_current_alphabet())

        btn_clear = AppButton(text="Limpar", icon_name="trash", variant="danger_subtle", height=48)
        btn_clear.bind(on_release=lambda *_: self._confirm_mapping_action(
            "Limpar todo o alfabeto?",
            "Todos os tokens serão removidos. Poderá anular com Anular (Ctrl+Z).",
            self.app.clear_current_alphabet,
            "Limpar",
            True,
        ))

        self.actions_grid.add_widget(btn_random)
        self.actions_grid.add_widget(btn_presets)
        self.actions_grid.add_widget(btn_invert)
        self.actions_grid.add_widget(btn_clear)
        root.add_widget(self.actions_grid)

        undo_grid = GridLayout(cols=2, size_hint_y=None, height=dp(42), spacing=dp(8))
        self.btn_undo = AppButton(
            text="Anular (Ctrl+Z)", variant="ghost", height=42, font_size=11
        )
        self.btn_undo.bind(on_release=lambda *_: self.app.undo())
        self.btn_redo = AppButton(
            text="Refazer (Ctrl+Y)", variant="ghost", height=42, font_size=11
        )
        self.btn_redo.bind(on_release=lambda *_: self.app.redo())
        undo_grid.add_widget(self.btn_undo)
        undo_grid.add_widget(self.btn_redo)
        root.add_widget(undo_grid)

        # 2. Card de Resumo de Status, Busca e Adição de Símbolo Personalizado
        status_card = BoxLayout(
            orientation="vertical",
            size_hint_y=None,
            height=dp(146),
            padding=[dp(12), dp(8)],
            spacing=dp(6),
        )
        apply_surface(status_card, THEME["bg_surface"], radius=10, outline_color=THEME["border"])

        top_row = BoxLayout(size_hint_y=None, height=dp(28), spacing=dp(8))
        self.summary_label = make_label(
            "[OK] Mapeamento Válido", height=28, color=THEME["emerald"], font_size=12, bold=True
        )
        self.count_badge = make_label(
            "0 mapeados", height=28, color=THEME["text_secondary"], font_size=11, halign="right"
        )
        self.summary_label.shorten = True
        self.summary_label.shorten_from = "right"
        top_row.add_widget(self.summary_label)
        top_row.add_widget(self.count_badge)
        status_card.add_widget(top_row)

        # Barra com Busca e Botão de Adicionar Símbolo
        search_row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        self.search_input = AppTextInput(
            hint="Filtrar carácter (ex.: A, 9, @, espaço)...",
            height=48,
            font_size=13,
        )
        self.search_input.bind(text=self._on_search_change)
        search_row.add_widget(self.search_input)

        btn_add_custom = AppButton(
            text="Adicionar",
            icon_name="plus",
            variant="secondary",
            height=48,
            font_size=11,
            size_hint_x=0.35,
        )
        btn_add_custom.bind(on_release=lambda *_: self._open_add_custom_dialog())
        search_row.add_widget(btn_add_custom)
        status_card.add_widget(search_row)

        info_sub = make_label(
            "Um token por símbolo (sem espaços internos). Espaços não mapeados usam escape reservado.",
            height=20,
            color=THEME["text_secondary"],
            font_size=10,
        )
        status_card.add_widget(info_sub)
        root.add_widget(status_card)

        # 3. Grade rolável de caracteres
        scroll = ScrollView(bar_width=dp(6), scroll_type=["bars", "content"])
        self.grid_container = GridLayout(
            cols=1 if Window.width < dp(600) else 2,
            spacing=dp(8),
            size_hint_y=None,
        )
        self.grid_container.bind(minimum_height=self.grid_container.setter("height"))
        scroll.add_widget(self.grid_container)
        root.add_widget(scroll)

        self.add_widget(root)
        Window.bind(width=self._on_window_width)
        self._update_responsive_layout(Window.width)

    def _on_window_width(self, _window, width: int):
        self._update_responsive_layout(width)

    def _update_responsive_layout(self, width: int):
        """Adapta colunas e alturas sem remover/recriar nenhum campo."""
        compact_actions = width < dp(560)
        self.actions_grid.cols = 2 if compact_actions else 4
        self.actions_grid.height = dp(104) if compact_actions else dp(50)
        if width < dp(600):
            self.grid_container.cols = 1
        elif width < dp(940):
            self.grid_container.cols = 2
        elif width < dp(1220):
            self.grid_container.cols = 3
        else:
            self.grid_container.cols = 4

    def _open_presets_dialog(self):
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(14))
        apply_surface(box, THEME["bg_surface"], radius=12, outline_color=THEME["border"])

        popup = AppPopup(
            title="Modelos de Cifra Clássicos",
            content=box,
            size_hint=(0.82, None),
            height=dp(470),
        )

        presets = [
            ("Normal (A -> A)", "Repõe correspondência direta 1:1", self.app.reset_normal_alphabet),
            ("Cifra de César (+3)", "Desloca letras em 3 posições (A -> D)", lambda: self.app.apply_caesar_alphabet(3)),
            ("ROT-13 (+13)", "Deslocamento simétrico de 13 posições", lambda: self.app.apply_caesar_alphabet(13)),
            ("Atbash (A <-> Z)", "Espelhamento completo do alfabeto", self.app.apply_atbash_alphabet),
            ("César personalizado…", "Escolhe o deslocamento (1–25)", lambda: self._ask_caesar_shift()),
            ("Palavra-chave…", "Alfabeto misto derivado de uma palavra", lambda: self._ask_keyword()),
            ("Cifra afim…", "Escolhe a e b (c = a·x + b)", lambda: self._ask_affine()),
        ]

        for label, _desc, fn in presets:
            btn = AppButton(text=label, variant="secondary", height=44, font_size=13)

            def _apply(_b, action=fn):
                popup.dismiss()
                action()

            btn.bind(on_release=_apply)
            box.add_widget(btn)

        close_btn = AppButton(text="Cancelar", variant="ghost", height=40, font_size=12)
        close_btn.bind(on_release=lambda *_: popup.dismiss())
        box.add_widget(close_btn)
        popup.open()

    def _ask_caesar_shift(self):
        def _confirm(value: str):
            try:
                shift = int(value)
            except (TypeError, ValueError):
                return "Escreva um número inteiro entre 1 e 25."
            if not 1 <= shift <= 25:
                return "O deslocamento tem de estar entre 1 e 25."
            self.app.apply_caesar_alphabet(shift)
            return None

        show_input_dialog(
            title="César Personalizado",
            prompt="Deslocamento (1–25):",
            default_text="",
            on_confirm=_confirm,
            confirm_text="Aplicar",
        )

    def _ask_keyword(self):
        def _confirm(value: str):
            if not any(c.isalpha() for c in value):
                return "A palavra-chave precisa de pelo menos uma letra."
            self.app.apply_keyword_alphabet(value)
            return None

        show_input_dialog(
            title="Alfabeto por Palavra-chave",
            prompt="Palavra-chave:",
            default_text="",
            on_confirm=_confirm,
            confirm_text="Aplicar",
        )

    def _ask_affine(self):
        def _confirm(value: str):
            parts = value.replace(",", " ").split()
            if len(parts) != 2:
                return "Escreva dois números: a e b (ex.: 5 8)."
            try:
                a_value, b_value = int(parts[0]), int(parts[1])
            except ValueError:
                return "Escreva dois números inteiros: a e b (ex.: 5 8)."
            self.app.apply_affine_alphabet(a_value, b_value)
            return None

        show_input_dialog(
            title="Cifra Afim",
            prompt="Valores a e b (ex.: 5 8):",
            default_text="",
            on_confirm=_confirm,
            confirm_text="Aplicar",
        )

    @staticmethod
    def _confirm_mapping_action(title, message, action, confirm_text, is_danger=False):
        show_confirm_dialog(
            title=title,
            message=message,
            on_confirm=action,
            confirm_text=confirm_text,
            is_danger=is_danger,
        )

    def _open_add_custom_dialog(self):
        def _on_confirm(custom_char: str):
            # Não usar upper(): expansões Unicode como ß→SS mudam o símbolo pedido.
            char_clean = custom_char.strip()
            if not char_clean:
                return "Escreva ao menos um carácter para adicionar ao alfabeto."
            if len(char_clean) > 24:
                return "O símbolo ou sequência deve ter no máximo 24 caracteres."

            known_chars = list(BASE_CHARS) + list(self.app.mapping.keys())
            existing_char = next(
                (char for char in known_chars if fold_source_key(char) == fold_source_key(char_clean)),
                None,
            )
            if existing_char is not None:
                return f"O carácter '{char_clean}' já existe como '{existing_char}'."
            source_validation = inspect_mapping({char_clean: "S"})
            if not source_validation.is_valid:
                return source_validation.summary

            # O gerador escolhe um token seguro mesmo se a origem for um marcador
            # reservado. Sufixos são acrescentados ao token seguro, não à origem.
            base_token = generate_identity_mapping([char_clean])[char_clean]
            used_tokens = {value.strip() for value in self.app.mapping.values()}
            token = base_token
            serial = 2
            while token in used_tokens:
                token = f"{base_token}_{serial}"
                serial += 1
            self.app.set_symbol_token(char_clean, token)
            self.refresh_all()
            self.app.notify(f"Símbolo '{char_clean}' adicionado")
            return None

        show_input_dialog(
            title="Adicionar Carácter Personalizado",
            prompt="Escreva o novo símbolo ou letra (ex: #, $, %, ç):",
            default_text="",
            on_confirm=_on_confirm,
            confirm_text="Adicionar",
            hint="Ex: #, $, %, ç...",
        )

    def _on_search_change(self, _instance, value: str):
        self.search_query = value.strip().casefold()
        # Filtrar só muda os pais das linhas; não recria campos, texturas ou canvas.
        self._apply_filter()

    def _apply_filter(self):
        self.grid_container.clear_widgets()
        for char in self._ordered_chars:
            if self.search_query and not (
                self.search_query in fold_source_key(char)
                or self.search_query in CHAR_NAMES.get(char, "").casefold()
            ):
                continue
            row = self.row_widgets.get(char)
            if row is not None:
                self.grid_container.add_widget(row)

    def update_validation(self, validation=None):
        """Atualiza apenas estados alterados, sem reconstruir nem retirar o foco."""
        val = validation if validation is not None else inspect_mapping(self.app.mapping)
        if val.is_valid:
            self.summary_label.text = tr(f"[OK] {tr(val.summary)}")
            self.summary_label.color = THEME["emerald"]
        else:
            problem_count = format_count(len(val.errors), "problema", "problemas")
            self.summary_label.text = tr(f"[!] {problem_count}: {tr(val.errors[0])}")
            self.summary_label.color = THEME["crimson"]

        self.count_badge.text = format_count(val.mapped_count, "mapeado", "mapeados")
        for char, field in self.editor_fields.items():
            has_error = char in val.conflict_keys
            if field.has_error != has_error:
                field.set_error_state(has_error)
        return val

    def update_undo_buttons(self):
        if getattr(self, "btn_undo", None) is not None:
            self.btn_undo.disabled = not self.app._undo_stack
            self.btn_redo.disabled = not self.app._redo_stack

    def refresh_all(self):
        """Reconstrói os campos e sincroniza todo o feedback do editor."""
        self.refresh_grid()
        self.update_validation()
        self.update_undo_buttons()

    def refresh_grid(self):
        """Reconstrói as linhas de acordo com o filtro de busca ativo."""
        self.grid_container.clear_widgets()
        self.editor_fields.clear()
        self.row_widgets.clear()

        all_chars = list(BASE_CHARS)
        for key in self.app.mapping:
            if key not in all_chars:
                all_chars.append(key)
        self._ordered_chars = all_chars

        val = inspect_mapping(self.app.mapping)
        conflict_keys = val.conflict_keys

        for char in all_chars:
            is_custom = char not in BASE_CHARS

            row = BoxLayout(
                size_hint_y=None,
                height=dp(58),
                spacing=dp(6),
                padding=[dp(10), dp(5)],
            )
            apply_surface(row, THEME["bg_surface"], radius=8, outline_color=THEME["border"])

            # Caixa destacada do Carácter; sequências recebem mais espaço e
            # valores excecionalmente longos são abreviados em vez de vazar.
            char_display = "ESP" if char == " " else char
            display_length = len(char_display)
            if char == " " or display_length <= 1:
                badge_width = 36
            else:
                badge_width = min(96, max(44, 12 * display_length + 8))
            char_badge = BoxLayout(
                size_hint=(None, None),
                size=(dp(badge_width), dp(36)),
                padding=[dp(2), dp(2)],
            )
            apply_surface(char_badge, THEME["bg_elevated"], radius=6, outline_color=THEME["border"])
            lbl_char = Label(
                text=char_display,
                font_name=SYMBOL_FONT,
                bold=True,
                font_size=dp(15 if display_length == 1 else 13 if display_length <= 4 else 11),
                color=THEME["text_primary"],
                halign="center",
                valign="middle",
                shorten=True,
            )
            lbl_char.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            char_badge.add_widget(lbl_char)
            row.add_widget(char_badge)

            # Rótulo curto apenas para pontuação/espaço/personalizados (evita repetição)
            if char in CHAR_NAMES:
                short_name = CHAR_NAMES[char].split(" ")[0].capitalize()
                lbl_name = make_label(short_name, height=36, color=THEME["text_secondary"], font_size=10)
                lbl_name.size_hint_x = 0.55
                row.add_widget(lbl_name)
            elif is_custom:
                lbl_name = make_label("Extra", height=36, color=THEME["indigo"], font_size=10, bold=True)
                lbl_name.size_hint_x = 0.4
                row.add_widget(lbl_name)

            # Seta indicativa limpa
            arrow = Label(text="→", font_name=SYMBOL_FONT, size_hint_x=None, width=dp(18), color=THEME["text_secondary"])
            row.add_widget(arrow)

            # Campo de entrada do token correspondente
            current_token = self.app.mapping.get(char, "")
            token_field = AppTextInput(
                text=current_token,
                hint="...",
                height=48,
                size_hint_x=1.0,
                font_size=14,
            )
            token_field.multiline = False
            token_field.set_error_state(char in conflict_keys)

            def _bind_change(_inst, value, target_char=char):
                self.app.set_symbol_token(target_char, value)

            token_field.bind(text=_bind_change)
            self.editor_fields[char] = token_field
            row.add_widget(token_field)

            # Botão de remover para caracteres extras
            if is_custom:
                btn_remove = AppButton(text="X", variant="danger", height=48, size_hint_x=None, width=dp(48), font_size=11)
                def _remove_custom(_b, target=char):
                    self.app.remove_symbol(target)
                btn_remove.bind(on_release=_remove_custom)
                row.add_widget(btn_remove)

            self.row_widgets[char] = row

        self._apply_filter()
