#!/usr/bin/env python3
"""KRYPHRASIS — Aplicação nativa multiplataforma feita com Python + Kivy."""

import json
import logging
from concurrent.futures import Future
from pathlib import Path

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.logger import Logger
from kivy.metrics import dp
from kivy.properties import DictProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label
from kivy.uix.screenmanager import FadeTransition, ScreenManager
from kivy.uix.textinput import TextInput
from kivy.utils import platform

from core.cipher import (
    decrypt_text_with_mapping,
    encrypt_text_with_mapping,
    generate_affine_mapping,
    generate_atbash_mapping,
    generate_caesar_mapping,
    generate_identity_mapping,
    generate_keyword_mapping,
    generate_random_mapping,
    guesses_from_known_plaintext,
    invert_mapping,
)
from core.constants import BASE_CHARS
from core.i18n import set_language, tr
from core.secure_cipher import decrypt_with_passphrase, encrypt_with_passphrase
from core.validator import inspect_mapping
from storage.alphabet_repository import (
    AlphabetRepository,
    StorageConflictError,
    UnsupportedStorageVersionError,
)
from storage.app_state import (
    append_history,
    build_snapshot,
    classify_import_text,
    copy_collection,
    shared_text_from_intent,
    touch_metadata,
    unique_alphabet_name,
    validate_alphabet_name,
)
from storage.autosave_coordinator import AUTOSAVE_DEBOUNCE, AutosaveCoordinator
from ui.components.buttons import AppButton
from ui.components.dialogs import has_open_modal, show_info_dialog, show_toast
from ui.screens.classical_screen import ClassicalScreen
from ui.screens.decrypt_screen import DecryptScreen
from ui.screens.editor_screen import EditorScreen
from ui.screens.encrypt_screen import EncryptScreen
from ui.screens.vault_screen import VaultScreen
from ui.theme import (
    THEME,
    apply_surface,
    format_count,
    make_label,
    make_wrapping_label,
    set_font_scale,
    set_theme,
)


def _apply_minimum_window_size(width: int, height: int) -> None:
    """Aplica o tamanho mínimo sem o aviso do SDL2.

    O backend só aceita a restrição quando as duas dimensões são maiores que
    zero; atribuí-las em separado passa sempre por um estado inválido. O logger
    do Kivy é silenciado apenas durante essas duas atribuições.
    """
    kivy_logger = logging.getLogger("kivy")
    previous_level = kivy_logger.level
    kivy_logger.setLevel(logging.ERROR)
    try:
        Window.minimum_width = width
        Window.minimum_height = height
    finally:
        kivy_logger.setLevel(previous_level)


# Configuração de Janela para Desktop (Windows / Linux)
if platform not in ("android", "ios"):
    Window.size = (980, 760)
    _apply_minimum_window_size(380, 560)
else:
    # Mantém o campo focado visível quando o teclado virtual abre.
    Window.softinput_mode = "below_target"

Window.clearcolor = THEME["bg_window"]


def _state_property(field: str) -> property:
    """Propriedade-fachada: lê/escreve `field` no AutosaveCoordinator.

    Mantém os nomes privados históricos (`_dirty`, `_autosave_future`…)
    a funcionar — são usados pelos testes de integração — sem guardar
    estado duplicado na App.
    """

    def getter(self):
        return getattr(self._coord(), field)

    def setter(self, value) -> None:
        setattr(self._coord(), field, value)

    return property(getter, setter)


STORAGE_FILENAME = "kryphrasis.json"
LEGACY_STORAGE_FILENAME = "alfabetos_secretos.json"
UNDO_LIMIT = 50


class KryphrasisApp(App):
    """Controlador central e ponto de entrada da aplicação KRYPHRASIS."""

    _dirty = _state_property("dirty")
    _autosave_event = _state_property("event")
    _autosave_future = _state_property("future")
    _autosave_write_revision = _state_property("write_revision")
    _state_revision = _state_property("revision")
    _autosave_retry_delay = _state_property("retry_delay")
    _autosave_error_active = _state_property("error_active")
    _autosave_pending = _state_property("pending")
    _autosave_retryable_failure = _state_property("retryable_failure")
    _manual_save_notification = _state_property("manual_notification")
    _stopping = _state_property("stopping")
    _write_executor = _state_property("executor")

    def _coord(self) -> AutosaveCoordinator:
        coordinator = self.__dict__.get("_autosave")
        if coordinator is None:
            coordinator = AutosaveCoordinator()
            self.__dict__["_autosave"] = coordinator
        return coordinator

    title = "KRYPHRASIS"

    current_tab = StringProperty("editor")
    active_alphabet_name = StringProperty("Cifra inicial")
    encrypt_source_text = StringProperty("")
    decrypt_source_text = StringProperty("")

    mapping = DictProperty({})
    saved_alphabets = DictProperty({})
    guesses = DictProperty({})
    saved_guesses = DictProperty({})
    prefs = DictProperty({})
    alphabet_metadata = DictProperty({})
    _vault_locked = False

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.repository: AlphabetRepository | None = None
        self._autosave_event = None
        self._autosave_future = None
        self._write_executor = None
        self._state_revision = 0
        self._dirty = False
        self._feedback_event = None
        self._autosave_retry_delay = 0.8
        self._autosave_error_active = False
        self._autosave_pending = False
        self._autosave_retryable_failure = False
        self._manual_save_notification = False
        self._stopping = False
        self._undo_stack: list[dict] = []
        self._redo_stack: list[dict] = []
        self._undo_capture_pending = False
        self.nav_buttons: dict[str, AppButton] = {}

    @property
    def storage_file_path(self) -> Path:
        """Ficheiro JSON local; nome canónico com leitura do legado.

        Se existir `kryphrasis.json` usa-o; senão, se existir o ficheiro
        antigo `alfabetos_secretos.json`, usa-o (a migração em `build`
        trata da renomeação na primeira abertura); caso contrário começa
        já no nome novo.
        """
        base = Path(self.user_data_dir)
        canonical = base / STORAGE_FILENAME
        if canonical.exists():
            return canonical
        legacy = base / LEGACY_STORAGE_FILENAME
        return legacy if legacy.exists() else canonical

    def _resolve_storage_path(self) -> Path:
        """Migra uma única vez o ficheiro legado para o nome canónico.

        Só corre quando `storage_file_path` é o caminho predefinido da
        pasta do utilizador; caminhos substituídos (testes) não são tocados.
        Se a renomeação falhar, continua a usar o ficheiro legado.
        """
        default_legacy = Path(self.user_data_dir) / LEGACY_STORAGE_FILENAME
        path = self.storage_file_path
        if path != default_legacy:
            return path
        canonical = Path(self.user_data_dir) / STORAGE_FILENAME
        if not canonical.exists():
            try:
                path.replace(canonical)
            except OSError:
                return path
            else:
                return canonical
        return path

    def build(self):
        # 1. Inicializa o Repositório de Persistência
        self.repository = AlphabetRepository(self._resolve_storage_path())
        self.saved_alphabets, self.active_alphabet_name = self.repository.load()
        self.saved_guesses = dict(self.repository.saved_guesses)
        self.prefs = dict(self.repository.saved_prefs)
        self.alphabet_metadata = {
            name: dict(entry) for name, entry in self.repository.saved_metadata.items()
        }
        self._vault_locked = bool(self.repository.needs_passphrase)
        set_language(str(self.prefs.get("language", "pt")))
        set_theme(str(self.prefs.get("theme", "dark")))
        try:
            set_font_scale(float(self.prefs.get("font_scale", "1.0")))
        except (TypeError, ValueError):
            set_font_scale(1.0)
        Window.clearcolor = THEME["bg_window"]
        self.mapping = dict(self.saved_alphabets.get(self.active_alphabet_name, {}))
        self.guesses = dict(self.saved_guesses.get(self.active_alphabet_name, {}))
        # Rascunhos persistidos (opt-in ou cofre cifrado já desbloqueado).
        if self.prefs.get("keep_drafts"):
            self.encrypt_source_text = str(self.prefs.get("draft_encrypt", "") or "")
            self.decrypt_source_text = str(self.prefs.get("draft_decrypt", "") or "")

        # 2. Layout Raiz
        root = BoxLayout(orientation="vertical", padding=[dp(12), dp(10)], spacing=dp(10))

        # 3. Header Superior com Identidade Visual & Status
        header = BoxLayout(
            size_hint_y=None,
            height=dp(68),
            padding=[dp(14), dp(8)],
            spacing=dp(12),
        )
        apply_surface(header, THEME["bg_surface"], radius=12, outline_color=THEME["border"])

        # Ícone de Identidade Visual e Janela
        app_icon_path = Path(__file__).resolve().parent / "assets" / "branding" / "app_icon.png"
        if app_icon_path.is_file():
            self.icon = str(app_icon_path)
            try:
                Window.set_icon(str(app_icon_path))
            except Exception:
                pass

        logo_path = Path(__file__).resolve().parent / "assets" / "branding" / "logo_transparent.png"
        self.logo_box = BoxLayout(size_hint=(None, None), size=(dp(44), dp(44)), padding=dp(4))
        apply_surface(self.logo_box, THEME["emerald_subtle"], radius=8, outline_color=THEME["emerald"])
        if logo_path.is_file():
            self.logo_box.add_widget(KivyImage(source=str(logo_path), fit_mode="contain"))
        else:
            logo_lbl = Label(
                text="A / #",
                color=THEME["emerald"],
                font_size=dp(14),
                bold=True,
                halign="center",
                valign="middle",
            )
            self.logo_box.add_widget(logo_lbl)
        header.add_widget(self.logo_box)

        # Título e Subtítulo
        brand_box = BoxLayout(orientation="vertical", size_hint_x=0.55, spacing=dp(2))
        self.brand_title = make_label("KRYPHRASIS", height=24, color=THEME["text_primary"], font_size=16, bold=True)
        self.brand_tagline = make_label("CIFRAS · DADOS LOCAIS", height=18, color=THEME["text_secondary"], font_size=9, bold=True)
        self.brand_title.shorten = True
        self.brand_tagline.shorten = True
        brand_box.add_widget(self.brand_title)
        brand_box.add_widget(self.brand_tagline)
        header.add_widget(brand_box)

        # Status do Alfabeto Ativo
        self.header_status = make_label("", height=46, color=THEME["text_primary"], font_size=11, bold=True, halign="right")
        header.add_widget(self.header_status)
        root.add_widget(header)

        # Feedback temporário com altura real; não fica cortado no cabeçalho móvel.
        self.feedback_label = make_wrapping_label(
            "", color=THEME["text_secondary"], font_size=12, halign="center"
        )
        root.add_widget(self.feedback_label)

        # 4. Barra de Abas (Navigation Bar com Ícones Reais)
        tabs_grid = GridLayout(cols=5, size_hint_y=None, height=dp(48), spacing=dp(8))
        tabs_config = [
            ("editor", "Alfabeto", "alphabet"),
            ("encrypt", "Cifrar", "lock"),
            ("decrypt", "Decifrar", "unlock"),
            ("classical", "Clássicas", "sparkles"),
            ("vault", "Cofre", "vault"),
        ]

        for tab_id, tab_label, icon_name in tabs_config:
            btn = AppButton(
                text=tab_label,
                icon_name=icon_name,
                variant="tab_active" if tab_id == self.current_tab else "secondary",
                height=48,
                font_size=12,
            )
            btn.bind(on_release=lambda _b, tid=tab_id: self.switch_screen(tid))
            self.nav_buttons[tab_id] = btn
            tabs_grid.add_widget(btn)

        root.add_widget(tabs_grid)

        # 5. Gerenciador de Telas (ScreenManager) com transição suave
        self.screen_manager = ScreenManager(transition=FadeTransition(duration=0.12))

        self.editor_screen = EditorScreen(self, name="editor")
        self.encrypt_screen = EncryptScreen(self, name="encrypt")
        self.decrypt_screen = DecryptScreen(self, name="decrypt")
        self.classical_screen = ClassicalScreen(self, name="classical")
        self.vault_screen = VaultScreen(self, name="vault")

        self.screen_manager.add_widget(self.editor_screen)
        self.screen_manager.add_widget(self.encrypt_screen)
        self.screen_manager.add_widget(self.decrypt_screen)
        self.screen_manager.add_widget(self.classical_screen)
        self.screen_manager.add_widget(self.vault_screen)

        # Moldura estética do conteúdo
        content_frame = BoxLayout(orientation="vertical", padding=[dp(4), dp(4)])
        apply_surface(content_frame, THEME["bg_surface"], radius=12, outline_color=THEME["border"])
        content_frame.add_widget(self.screen_manager)
        root.add_widget(content_frame)

        # 6. Dica de atalhos (só faz sentido com teclado físico)
        self.shortcuts_label = make_label(
            "Ctrl+1–5 abas · Ctrl+S guardar · Ctrl+Z anular",
            height=18,
            color=THEME["text_secondary"],
            font_size=9,
            halign="center",
        )
        self.shortcuts_label.opacity = 0 if platform in ("android", "ios") else 1
        root.add_widget(self.shortcuts_label)

        # Sincroniza estado inicial
        Clock.schedule_once(lambda _dt: self._initial_sync(), 0)
        Window.bind(on_key_down=self._on_window_key_down)
        Window.bind(width=self._on_window_width)
        self._bind_android_new_intent()
        self._update_compact_layout(Window.width)
        return root

    def _on_window_width(self, _window, width):
        self._update_compact_layout(width)
        self.update_header_status()

    def _update_compact_layout(self, width):
        compact = width < dp(600)
        very_compact = width < dp(420)
        self.logo_box.size = (0, 0) if very_compact else (dp(42), dp(42))
        self.logo_box.opacity = 0 if very_compact else 1
        self.brand_title.text = "KRYPHRASIS"
        self.brand_tagline.text = "" if compact else tr("CIFRAS · DADOS LOCAIS")
        self.header_status.font_size = dp(10 if compact else 11)
        for button in self.nav_buttons.values():
            button.set_icon_visible(not compact)

    def _initial_sync(self):
        self.update_header_status()
        self.editor_screen.refresh_all()
        self.encrypt_screen.encrypt_now()
        self.decrypt_screen.refresh_from_controller()
        # A lista do cofre é construída só quando o separador é aberto.
        self._consume_android_share()
        if self._vault_locked:
            self.vault_screen.prompt_unlock()
        if self.repository and self.repository.last_load_error and not self._vault_locked:
            show_info_dialog(
                "Aviso sobre os dados locais",
                "Parte do ficheiro local não pôde ser lida. Revise os alfabetos disponíveis e, "
                "se necessário, restaure um backup no separador Cofre antes de fazer alterações.\n\n"
                f"Detalhe: {self.repository.last_load_error}",
            )

    def _apply_shared_text(self, text: str) -> bool:
        """Aplica um texto partilhado (ACTION_SEND) ao ecrã Decifrar."""
        if not text:
            return False
        Logger.info("KRYPHRASIS: texto partilhado recebido (%d caracteres)", len(text))
        self.decrypt_source_text = text
        self.decrypt_screen.set_cipher_text(text)
        self.switch_screen("decrypt")
        return True

    def _on_new_intent(self, intent=None, *args, **kwargs):
        """Rota alternativa de entrega de intents, se a atividade a despachar.

        Registado abaixo com `android.activity.bind(on_new_intent=...)`:
        sem isto, um texto partilhado com a app já aberta é entregue à
        instância existente (singleTask) e nunca lido — confirmado em
        emulador. Aceita assinatura flexível porque o despacho do
        `android` pode passar o intent de várias formas.
        """
        candidates = [intent, *args, kwargs.get("intent"), kwargs.get("data")]
        for candidate in candidates:
            text = shared_text_from_intent(candidate)
            if text:
                # O despacho do Android corre NOUTRA thread: tocar em
                # widgets aqui rebenta com "Cannot change graphics
                # instruction outside the main Kivy thread" (confirmado
                # em emulador). Aplicar na thread principal via Clock.
                Clock.schedule_once(
                    lambda _dt, shared=text: self._apply_shared_text(shared), 0)
                return True
        return False

    def _bind_android_new_intent(self):
        """Liga `on_new_intent` no Android; no-op silencioso noutras plataformas."""
        if platform != "android":
            return
        try:
            import android.activity

            android.activity.bind(on_new_intent=self._on_new_intent)
        except Exception:
            pass

    def _consume_android_share(self):
        """Texto partilhado para a app no Android (ACTION_SEND), se existir.

        Best-effort e só no Android: lê o intent da atividade via pyjnius
        e mete o texto no campo cifrado/decifrado; no desktop ou sem
        pyjnius é um no-op silencioso.
        """
        if platform != "android":
            return
        try:
            from jnius import autoclass

            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            self._apply_shared_text(shared_text_from_intent(activity.getIntent()))
        except Exception:
            pass

    def update_header_status(self, validation=None):
        """Atualiza o resumo visual, reutilizando uma validação já calculada."""
        val = validation if validation is not None else inspect_mapping(self.mapping)
        valid_mark = tr("[OK] Válido") if val.is_valid else tr(f"[!] {len(val.errors)} erros")
        name = self.active_alphabet_name
        limit = 18 if Window.width < dp(600) else 32
        display_name = name if len(name) <= limit else f"{name[:limit - 3]}..."
        count = format_count(val.mapped_count, "símbolo", "símbolos")
        self.header_status.text = f"{tr('ATIVO')}: {display_name}\n{valid_mark} · {count}"
        self.header_status.color = THEME["emerald"] if val.is_valid else THEME["crimson"]
        self.header_status.shorten = False

    def _on_window_key_down(self, _window, key, _scancode, _codepoint, modifiers):
        """Ctrl+1…4 evita atalhos globais do SO e Ctrl+C/V/X/A dos campos."""
        if key == 27 and not has_open_modal():
            # Escape/voltar do Android: primeiro volta ao separador principal;
            # só aí a aplicação pode ser encerrada pelo sistema.
            if self.current_tab != "editor":
                self.switch_screen("editor")
                return True
            return False
        screens = {49: "editor", 50: "encrypt", 51: "decrypt", 52: "vault", 53: "classical"}
        if key in screens and "ctrl" in modifiers:
            self.switch_screen(screens[key])
            return True
        # Anular/refazer da app — nunca roubar o Ctrl+Z de um campo de texto.
        focused_is_text = isinstance(getattr(Window, "focus", None), TextInput)
        if "ctrl" in modifiers and not focused_is_text:
            if key == 122:  # Ctrl+Z (com Shift: refazer)
                if "shift" in modifiers:
                    self.redo()
                else:
                    self.undo()
                return True
            if key == 121:  # Ctrl+Y
                self.redo()
                return True
        if key == 115 and "ctrl" in modifiers:  # Ctrl+S
            self._manual_save_notification = True
            if self.flush_autosave(show_errors=False, wait=False):
                self._manual_save_notification = False
                self.notify("Edições guardadas")
            elif self._autosave_pending:
                self.notify("A guardar edições em segundo plano")
            else:
                self._manual_save_notification = False
                self.notify("Não foi possível guardar as edições", error=True)
            return True
        return False

    def notify(self, message: str, error: bool = False):
        """Mostra feedback não modal, sem exigir mais um toque do utilizador."""
        if not hasattr(self, "feedback_label"):
            return
        if self._feedback_event is not None:
            self._feedback_event.cancel()
        message = tr(message)
        self.feedback_label.text = message
        self.feedback_label.color = THEME["crimson" if error else "emerald"]
        if self.root is not None:
            show_toast(message, kind="error" if error else "success")

        def _reset(_dt):
            self._feedback_event = None
            self.feedback_label.text = ""
            self.feedback_label.color = THEME["text_secondary"]

        self._feedback_event = Clock.schedule_once(_reset, 2.4)

    @staticmethod
    def _copy_collection(collection):
        return copy_collection(collection)

    def _sync_active_collection(self) -> bool:
        if self.active_alphabet_name not in self.saved_alphabets:
            return False
        self.saved_alphabets[self.active_alphabet_name] = dict(self.mapping)
        self.saved_guesses[self.active_alphabet_name] = dict(self.guesses)
        return True

    @staticmethod
    def _copy_metadata(metadata):
        return {name: dict(entry) for name, entry in (metadata or {}).items()}

    def _snapshot_state(self):
        return build_snapshot(
            saved_alphabets=self.saved_alphabets,
            saved_guesses=self.saved_guesses,
            active=self.active_alphabet_name,
            mapping=self.mapping,
            guesses=self.guesses,
            prefs=self.prefs,
            dirty=self._dirty,
            revision=self._state_revision,
            metadata=self._copy_metadata(self.alphabet_metadata),
        )

    def _restore_state(self, snapshot):
        # Rollback de uma mutação falhada: o snapshot que foi guardado
        # para undo não deve poder ser "anulado" outra vez.
        if self._undo_stack and self._undo_stack[-1] is snapshot:
            self._undo_stack.pop()
        self._undo_capture_pending = False
        self._cancel_autosave()
        self.saved_alphabets = self._copy_collection(snapshot["saved_alphabets"])
        self.saved_guesses = self._copy_collection(snapshot["saved_guesses"])
        self.active_alphabet_name = snapshot["active"]
        self.mapping = dict(snapshot["mapping"])
        self.guesses = dict(snapshot["guesses"])
        self.prefs = dict(snapshot.get("prefs", {}))
        self.alphabet_metadata = self._copy_metadata(snapshot.get("metadata", {}))
        self._dirty = snapshot["dirty"]
        self._state_revision = snapshot["revision"]
        if self._dirty and not self._stopping:
            self.schedule_autosave(_increment=False)

    # ----------------- Anular / Refazer -----------------
    @staticmethod
    def _append_capped(stack: list[dict], snapshot: dict) -> None:
        stack.append(snapshot)
        del stack[:-UNDO_LIMIT]

    def _push_undo(self, snapshot: dict) -> None:
        self._append_capped(self._undo_stack, snapshot)
        self._redo_stack.clear()

    def _capture_undo_once(self) -> None:
        """Guarda o estado pré-edição, uma vez por rajada de digitação."""
        if self._undo_capture_pending:
            return
        self._undo_capture_pending = True
        self._push_undo(self._snapshot_state())

    def _apply_history_snapshot(self, target: dict, opposite_stack: list[dict],
                                own_stack: list[dict]) -> bool:
        """Restaura `target` e persiste; em falha repõe o estado atual."""
        current = self._snapshot_state()
        self._append_capped(opposite_stack, current)
        self._restore_state(target)
        self._cancel_autosave()
        if not self._persist_active(show_errors=False):
            opposite_stack.pop()
            self._append_capped(own_stack, target)
            self._restore_state(current)
            self._cancel_autosave()
            self.schedule_autosave(_increment=False)
            return False
        self._undo_capture_pending = False
        return True

    def undo(self) -> bool:
        if not self._undo_stack:
            self.notify("Nada para anular")
            return False
        if not self.flush_autosave(show_errors=False):
            self.notify("Não foi possível guardar antes de anular", error=True)
            return False
        target = self._undo_stack.pop()
        if not self._apply_history_snapshot(target, self._redo_stack, self._undo_stack):
            self.notify("Não foi possível anular; nada foi alterado", error=True)
            return False
        self._refresh_after_alphabet_change(mapping_changed=True)
        self.notify("Alteração anulada")
        return True

    def redo(self) -> bool:
        if not self._redo_stack:
            self.notify("Nada para refazer")
            return False
        if not self.flush_autosave(show_errors=False):
            self.notify("Não foi possível guardar antes de refazer", error=True)
            return False
        target = self._redo_stack.pop()
        if not self._apply_history_snapshot(target, self._undo_stack, self._redo_stack):
            self.notify("Não foi possível refazer; nada foi alterado", error=True)
            return False
        self._refresh_after_alphabet_change(mapping_changed=True)
        self.notify("Alteração refeita")
        return True

    def _cancel_autosave(self):
        self._coord().cancel_scheduled()

    def _finish_autosave(self, future: Future, show_errors: bool, reschedule: bool) -> bool:
        if future is not self._autosave_future:
            return True
        try:
            future.result()
        except Exception as exc:
            self._autosave_future = None
            self._dirty = True
            Logger.exception("KRYPHRASIS: falha no autosave em segundo plano")
            permanent = isinstance(
                exc, (StorageConflictError, UnsupportedStorageVersionError, ValueError)
            )
            retryable = isinstance(exc, OSError) and not permanent
            self._autosave_retryable_failure = retryable
            retry = reschedule and retryable
            if retry and not self._stopping:
                self._coord().schedule_retry(Clock.schedule_once, self._do_autosave)
            if show_errors and self.root and not self._stopping and not self._autosave_error_active:
                if retry:
                    self.notify("Falha ao guardar; haverá uma nova tentativa automática", error=True)
                else:
                    show_info_dialog("Erro de Persistência", f"Não foi possível salvar os dados:\n{exc}")
            self._autosave_error_active = True
            if not retry:
                self._manual_save_notification = False
            return False

        self._autosave_future = None
        self._autosave_retry_delay = 0.8
        self._autosave_error_active = False
        self._autosave_retryable_failure = False
        if self._autosave_write_revision == self._state_revision:
            self._dirty = False
            self._undo_capture_pending = False
            if (
                self._manual_save_notification
                and reschedule
                and self.root
                and not self._stopping
            ):
                self.notify("Edições guardadas")
            self._manual_save_notification = False
        else:
            self._dirty = True
            if reschedule and not self._stopping:
                self.schedule_autosave(_increment=False)
        return True

    def _autosave_done(self, future: Future):
        if self._stopping:
            return
        Clock.schedule_once(
            lambda _dt: self._finish_autosave(future, show_errors=True, reschedule=True),
            0,
        )

    def _wait_for_autosave(self, show_errors: bool = True, wait: bool = True) -> bool:
        future = self._autosave_future
        if future is None:
            return True
        if not wait and not future.done():
            # Nunca bloquear a thread gráfica nem iniciar uma escrita concorrente.
            self._autosave_pending = True
            return False
        return self._finish_autosave(future, show_errors, reschedule=False)

    def flush_autosave(self, show_errors: bool = True, wait: bool = True) -> bool:
        """Sincroniza ao fechar; no atalho, delega sem bloquear a interface."""
        self._autosave_pending = False
        self._cancel_autosave()
        if not self._wait_for_autosave(show_errors=show_errors, wait=wait) and (
            not wait or not self._autosave_retryable_failure
        ):
            # Pausa/encerramento fazem uma última tentativa síncrona após uma
            # falha recuperável do worker; erros permanentes continuam bloqueados.
            return False
        self._cancel_autosave()
        if not self._dirty:
            return True
        if not wait:
            self._do_autosave(0)
            self._autosave_pending = self._autosave_future is not None
            return False
        return self._persist_active(show_errors=show_errors)

    def _persist_active(self, show_errors: bool = True) -> bool:
        if not self._sync_active_collection():
            return False
        return self._persist_to_disk(show_errors=show_errors)

    def switch_screen(self, screen_name: str):
        """Troca de ecrã sem fsync e sem reconstruir campos desnecessariamente."""
        self.current_tab = screen_name
        self.screen_manager.current = screen_name
        for tab_id, btn in self.nav_buttons.items():
            btn.set_variant("tab_active" if tab_id == screen_name else "secondary")

        if screen_name == "editor":
            self.editor_screen.update_validation()
        elif screen_name == "encrypt":
            self.encrypt_screen.encrypt_now()
        elif screen_name == "decrypt":
            self.decrypt_screen.refresh_from_controller()
        elif screen_name == "vault":
            self.vault_screen.refresh_list()

    # ----------------- Ações do Alfabeto (Editor) -----------------
    def set_symbol_token(self, char: str, token: str):
        """Atualiza uma correspondência sem bloquear a digitação com disco."""
        value = token.strip()
        if value:
            if self.mapping.get(char) == value:
                return
            self._capture_undo_once()
            self.mapping[char] = value
        else:
            if char not in self.mapping:
                return
            self._capture_undo_once()
            self.mapping.pop(char, None)

        validation = self.editor_screen.update_validation()
        self.update_header_status(validation)
        self.schedule_autosave()

    def set_preference(self, key: str, value) -> None:
        """Guarda uma preferência local simples e persiste-a com o autosave."""
        if key in self.prefs and self.prefs[key] == value:
            return
        self._capture_undo_once()
        self.prefs = {**self.prefs, key: value}
        self.schedule_autosave()

    def set_guess(self, token: str, value: str):
        """Mantém uma única fonte de verdade para os palpites manuais."""
        if value:
            if self.guesses.get(token) == value:
                return
            self._capture_undo_once()
            self.guesses[token] = value
        else:
            if token not in self.guesses:
                return
            self._capture_undo_once()
            self.guesses.pop(token, None)
        self.schedule_autosave()

    def set_guesses(self, values: dict[str, str]) -> bool:
        """Atualiza palpites em lote com uma única revisão de autosave."""
        clean = {token: value for token, value in values.items() if token and value}
        if clean == self.guesses:
            return False
        self._capture_undo_once()
        self.guesses = clean
        self.schedule_autosave()
        return True

    def clear_guesses(self):
        if not self.guesses:
            return
        self._capture_undo_once()
        self.guesses = {}
        self.schedule_autosave()

    def remove_symbol(self, char: str) -> bool:
        """Remove um carácter personalizado com rollback se o disco falhar."""
        if char not in self.mapping:
            return True
        candidate = dict(self.mapping)
        candidate.pop(char, None)
        return self._commit_mapping(candidate)

    def schedule_autosave(self, _increment: bool = True):
        """Debounce de salvamento; cada edição invalida o snapshot anterior."""
        if self._vault_locked:
            return  # cofre cifrado por desbloquear: nunca sobrescrever o envelope
        coordinator = self._coord()
        coordinator.mark_dirty(_increment)
        coordinator.schedule(Clock.schedule_once, self._do_autosave, AUTOSAVE_DEBOUNCE)

    def _do_autosave(self, _dt):
        self._autosave_event = None
        if not self._dirty or self._autosave_future is not None or not self.repository:
            return
        if not self._sync_active_collection():
            return

        saved = self._copy_collection(self.saved_alphabets)
        guesses = self._copy_collection(self.saved_guesses)
        active = self.active_alphabet_name
        metadata = self._copy_metadata(self.alphabet_metadata)
        prefs_copy = dict(self.prefs)

        repository = self.repository
        assert repository is not None

        def _save_snapshot():
            repository.save(saved, active, guesses, prefs_copy, metadata=metadata)

        self._coord().submit(_save_snapshot, (), self._autosave_done)

    def _persist_to_disk(self, show_errors: bool = True, allow_unsupported: bool = False) -> bool:
        """Devolve sucesso real para impedir mensagens de falso sucesso."""
        if not self.repository:
            return False
        if self._vault_locked and not allow_unsupported:
            return False
        try:
            self.repository.save(
                self._copy_collection(self.saved_alphabets),
                self.active_alphabet_name,
                self._copy_collection(self.saved_guesses),
                dict(self.prefs),
                allow_unsupported=allow_unsupported,
                metadata=self._copy_metadata(self.alphabet_metadata),
            )
        except Exception as exc:
            Logger.exception("KRYPHRASIS: falha ao gravar dados locais")
            if show_errors and self.root:
                show_info_dialog("Erro de Persistência", f"Não foi possível salvar os dados:\n{exc}")
            return False
        self._dirty = False
        self._undo_capture_pending = False
        self._coord().reset_retry()
        self._manual_save_notification = False
        return True

    def _begin_mutation(self):
        """Exige worker concluído e prepara uma mutação de uma única gravação."""
        self._cancel_autosave()
        if not self._wait_for_autosave(show_errors=False, wait=False):
            return None
        snapshot = self._snapshot_state()
        self._sync_active_collection()
        # Ponto de desfazer pré-mutação (removido se houver rollback).
        self._push_undo(snapshot)
        self._undo_capture_pending = False
        return snapshot

    def _commit_mapping(self, candidate: dict[str, str]) -> bool:
        snapshot = self._begin_mutation()
        if snapshot is None:
            self.notify("Não foi possível guardar a gravação anterior", error=True)
            return False
        self.mapping = dict(candidate)
        touch_metadata(self.alphabet_metadata, self.active_alphabet_name)
        self._dirty = True
        success = self._persist_active(show_errors=False)
        if not success:
            self._restore_state(snapshot)
            self.notify("Não foi possível guardar; a alteração foi revertida", error=True)
        self._refresh_after_alphabet_change(mapping_changed=True)
        return success

    def randomize_alphabet(self) -> bool:
        """Gera um alfabeto secreto aleatório com tokens únicos."""
        chars = list(dict.fromkeys(BASE_CHARS + list(self.mapping.keys())))
        if self._commit_mapping(generate_random_mapping(chars)):
            self.notify("Alfabeto aleatório gerado e guardado")
            return True
        return False

    def reset_normal_alphabet(self) -> bool:
        """Restaura o mapeamento identidade 1:1."""
        chars = list(dict.fromkeys(BASE_CHARS + list(self.mapping.keys())))
        if self._commit_mapping(generate_identity_mapping(chars)):
            self.notify("Alfabeto normal reposto e guardado")
            return True
        return False

    def apply_caesar_alphabet(self, shift: int = 3) -> bool:
        """Aplica cifra de César com deslocamento configurável."""
        chars = list(dict.fromkeys(BASE_CHARS + list(self.mapping.keys())))
        if self._commit_mapping(generate_caesar_mapping(shift=shift, chars=chars)):
            label = "ROT-13" if shift == 13 else f"César (+{shift})"
            self.notify(f"Modelo {label} aplicado e guardado")
            return True
        return False

    def apply_atbash_alphabet(self) -> bool:
        """Aplica cifra Atbash (espelhamento A<->Z, 0<->9)."""
        chars = list(dict.fromkeys(BASE_CHARS + list(self.mapping.keys())))
        if self._commit_mapping(generate_atbash_mapping(chars=chars)):
            self.notify("Modelo Atbash (A<->Z) aplicado e guardado")
            return True
        return False

    def apply_keyword_alphabet(self, keyword: str) -> bool:
        """Aplica alfabeto misto derivado de uma palavra-chave."""
        chars = list(dict.fromkeys(BASE_CHARS + list(self.mapping.keys())))
        try:
            candidate = generate_keyword_mapping(keyword, chars=chars)
        except ValueError as exc:
            self.notify(str(exc), error=True)
            return False
        if self._commit_mapping(candidate):
            self.notify("Alfabeto por palavra-chave aplicado e guardado")
            return True
        return False

    def apply_affine_alphabet(self, a: int, b: int) -> bool:
        """Aplica cifra afim c=(a·x+b) mod 26."""
        chars = list(dict.fromkeys(BASE_CHARS + list(self.mapping.keys())))
        try:
            candidate = generate_affine_mapping(a, b, chars=chars)
        except ValueError as exc:
            self.notify(str(exc), error=True)
            return False
        if self._commit_mapping(candidate):
            self.notify(f"Cifra afim ({a}, {b}) aplicada e guardada")
            return True
        return False

    def guesses_from_known_plaintext(self, plaintext: str) -> dict[str, str]:
        """Palpites derivados de um texto conhecido alinhado ao cifrado atual."""
        return guesses_from_known_plaintext(self.decrypt_source_text, plaintext)

    def invert_current_alphabet(self) -> bool:
        """Inverte correspondências apenas se o resultado continuar válido."""
        inverted = invert_mapping(self.mapping)
        if inverted is None:
            validation = inspect_mapping(self.mapping)
            message = (
                "O alfabeto contém conflitos ou repetições. Corrija-os antes de inverter."
                if not validation.is_valid
                else "A inversão criaria tokens incompatíveis com o formato, como um espaço. "
                "Para ler mensagens com este alfabeto, use a decifragem automática."
            )
            show_info_dialog("Não Foi Possível Inverter", message)
            return False
        if self._commit_mapping(inverted):
            self.notify("Alfabeto invertido e guardado")
            return True
        return False

    def clear_current_alphabet(self) -> bool:
        """Limpa todos os tokens do alfabeto ativo com rollback em falhas."""
        return self._commit_mapping({})

    # ----------------- Ações de Cifragem e Decifragem -----------------
    def get_mapping_error(self) -> str | None:
        validation = inspect_mapping(self.mapping)
        if validation.is_valid:
            return None
        return f"Corrija o alfabeto ativo no separador 'Alfabeto': {validation.summary}"

    def run_encryption(self, text: str, remove_accents: bool = False) -> str:
        error = self.get_mapping_error()
        if error:
            return error
        return encrypt_text_with_mapping(self.mapping, text, remove_accents=remove_accents)

    def run_decryption_mode_a(self, text: str) -> str:
        error = self.get_mapping_error()
        if error:
            return error
        reverse = {str(v).strip(): str(k) for k, v in self.mapping.items() if str(v).strip()}
        return decrypt_text_with_mapping(text, reverse)

    def run_decryption_mode_b(self, text: str, guesses: dict[str, str]) -> str:
        reverse = {t: val for t, val in guesses.items() if val}
        return decrypt_text_with_mapping(text, reverse)

    def transfer_to_decrypt(self, encrypted_text: str):
        """Transfere o resultado cifrado para a tela de decifragem e troca de aba."""
        self.decrypt_source_text = encrypted_text
        # A mudança de separador faz o único refresh/decifragem necessário.
        self.switch_screen("decrypt")

    # ----------------- Ações do Cofre (Vault) -----------------
    def _refresh_after_alphabet_change(self, mapping_changed: bool = True):
        self.update_header_status()
        if mapping_changed:
            self.editor_screen.refresh_all()
            self.encrypt_screen.encrypt_now()
        self.decrypt_screen.refresh_from_controller()

    @staticmethod
    def _validate_alphabet_name(name: str) -> str | None:
        return validate_alphabet_name(name)

    def _rollback_mutation(self, snapshot, message: str) -> str:
        self._restore_state(snapshot)
        self._refresh_after_alphabet_change(mapping_changed=True)
        return message

    def save_named_alphabet(self, name: str) -> str | None:
        name = name.strip()
        name_error = self._validate_alphabet_name(name)
        if name_error:
            return name_error
        validation = inspect_mapping(self.mapping)
        if not validation.is_valid:
            return f"Não é possível salvar um alfabeto com erros:\n{validation.summary}"

        snapshot = self._begin_mutation()
        if snapshot is None:
            return "Não foi possível gravar as edições atuais. Verifique o armazenamento."
        self.active_alphabet_name = name
        self.saved_alphabets[name] = dict(self.mapping)
        self.saved_guesses[name] = dict(self.guesses)
        touch_metadata(self.alphabet_metadata, name)
        self._dirty = True
        if not self._persist_to_disk(show_errors=False):
            return self._rollback_mutation(
                snapshot,
                "Não foi possível gravar o alfabeto. Nada foi alterado; tente novamente.",
            )
        self._refresh_after_alphabet_change(mapping_changed=False)
        return None

    def load_alphabet(self, name: str) -> str | None:
        if name not in self.saved_alphabets:
            return "O alfabeto escolhido já não existe."
        if name == self.active_alphabet_name:
            return None

        snapshot = self._begin_mutation()
        if snapshot is None:
            return "Não foi possível concluir a gravação anterior antes de trocar de alfabeto."
        self.active_alphabet_name = name
        self.mapping = dict(self.saved_alphabets[name])
        self.guesses = dict(self.saved_guesses.get(name, {}))
        self._dirty = True
        if not self._persist_to_disk(show_errors=False):
            return self._rollback_mutation(
                snapshot, "Não foi possível ativar o alfabeto. A seleção anterior foi mantida."
            )
        self._refresh_after_alphabet_change(mapping_changed=True)
        return None

    def rename_alphabet(self, old_name: str, new_name: str) -> str | None:
        if old_name not in self.saved_alphabets:
            return "O alfabeto que tentou renomear já não existe."
        new_name = new_name.strip()
        name_error = self._validate_alphabet_name(new_name)
        if name_error:
            return name_error
        if new_name == old_name:
            return None
        if new_name in self.saved_alphabets:
            return f'Já existe um alfabeto com o nome "{new_name}".'

        snapshot = self._begin_mutation()
        if snapshot is None:
            return "Não foi possível concluir a gravação anterior antes de renomear."
        self.saved_alphabets[new_name] = self.saved_alphabets.pop(old_name)
        self.saved_guesses[new_name] = self.saved_guesses.pop(old_name, {})
        if old_name in self.alphabet_metadata:
            touch_metadata(self.alphabet_metadata, new_name)
            self.alphabet_metadata[new_name] = {
                **self.alphabet_metadata.pop(old_name),
                "modified": self.alphabet_metadata[new_name]["modified"],
            }
        if self.active_alphabet_name == old_name:
            self.active_alphabet_name = new_name
        self._dirty = True
        if not self._persist_to_disk(show_errors=False):
            return self._rollback_mutation(
                snapshot, "Não foi possível gravar o novo nome. O nome anterior foi mantido."
            )
        self._refresh_after_alphabet_change(mapping_changed=False)
        return None

    def delete_alphabet(self, name: str) -> str | None:
        if name not in self.saved_alphabets:
            return "O alfabeto que tentou apagar já não existe."
        if len(self.saved_alphabets) <= 1:
            return "Mantenha pelo menos um alfabeto guardado."

        snapshot = self._begin_mutation()
        if snapshot is None:
            return "Não foi possível concluir a gravação anterior antes de apagar."
        self.saved_alphabets.pop(name)
        self.saved_guesses.pop(name, None)
        self.alphabet_metadata.pop(name, None)
        mapping_changed = self.active_alphabet_name == name
        if mapping_changed:
            self.active_alphabet_name = next(iter(self.saved_alphabets))
            self.mapping = dict(self.saved_alphabets[self.active_alphabet_name])
            self.guesses = dict(self.saved_guesses.get(self.active_alphabet_name, {}))
        self._dirty = True
        if not self._persist_to_disk(show_errors=False):
            return self._rollback_mutation(
                snapshot, "Não foi possível gravar a remoção. O alfabeto foi mantido."
            )
        self._refresh_after_alphabet_change(mapping_changed=mapping_changed)
        return None

    def duplicate_alphabet(self, name: str) -> str | None:
        """Clona um alfabeto guardado com nome único derivado."""
        if name not in self.saved_alphabets:
            return "O alfabeto escolhido já não existe."
        snapshot = self._begin_mutation()
        if snapshot is None:
            return "Não foi possível concluir a gravação anterior antes de duplicar."
        new_name = self._unique_alphabet_name(name)
        source_mapping = self.mapping if name == self.active_alphabet_name else self.saved_alphabets[name]
        source_guesses = self.guesses if name == self.active_alphabet_name else self.saved_guesses.get(name, {})
        self.saved_alphabets[new_name] = dict(source_mapping)
        self.saved_guesses[new_name] = dict(source_guesses)
        touch_metadata(self.alphabet_metadata, new_name)
        self._dirty = True
        if not self._persist_to_disk(show_errors=False):
            return self._rollback_mutation(
                snapshot, "Não foi possível gravar a duplicação. Nada foi alterado."
            )
        self._refresh_after_alphabet_change(mapping_changed=False)
        return None

    # ----------------- Cofre cifrado / histórico -----------------
    def unlock_vault(self, passphrase: str) -> str | None:
        """Desbloqueia o cofre cifrado e adota o snapshot guardado."""
        if self.repository is None:
            return "O repositório de dados não está disponível."
        try:
            saved, active = self.repository.unlock(passphrase)
        except ValueError as exc:
            return str(exc)
        except Exception as exc:  # disco, formato inesperado, etc.
            return f"Não foi possível desbloquear o cofre: {exc}"
        self._vault_locked = False
        self.saved_alphabets = saved
        self.active_alphabet_name = active
        self.saved_guesses = dict(self.repository.saved_guesses)
        self.prefs = dict(self.repository.saved_prefs)
        self.alphabet_metadata = self._copy_metadata(self.repository.saved_metadata)
        self.mapping = dict(saved.get(active, {}))
        self.guesses = dict(self.saved_guesses.get(active, {}))
        # Rascunhos selados dentro do cofre: repõe os textos de trabalho.
        draft_encrypt = self.get_draft("encrypt")
        draft_decrypt = self.get_draft("decrypt")
        if draft_encrypt:
            self.encrypt_source_text = draft_encrypt
        if draft_decrypt:
            self.decrypt_source_text = draft_decrypt
        self._dirty = False
        self._refresh_after_alphabet_change(mapping_changed=True)
        if hasattr(self, "vault_screen"):
            self.vault_screen.refresh_list()
            self.vault_screen.refresh_history()
        if draft_encrypt and hasattr(self, "encrypt_screen"):
            self.encrypt_screen.input_field.text = draft_encrypt
        if draft_decrypt and hasattr(self, "decrypt_screen"):
            self.decrypt_screen.set_cipher_text(draft_decrypt)
        return None

    def set_master_passphrase(self, passphrase: str) -> str | None:
        """Liga a cifragem em repouso e regrava já o ficheiro local."""
        if self.repository is None:
            return "O repositório de dados não está disponível."
        if self._vault_locked:
            return "Desbloqueie o cofre primeiro."
        snapshot = self._begin_mutation()
        if snapshot is None:
            return "Não foi possível concluir a gravação anterior."
        self.repository.enable_encryption(passphrase)
        self._dirty = True
        if not self._persist_to_disk(show_errors=False):
            self.repository.disable_encryption()
            return self._rollback_mutation(
                snapshot, "Não foi possível cifrar o cofre. Nada foi alterado."
            )
        return None

    def remove_master_passphrase(self) -> str | None:
        """Desliga a cifragem em repouso e regrava em claro."""
        if self.repository is None:
            return "O repositório de dados não está disponível."
        if self._vault_locked:
            return "Desbloqueie o cofre primeiro."
        snapshot = self._begin_mutation()
        if snapshot is None:
            return "Não foi possível concluir a gravação anterior."
        self.repository.disable_encryption()
        self._dirty = True
        if not self._persist_to_disk(show_errors=False):
            return self._rollback_mutation(
                snapshot, "Não foi possível remover a cifragem. Nada foi alterado."
            )
        return None

    def get_history(self) -> list[dict]:
        """Histórico opt-in guardado nas preferências (JSON serializado)."""
        try:
            raw = json.loads(str(self.prefs.get("history_json", "[]")))
        except (TypeError, ValueError):
            return []
        if not isinstance(raw, list):
            return []
        return [entry for entry in raw if isinstance(entry, dict) and entry.get("text")]

    def record_history(self, kind: str, text: str) -> None:
        """Regista no histórico apenas se o utilizador aderiu (opt-in)."""
        if not text or not self.prefs.get("keep_history"):
            return
        updated = append_history(self.get_history(), kind, text,
                                 self.active_alphabet_name)
        self.prefs = {**self.prefs,
                      "history_json": json.dumps(updated, ensure_ascii=False)}
        self.schedule_autosave()

    def drafts_enabled(self) -> bool:
        """Rascunhos: opt-in explícito, ou automáticos com cofre cifrado.

        Com a palavra-passe mestra ativa as preferências (incluindo os
        rascunhos) vivem dentro do envelope selado — selados em repouso.
        Sem cifragem, só guardam se o utilizador ativar «Guardar Rascunhos».
        """
        if self.prefs.get("keep_drafts"):
            return True
        repository = self.repository
        return bool(repository is not None and repository.is_encrypted
                    and not self._vault_locked)

    def set_draft(self, kind: str, text: str) -> None:
        """Persiste o rascunho de Cifrar/Decifrar (se ativo), sem undo."""
        if kind not in ("encrypt", "decrypt") or not self.drafts_enabled():
            return
        key = f"draft_{kind}"
        if text:
            if self.prefs.get(key) == text:
                return
            self.prefs = {**self.prefs, key: text}
        else:
            if key not in self.prefs:
                return
            self.prefs = {k: v for k, v in self.prefs.items() if k != key}
        self.schedule_autosave()

    def get_draft(self, kind: str) -> str:
        return str(self.prefs.get(f"draft_{kind}", "") or "")

    def clear_drafts(self) -> None:
        changed = False
        new_prefs = dict(self.prefs)
        for kind in ("encrypt", "decrypt"):
            if f"draft_{kind}" in new_prefs:
                new_prefs.pop(f"draft_{kind}")
                changed = True
        if changed:
            self.prefs = new_prefs
            self.schedule_autosave()

    def clear_history(self) -> None:
        if "history_json" in self.prefs:
            self.prefs = {k: v for k, v in self.prefs.items() if k != "history_json"}
            self.schedule_autosave()

    def export_active_json(self) -> str:
        return AlphabetRepository.export_json(self.active_alphabet_name, self.mapping)

    def export_alphabet_json(self, name: str) -> str:
        mapping = self.mapping if name == self.active_alphabet_name else self.saved_alphabets.get(name, {})
        return AlphabetRepository.export_json(name, mapping)

    def export_full_backup_json(self) -> str:
        saved = self._copy_collection(self.saved_alphabets)
        saved[self.active_alphabet_name] = dict(self.mapping)
        guesses = self._copy_collection(self.saved_guesses)
        guesses[self.active_alphabet_name] = dict(self.guesses)
        return AlphabetRepository.export_full_backup(
            saved, self.active_alphabet_name, guesses,
            metadata=self._copy_metadata(self.alphabet_metadata))

    def export_sealed_full_backup(self, passphrase: str) -> str:
        """Backup completo selado: os alfabetos não viajam em claro."""
        return encrypt_with_passphrase(self.export_full_backup_json(), passphrase)

    @staticmethod
    def classify_import_text(text: str) -> str:
        """Delegado de `storage.app_state.classify_import_text`."""
        return classify_import_text(text)

    def restore_sealed_backup(self, token: str, passphrase: str) -> str | None:
        try:
            plaintext = decrypt_with_passphrase(token, passphrase)
        except ValueError as exc:
            return str(exc)
        return self.restore_full_backup_json(plaintext)

    def _unique_alphabet_name(self, base_name: str) -> str:
        return unique_alphabet_name(base_name, self.saved_alphabets)

    def import_json_alphabet(self, raw_json: str) -> str | None:
        try:
            name, mapping = AlphabetRepository.import_json(raw_json)
        except Exception as exc:
            return str(exc)

        snapshot = self._begin_mutation()
        if snapshot is None:
            return "Não foi possível concluir a gravação anterior antes da importação."
        name = self._unique_alphabet_name(name)
        self.active_alphabet_name = name
        self.mapping = mapping
        self.guesses = {}
        self.saved_alphabets[name] = dict(mapping)
        self.saved_guesses[name] = {}
        touch_metadata(self.alphabet_metadata, name)
        self._dirty = True
        if not self._persist_to_disk(show_errors=False):
            return self._rollback_mutation(
                snapshot, "O JSON é válido, mas não foi possível gravar. Nada foi importado."
            )
        self._refresh_after_alphabet_change(mapping_changed=True)
        return None

    def restore_full_backup_json(self, raw_json: str) -> str | None:
        try:
            saved, active, guesses = AlphabetRepository.import_full_backup_data(raw_json)
        except Exception as exc:
            return str(exc)

        self._cancel_autosave()
        future = self._autosave_future
        if future is not None and not future.done():
            self._autosave_pending = True
            return (
                "Uma gravação automática ainda está em curso. "
                "Tente restaurar novamente dentro de instantes."
            )
        # Após a conclusão, restaurar é explícito mesmo se o autosave antigo falhou.
        self._wait_for_autosave(show_errors=False, wait=False)
        snapshot = self._snapshot_state()
        self._push_undo(snapshot)
        self.saved_alphabets = saved
        self.saved_guesses = guesses
        try:
            restored_metadata = AlphabetRepository.import_backup_metadata(raw_json)
        except Exception:
            restored_metadata = {}
        self.alphabet_metadata = restored_metadata
        for restored_name in saved:
            if restored_name not in self.alphabet_metadata:
                touch_metadata(self.alphabet_metadata, restored_name)
        self.active_alphabet_name = active
        self.mapping = dict(saved[active])
        self.guesses = dict(guesses.get(active, {}))
        self._dirty = True
        if not self._persist_to_disk(show_errors=False, allow_unsupported=True):
            return self._rollback_mutation(
                snapshot, "O backup é válido, mas não foi possível gravá-lo. Nada foi substituído."
            )
        self._refresh_after_alphabet_change(mapping_changed=True)
        return None

    def on_pause(self):
        """Android pode encerrar o processo sem chamar on_stop."""
        self.flush_autosave(show_errors=False)
        return True

    def on_stop(self):
        """Cancela callbacks, grava a edição final e encerra o único worker."""
        self._stopping = True
        self._cancel_autosave()
        if self._feedback_event is not None:
            self._feedback_event.cancel()
            self._feedback_event = None
        for screen in (self.encrypt_screen, self.decrypt_screen):
            cancel_pending = getattr(screen, "cancel_pending", None)
            if cancel_pending:
                cancel_pending()
        self.flush_autosave(show_errors=False)
        self._coord().shutdown()
        for screen in (
            self.encrypt_screen,
            self.editor_screen,
            self.decrypt_screen,
            self.classical_screen,
            self.vault_screen,
        ):
            Window.unbind(width=screen._on_window_width)
        Window.unbind(on_key_down=self._on_window_key_down)
        Window.unbind(width=self._on_window_width)


# Nome histórico, mantido como alias para compatibilidade (testes e
# código externo que importava a classe com o nome antigo).
FrasesSecretasApp = KryphrasisApp


if __name__ == "__main__":
    KryphrasisApp().run()
