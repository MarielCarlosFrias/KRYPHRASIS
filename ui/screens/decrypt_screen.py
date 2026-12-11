"""Decifragem por alfabeto, palpites, selo com palavra-passe ou solvedor."""

from concurrent.futures import ThreadPoolExecutor

from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from core.cipher import count_token_frequencies, suggest_frequency_guesses
from core.i18n import get_language, tr
from core.secure_cipher import decrypt_with_passphrase, is_sealed_token
from core.solver import solve_with_confidence
from ui.components.buttons import AppButton
from ui.components.dialogs import AppPopup, show_file_picker, show_info_dialog, show_input_dialog
from ui.components.inputs import AppTextInput
from ui.theme import (
    SYMBOL_FONT,
    THEME,
    apply_surface,
    format_count,
    make_label,
    make_wrapping_label,
)


class DecryptScreen(Screen):
    """Decifra com debounce e limita o número de campos criados por página."""

    GUESS_PAGE_SIZE = 40

    def __init__(self, app_controller, **kwargs):
        super().__init__(**kwargs)
        self.app = app_controller
        self.mode = "A"
        self.secure_passphrase = ""
        self._guess_confidence: dict[str, float] = {}
        self._secure_generation = 0
        self._secure_future = None
        self._secure_event = None
        self._solve_generation = 0
        self._solve_executor: ThreadPoolExecutor | None = None
        self._solve_future = None
        self._solve_event = None
        self.guesses: dict[str, str] = {}
        self.guess_inputs: dict[str, AppTextInput] = {}
        self.guess_grid: GridLayout | None = None
        self._guess_refresh_event = None
        self._decrypt_event = None
        self._guess_page = 0
        self._last_decryption_key = None
        self._build_ui()
        Window.bind(width=self._on_window_width)

    def _build_ui(self):
        scroll = ScrollView(bar_width=dp(6), scroll_type=["bars", "content"])
        self.body = BoxLayout(
            orientation="vertical", padding=[dp(12), dp(10)], spacing=dp(12), size_hint_y=None
        )
        self.body.bind(minimum_height=self.body.setter("height"))

        mode_grid = GridLayout(cols=3, size_hint_y=None, height=dp(48), spacing=dp(8))
        self.btn_mode_a = AppButton(
            text="A: Alfabeto", icon_name="lock", variant="primary", height=48, font_size=11
        )
        self.btn_mode_b = AppButton(
            text="B: Palpites", icon_name="unlock", variant="secondary", height=48, font_size=11
        )
        self.btn_mode_c = AppButton(
            text="C: Palavra-passe", icon_name="lock", variant="secondary", height=48, font_size=11
        )
        self.btn_mode_a.bind(on_release=lambda *_: self.switch_mode("A"))
        self.btn_mode_b.bind(on_release=lambda *_: self.switch_mode("B"))
        self.btn_mode_c.bind(on_release=lambda *_: self.switch_mode("C"))
        mode_grid.add_widget(self.btn_mode_a)
        mode_grid.add_widget(self.btn_mode_b)
        mode_grid.add_widget(self.btn_mode_c)
        self.body.add_widget(mode_grid)

        self.mode_config_box = BoxLayout(
            orientation="vertical", size_hint_y=None, height=dp(48), spacing=dp(8)
        )
        self.body.add_widget(self.mode_config_box)

        cipher_card = BoxLayout(
            orientation="vertical", size_hint_y=None,
            padding=[dp(12), dp(10)], spacing=dp(8),
        )
        cipher_card.bind(minimum_height=cipher_card.setter("height"))
        apply_surface(cipher_card, THEME["bg_surface"], radius=10, outline_color=THEME["border"])
        in_header = BoxLayout(size_hint_y=None, height=dp(26))
        in_header.add_widget(
            make_label("TEXTO CIFRADO", height=26, color=THEME["text_primary"], font_size=13, bold=True)
        )
        self.cipher_tokens_label = make_label(
            "0 tokens", height=26, color=THEME["text_secondary"], font_size=11, halign="right"
        )
        in_header.add_widget(self.cipher_tokens_label)
        cipher_card.add_widget(in_header)
        self.cipher_input = AppTextInput(
            text=self.app.decrypt_source_text,
            hint="Cole o texto cifrado com tokens separados por espaços...",
            multiline=True,
            height=85,
            font_size=14,
        )
        self.cipher_input.bind(text=self._on_cipher_text_change)
        cipher_card.add_widget(self.cipher_input)
        cipher_actions = GridLayout(cols=4, size_hint_y=None, height=dp(48), spacing=dp(8))
        self.btn_paste_cipher = AppButton(
            text="Colar", icon_name="paste", variant="secondary", height=48, font_size=12
        )
        self.btn_paste_cipher.bind(on_release=lambda *_: self.paste_cipher())
        self.btn_clear_cipher = AppButton(
            text="Limpar", icon_name="eraser", variant="ghost", height=48, font_size=12
        )
        self.btn_clear_cipher.bind(on_release=lambda *_: self.clear_cipher())
        btn_open_cipher = AppButton(
            text="Abrir .txt", variant="secondary", height=48, font_size=11
        )
        btn_open_cipher.bind(on_release=lambda *_: self.open_cipher_file())
        btn_save_cipher = AppButton(
            text="Guardar .txt", variant="secondary", height=48, font_size=11
        )
        btn_save_cipher.bind(on_release=lambda *_: self.save_cipher_file())
        cipher_actions.add_widget(self.btn_paste_cipher)
        cipher_actions.add_widget(self.btn_clear_cipher)
        cipher_actions.add_widget(btn_open_cipher)
        cipher_actions.add_widget(btn_save_cipher)
        cipher_card.add_widget(cipher_actions)
        self.body.add_widget(cipher_card)

        self.guesses_container = BoxLayout(
            orientation="vertical", size_hint_y=None, padding=[dp(12), dp(10)], spacing=dp(8)
        )
        self.guesses_container.bind(minimum_height=self.guesses_container.setter("height"))
        apply_surface(self.guesses_container, THEME["bg_surface"], radius=10, outline_color=THEME["border"])
        self.body.add_widget(self.guesses_container)

        out_card = BoxLayout(
            orientation="vertical", size_hint_y=None,
            padding=[dp(12), dp(10)], spacing=dp(8),
        )
        out_card.bind(minimum_height=out_card.setter("height"))
        apply_surface(out_card, THEME["bg_surface"], radius=10, outline_color=THEME["border"])
        out_card.add_widget(
            make_label("MENSAGEM DECIFRADA", height=26, color=THEME["emerald"], font_size=13, bold=True)
        )
        self.decrypted_output = AppTextInput(
            text="", multiline=True, height=105, readonly=True, font_size=14
        )
        out_card.add_widget(self.decrypted_output)
        self.decrypt_error_label = make_wrapping_label("", color=THEME["crimson"], font_size=11)
        out_card.add_widget(self.decrypt_error_label)
        out_actions = GridLayout(cols=2, size_hint_y=None, height=dp(48), spacing=dp(8))
        btn_decrypt_now = AppButton(
            text="Decifrar", icon_name="unlock", variant="primary", height=48, font_size=12
        )
        btn_decrypt_now.bind(on_release=lambda *_: self.decrypt_now())
        btn_copy_decrypted = AppButton(
            text="Copiar Mensagem", icon_name="copy", variant="secondary", height=48, font_size=12
        )
        btn_copy_decrypted.bind(on_release=lambda *_: self.copy_decrypted())
        out_actions.add_widget(btn_decrypt_now)
        out_actions.add_widget(btn_copy_decrypted)
        out_card.add_widget(out_actions)
        self.body.add_widget(out_card)

        scroll.add_widget(self.body)
        self.add_widget(scroll)
        self.update_mode_ui()

    def _cancel_guess_refresh(self):
        if self._guess_refresh_event is not None:
            self._guess_refresh_event.cancel()
            self._guess_refresh_event = None

    def _cancel_decrypt(self):
        if self._decrypt_event is not None:
            self._decrypt_event.cancel()
            self._decrypt_event = None

    def cancel_pending(self, *, invalidate_solve: bool = True):
        self._cancel_guess_refresh()
        self._cancel_decrypt()
        self._secure_generation += 1
        if self._secure_event is not None:
            self._secure_event.cancel()
            self._secure_event = None
        if not invalidate_solve:
            return
        # Um resultado assíncrono antigo nunca se aplica depois disto: a
        # geração avança e o executor é encerrado sem esperar (a thread
        # termina sozinha; o callback descarta o resultado obsoleto).
        # Refreshes de ecrã que não mudam nada chamam com False: o guarda
        # por texto/palpites em _finish_solve já descarta o que é obsoleto.
        self._solve_generation += 1
        if self._solve_event is not None:
            self._solve_event.cancel()
            self._solve_event = None
        if self._solve_executor is not None:
            self._solve_executor.shutdown(wait=False)
            self._solve_executor = None

    def _schedule_decrypt(self):
        self._cancel_decrypt()
        # O Modo C deriva a chave com 600 mil iterações PBKDF2: debounce
        # maior para não congelar a interface a cada pausa na digitação.
        delay = 0.6 if self.mode == "C" else 0.12
        self._decrypt_event = Clock.schedule_once(self.decrypt_now, delay)

    def switch_mode(self, mode: str):
        self.cancel_pending()
        self.mode = mode
        if mode == "B":
            self.guesses = dict(self.app.guesses)
            self._guess_page = 0
        self.update_mode_ui()
        self.decrypt_now()

    def _decryption_key(self):
        return (
            self.mode,
            self.app.active_alphabet_name,
            self.app.decrypt_source_text,
            dict(self.app.mapping) if self.mode == "A" else {},
            dict(self.app.guesses),
            self.secure_passphrase if self.mode == "C" else "",
        )

    def _remember_decryption_state(self):
        # Cópias detetam também edições in-place das DictProperty do controlador.
        self._last_decryption_key = self._decryption_key()

    def refresh_from_controller(self):
        if self._decryption_key() == self._last_decryption_key:
            self.cancel_pending(invalidate_solve=False)
            return
        self.cancel_pending(invalidate_solve=False)
        if self.cipher_input.text != self.app.decrypt_source_text:
            self.cipher_input.text = self.app.decrypt_source_text
            self.cancel_pending(invalidate_solve=False)
        self._maybe_select_secure_mode(self.cipher_input.text)
        self.guesses = dict(self.app.guesses)
        self.update_mode_ui()
        self._update_token_count()
        self.decrypt_now()

    def _on_window_width(self, *_args):
        if self.guess_grid is not None:
            self.guess_grid.cols = 1 if Window.width < dp(520) else 2

    def update_mode_ui(self):
        self.btn_mode_a.set_variant("primary" if self.mode == "A" else "secondary")
        self.btn_mode_b.set_variant("primary" if self.mode == "B" else "secondary")
        self.btn_mode_c.set_variant("primary" if self.mode == "C" else "secondary")
        self.mode_config_box.clear_widgets()

        if self.mode == "A":
            self.mode_config_box.height = dp(48)
            name = self.app.active_alphabet_name
            display_name = name if len(name) <= 30 else f"{name[:27]}..."
            select_btn = AppButton(
                text=f'Alfabeto: "{display_name}" — Escolher',
                variant="outline", height=48, font_size=12,
            )
            select_btn.bind(on_release=lambda *_: self._open_alphabet_selector())
            self.mode_config_box.add_widget(select_btn)
            self.guesses_container.clear_widgets()
            self.guess_inputs.clear()
            self.guess_grid = None
            # Nada de disabled num BoxLayout: o Kivy só honra disabled em
            # comportamentos de botão. Esconder e esvaziar já é suficiente.
            self.guesses_container.opacity = 0
            self.guesses_container.height = 0
            return

        if self.mode == "C":
            self.mode_config_box.height = dp(48)
            passphrase_input = AppTextInput(
                text=self.secure_passphrase,
                hint="Palavra-passe do selo (KRYPH2:)...",
                multiline=False, height=48, font_size=13, password=True,
            )

            def _on_passphrase(_instance, value: str):
                self.secure_passphrase = value
                self._schedule_decrypt()

            passphrase_input.bind(text=_on_passphrase)
            self.mode_config_box.add_widget(passphrase_input)
            self.guesses_container.clear_widgets()
            self.guess_inputs.clear()
            self.guess_grid = None
            self.guesses_container.opacity = 0
            self.guesses_container.height = 0
            return

        self.mode_config_box.height = dp(58)
        hint_box = BoxLayout(size_hint_y=None, height=dp(54), padding=[dp(8), dp(4)])
        apply_surface(hint_box, THEME["emerald_subtle"], radius=6, outline_color=THEME["emerald"])
        info = make_wrapping_label(
            "Frequências em português: A 14,6% · E 12,6% · O 10,7% · S 7,8% · R 6,5% · I 6,2%",
            color=THEME["emerald"], font_size=10, halign="center",
        )
        hint_box.add_widget(info)
        self.mode_config_box.add_widget(hint_box)
        self.guesses_container.opacity = 1
        self.guesses_container.disabled = False
        self._rebuild_guess_fields()

    def _update_token_count(self):
        self.cipher_tokens_label.text = format_count(
            len(self.cipher_input.text.split()), "token", "tokens"
        )

    def _maybe_select_secure_mode(self, text: str) -> bool:
        """Selos KRYPH1 só se abrem no Modo C; muda para lá uma única vez."""
        if self.mode != "C" and is_sealed_token(text):
            self.mode = "C"
            return True
        return False

    def _on_cipher_text_change(self, _instance, value: str):
        self.app.decrypt_source_text = value
        self.app.set_draft("decrypt", value)
        if self._maybe_select_secure_mode(value):
            self.update_mode_ui()
        self._update_token_count()
        self._guess_page = 0
        if self.mode == "B":
            self._cancel_guess_refresh()
            self._guess_refresh_event = Clock.schedule_once(self._refresh_guesses, 0.2)
        self._schedule_decrypt()

    def _refresh_guesses(self, _dt):
        self._guess_refresh_event = None
        self._rebuild_guess_fields()
        self.decrypt_now()

    def _change_guess_page(self, delta: int):
        page_count = max(1, (len(self._token_frequencies) + self.GUESS_PAGE_SIZE - 1) // self.GUESS_PAGE_SIZE)
        self._guess_page = min(page_count - 1, max(0, self._guess_page + delta))
        self._rebuild_guess_fields()

    def _rebuild_guess_fields(self):
        self.guesses_container.clear_widgets()
        self.guess_inputs.clear()
        self.guess_grid = None
        self._token_frequencies = count_token_frequencies(self.cipher_input.text)

        if not self._token_frequencies:
            self.guesses_container.height = dp(56)
            self.guesses_container.add_widget(
                make_label(
                    "Cole um texto cifrado para analisar frequências e definir palpites.",
                    height=40, color=THEME["text_secondary"], font_size=12, halign="center",
                )
            )
            return

        total = len(self._token_frequencies)
        page_count = (total + self.GUESS_PAGE_SIZE - 1) // self.GUESS_PAGE_SIZE
        self._guess_page = min(self._guess_page, page_count - 1)
        start = self._guess_page * self.GUESS_PAGE_SIZE
        page_tokens = self._token_frequencies[start:start + self.GUESS_PAGE_SIZE]

        self.guesses_container.add_widget(
            make_label(
                f"FREQUÊNCIAS: {format_count(total, 'token único', 'tokens únicos')}",
                height=28, color=THEME["text_primary"], font_size=12, bold=True,
            )
        )
        guess_actions = GridLayout(cols=2, size_hint_y=None, height=dp(48), spacing=dp(8))
        self.btn_suggest_guesses = AppButton(
            text="Sugerir por Frequência", icon_name="sparkles", variant="secondary", height=48, font_size=11
        )
        self.btn_suggest_guesses.bind(on_release=lambda *_: self.suggest_guesses())
        btn_clear_guesses = AppButton(
            text="Limpar Palpites", icon_name="eraser", variant="ghost", height=48, font_size=11
        )
        btn_clear_guesses.bind(on_release=lambda *_: self._clear_all_guesses())
        guess_actions.add_widget(self.btn_suggest_guesses)
        guess_actions.add_widget(btn_clear_guesses)
        self.guesses_container.add_widget(guess_actions)

        btn_known = AppButton(
            text="Usar Texto Conhecido", variant="secondary", height=48, font_size=11,
        )
        btn_known.bind(on_release=lambda *_: self.ask_known_plaintext())
        self.guesses_container.add_widget(btn_known)

        self.btn_solve_guesses = AppButton(
            text="Resolver Automaticamente", icon_name="sparkles",
            variant="primary", height=48, font_size=11,
        )
        self.btn_solve_guesses.bind(on_release=lambda *_: self.solve_automatically())
        self.guesses_container.add_widget(self.btn_solve_guesses)

        if page_count > 1:
            pager = GridLayout(cols=3, size_hint_y=None, height=dp(48), spacing=dp(8))
            previous = AppButton(text="Anterior", variant="secondary", height=48, font_size=11)
            previous.disabled = self._guess_page == 0
            previous.bind(on_release=lambda *_: self._change_guess_page(-1))
            following = AppButton(text="Seguinte", variant="secondary", height=48, font_size=11)
            following.disabled = self._guess_page >= page_count - 1
            following.bind(on_release=lambda *_: self._change_guess_page(1))
            pager.add_widget(previous)
            pager.add_widget(make_label(
                f"Página {self._guess_page + 1}/{page_count}",
                height=48, color=THEME["text_secondary"], font_size=11, halign="center",
            ))
            pager.add_widget(following)
            self.guesses_container.add_widget(pager)

        self.guess_grid = GridLayout(
            cols=1 if Window.width < dp(520) else 2, spacing=dp(8), size_hint_y=None
        )
        self.guess_grid.bind(minimum_height=self.guess_grid.setter("height"))
        grid = self.guess_grid

        for token, count in page_tokens:
            row = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(8), padding=[dp(8), dp(2)])
            apply_surface(row, THEME["bg_elevated"], radius=6, outline_color=THEME["border"])
            confidence = self._guess_confidence.get(token)
            confidence_text = f" · {round(confidence * 100)}%" if confidence is not None else ""
            lbl = Label(
                text=f"{token} ({count}x){confidence_text} =",
                font_name=SYMBOL_FONT,
                size_hint_x=0.52, color=THEME["text_primary"], bold=True,
                font_size=dp(12), halign="left", shorten=True,
            )
            lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            row.add_widget(lbl)
            inp = AppTextInput(text=self.guesses.get(token, ""), hint="letra...", height=48, font_size=13)
            inp.multiline = False

            def _on_guess(_i, val, target_token=token):
                self.app.set_guess(target_token, val)
                self.guesses = dict(self.app.guesses)
                self._schedule_decrypt()

            inp.bind(text=_on_guess)
            self.guess_inputs[token] = inp
            row.add_widget(inp)
            grid.add_widget(row)
        self.guesses_container.add_widget(grid)

    def suggest_guesses(self):
        """Preenche campos vazios com uma hipótese inicial de frequência."""
        frequencies = count_token_frequencies(self.cipher_input.text)
        if not frequencies:
            self.app.notify("Cole um texto cifrado antes de pedir sugestões", error=True)
            return
        suggested = suggest_frequency_guesses(frequencies, self.app.guesses)
        added = sum(
            1
            for token, value in suggested.items()
            if value and self.app.guesses.get(token) != value
        )
        if not added or not self.app.set_guesses(suggested):
            self.app.notify("Não há novos palpites para sugerir")
            return
        self.guesses = dict(self.app.guesses)
        self._rebuild_guess_fields()
        self.decrypt_now()
        count_text = format_count(added, "palpite sugerido", "palpites sugeridos")
        self.app.notify(f"{count_text}; reveja e ajuste")

    def _solve_executor_or_create(self) -> ThreadPoolExecutor:
        if self._solve_executor is None:
            self._solve_executor = ThreadPoolExecutor(
                max_workers=1, thread_name_prefix="kryphrasis-solver"
            )
        return self._solve_executor

    def cancel_solve(self):
        """Cancela a resolução em curso (o botão passa a cancelar)."""
        self._solve_generation += 1
        if self._solve_event is not None:
            self._solve_event.cancel()
            self._solve_event = None
        if self._solve_executor is not None:
            self._solve_executor.shutdown(wait=False)
            self._solve_executor = None
        self._solve_future = None
        if getattr(self, "btn_solve_guesses", None) is not None:
            self.btn_solve_guesses.disabled = False
            self.btn_solve_guesses.text = tr("Resolver Automaticamente")
        self.app.notify("Resolução cancelada")

    def ask_known_plaintext(self):
        """Deriva palpites de um texto em claro alinhado token a token."""
        def _confirm(plaintext: str):
            try:
                derived = self.app.guesses_from_known_plaintext(plaintext)
            except ValueError as exc:
                return str(exc)
            if not derived:
                return "Não foi possível derivar palpites desse texto."
            merged = {**self.app.guesses, **derived}
            self.app.set_guesses(merged)
            self.guesses = dict(self.app.guesses)
            self._guess_confidence = {}
            self._rebuild_guess_fields()
            self.decrypt_now()
            self.app.notify("Palpites derivados do texto conhecido")
            return None

        show_input_dialog(
            "Texto Conhecido",
            "Texto em claro com o mesmo número de tokens:",
            "",
            _confirm,
            confirm_text="Derivar Palpites",
            hint="ex.: A CIDADE ACORDOU CEDO...",
        )

    def solve_automatically(self):
        """Resolve em segundo plano, sem bloquear a interface.

        Devolve o Future (ou None se não havia texto). O resultado só é
        aplicado se o texto cifrado não tiver mudado entretanto; nesses
        casos é descartado silenciosamente (o utilizador já seguiu em
        frente) em vez de sobrescrever palpites novos. Premir de novo,
        com uma resolução em curso, cancela-a.
        """
        if self._solve_future is not None and not self._solve_future.done():
            self.cancel_solve()
            return None
        text = self.cipher_input.text
        if not count_token_frequencies(text):
            self.app.notify("Cole um texto cifrado antes de resolver", error=True)
            return None
        self._solve_generation += 1
        generation = self._solve_generation
        guesses_snapshot = dict(self.app.guesses)
        language = get_language()
        if getattr(self, "btn_solve_guesses", None) is not None:
            self.btn_solve_guesses.text = tr("A resolver...")
            self.app.notify("Resolução iniciada; tocar novamente cancela")
        future = self._solve_executor_or_create().submit(
            solve_with_confidence, text, guesses_snapshot, 20240817, language
        )
        self._solve_future = future

        def _done(completed, _generation=generation, _text=text, _guesses=guesses_snapshot):
            if self._solve_event is not None:
                self._solve_event.cancel()
            self._solve_event = Clock.schedule_once(
                lambda _dt: self._finish_solve(completed, _generation, _text, _guesses), 0
            )

        future.add_done_callback(_done)
        return future

    def _finish_solve(self, future, generation: int, source_text: str,
                      guesses_snapshot: dict[str, str]):
        self._solve_event = None
        if generation != self._solve_generation:
            return  # pergunta antiga: cancelada ou substituída por outra
        if getattr(self, "btn_solve_guesses", None) is not None:
            self.btn_solve_guesses.disabled = False
            self.btn_solve_guesses.text = tr("Resolver Automaticamente")
        if self.cipher_input.text != source_text:
            self.app.notify("O texto mudou durante a resolução; resultado ignorado")
            return
        if dict(self.app.guesses) != guesses_snapshot:
            self.app.notify("Os palpites mudaram durante a resolução; resultado ignorado")
            return
        try:
            outcome = future.result()
        except Exception as exc:  # o solvedor falhou: nunca fingir sucesso
            self.app.notify(f"Não foi possível resolver: {exc}", error=True)
            return
        if isinstance(outcome, tuple) and len(outcome) == 2:
            solved, confidence = outcome
            self._guess_confidence = dict(confidence)
        else:  # compatibilidade com futuros antigos (só o mapa)
            solved = outcome
        self._apply_solved_guesses(solved)

    def _apply_solved_guesses(self, solved: dict[str, str]):
        if not solved:
            self.app.notify("Não foi possível resolver este texto", error=True)
            return
        merged = {**self.app.guesses, **solved}
        added = sum(1 for token, value in solved.items()
                    if self.app.guesses.get(token) != value)
        if not added or not self.app.set_guesses(merged):
            self.app.notify("Os palpites já correspondem à resolução automática")
            return
        self.guesses = dict(self.app.guesses)
        self._rebuild_guess_fields()
        self.decrypt_now()
        count_text = format_count(added, "palpite resolvido", "palpites resolvidos")
        self.app.notify(f"{count_text} automaticamente; reveja antes de confiar")

    def _clear_all_guesses(self):
        self.app.clear_guesses()
        self.guesses = {}
        self._rebuild_guess_fields()
        self.decrypt_now()

    def _open_alphabet_selector(self):
        box = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(12))
        apply_surface(box, THEME["bg_surface"], radius=12, outline_color=THEME["border"])
        scroll = ScrollView()
        listing = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
        listing.bind(minimum_height=listing.setter("height"))
        popup = AppPopup(
            title="Escolha um Alfabeto Guardado",
            title_color=THEME["text_primary"], content=box, size_hint=(0.88, 0.75),
            separator_color=THEME["border"], background_color=(0, 0, 0, 0.75),
        )
        for name in self.app.saved_alphabets:
            btn = AppButton(
                text=f"{name} {'(Atual)' if name == self.app.active_alphabet_name else ''}",
                variant="primary" if name == self.app.active_alphabet_name else "secondary",
                height=48, font_size=13,
            )

            def _choose(_b, chosen=name):
                error = self.app.load_alphabet(chosen)
                if error:
                    show_info_dialog("Não foi possível ativar", error)
                    return
                # load_alphabet já sincroniza esta tela uma única vez.
                popup.dismiss()

            btn.bind(on_release=_choose)
            listing.add_widget(btn)
        scroll.add_widget(listing)
        box.add_widget(scroll)
        close = AppButton(text="Fechar", variant="secondary", height=48)
        close.bind(on_release=lambda *_: popup.dismiss())
        box.add_widget(close)
        popup.open()

    def decrypt_now(self, _dt=None):
        self._cancel_decrypt()
        if self._decryption_key() == self._last_decryption_key:
            self._cancel_guess_refresh()
            return
        # A grelha de palpites é grande (até 40 linhas por página): reconstruí-la
        # aqui significaria recriá-la a cada tecla. Quem muda o texto cifrado
        # agenda _refresh_guesses com um debounce maior, e essa é a única
        # reconstrução necessária — a decifragem pode correr já.

        text = self.cipher_input.text
        error = self.app.get_mapping_error() if self.mode == "A" else None
        if error:
            if self.decrypted_output.text:
                self.decrypted_output.text = ""
            self.decrypt_error_label.text = error
            self._remember_decryption_state()
            return

        if self.mode == "C":
            self._decrypt_secure(text)
            return

        if self.mode == "A":
            result = self.app.run_decryption_mode_a(text)
        else:
            result = self.app.run_decryption_mode_b(text, self.guesses)
        if self.decrypted_output.text != result:
            self.decrypted_output.text = result
        self.decrypt_error_label.text = ""
        self._remember_decryption_state()

    def _decrypt_secure(self, text: str):
        """Modo C: abre selos KRYPH1 apenas com a palavra-passe certa."""
        if not is_sealed_token(text):
            if self.decrypted_output.text:
                self.decrypted_output.text = ""
            self.decrypt_error_label.text = tr(
                "O Modo C abre mensagens seladas (KRYPH2:) criadas em "
                "Cifrar → Selar com Palavra-passe."
            )
            self._remember_decryption_state()
            return
        if not self.secure_passphrase:
            if self.decrypted_output.text:
                self.decrypted_output.text = ""
            self.decrypt_error_label.text = tr(
                "Introduza a palavra-passe do selo e prima Decifrar."
            )
            self._remember_decryption_state()
            return
        # PBKDF2 com 600k iterações na thread da UI congelava o ecrã a cada
        # tecla: derivar a chave em segundo plano, com guarda de geração.
        self._secure_generation += 1
        generation = self._secure_generation
        passphrase = self.secure_passphrase
        source_text = text
        executor = self._solve_executor_or_create()
        future = executor.submit(decrypt_with_passphrase, source_text, passphrase)
        self._secure_future = future

        def _done(completed, _generation=generation):
            if self._secure_event is not None:
                self._secure_event.cancel()
            self._secure_event = Clock.schedule_once(
                lambda _dt: self._finish_secure(completed, _generation), 0)

        future.add_done_callback(_done)

    def _finish_secure(self, future, generation: int):
        self._secure_event = None
        if generation != self._secure_generation:
            return  # digitação mais recente já encomendou outra abertura
        try:
            result = future.result()
        except ValueError as exc:
            if self.decrypted_output.text:
                self.decrypted_output.text = ""
            self.decrypt_error_label.text = tr(str(exc))
            self._remember_decryption_state()
            return
        except Exception as exc:  # nunca fingir sucesso nem rebentar a UI
            if self.decrypted_output.text:
                self.decrypted_output.text = ""
            self.decrypt_error_label.text = tr(f"Não foi possível resolver: {exc}")
            self._remember_decryption_state()
            return
        if self.decrypted_output.text != result:
            self.decrypted_output.text = result
        self.decrypt_error_label.text = ""
        self._remember_decryption_state()
        if result:
            self.app.record_history("decifrado", result)

    def set_cipher_text(self, text: str):
        if self.cipher_input.text != text:
            self.cipher_input.text = text
        self._update_token_count()
        self.decrypt_now()

    def paste_cipher(self):
        try:
            text = Clipboard.paste() or ""
        except Exception as exc:
            show_info_dialog("Erro", f"Não foi possível aceder à área de transferência: {exc}")
            return
        if not text:
            self.app.notify("A área de transferência está vazia", error=True)
            return
        self.set_cipher_text(text)
        self.app.notify("Texto cifrado colado")

    def clear_cipher(self):
        self.set_cipher_text("")

    def open_cipher_file(self):
        def _on_select(path):
            try:
                from pathlib import Path as _Path

                self.set_cipher_text(_Path(path).read_text(encoding="utf-8"))
            except (OSError, UnicodeDecodeError) as exc:
                show_info_dialog("Não foi possível ler o ficheiro", str(exc))
                return
            self.app.notify("Texto cifrado carregado do ficheiro")

        show_file_picker("Abrir Texto Cifrado", _on_select,
                         filters=[("Texto", ["*.txt"])])

    def save_cipher_file(self):
        content = self.cipher_input.text.strip()
        if not content:
            self.app.notify("Não há texto cifrado para guardar", error=True)
            return

        def _on_select(path):
            try:
                from pathlib import Path as _Path

                _Path(path).write_text(content, encoding="utf-8")
            except OSError as exc:
                show_info_dialog("Não foi possível guardar o ficheiro", str(exc))
                return
            self.app.notify("Texto cifrado guardado em ficheiro")

        show_file_picker("Guardar Texto Cifrado", _on_select, save_mode=True,
                         default_filename="kryphrasis_cifrado.txt")

    def copy_decrypted(self):
        self.decrypt_now()
        text = self.decrypted_output.text
        if not text:
            self.app.notify("Não há mensagem decifrada para copiar", error=True)
            return
        try:
            Clipboard.copy(text)
            self.app.record_history("decifrado", text)
            self.app.notify("Mensagem decifrada copiada")
        except Exception as exc:
            show_info_dialog("Erro", f"Não foi possível aceder à área de transferência: {exc}")
