"""Diálogos, modais sem borda dupla e notificações Toast para o KRYPHRASIS."""
from collections.abc import Callable
from pathlib import Path

from kivy.clock import Clock
from kivy.core.clipboard import Clipboard
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.filechooser import FileChooserIconView
from kivy.uix.gridlayout import GridLayout
from kivy.uix.modalview import ModalView
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from kivy.utils import platform

from core.i18n import tr
from ui.components.buttons import AppButton
from ui.components.inputs import AppTextInput
from ui.theme import THEME, apply_surface, make_label, make_wrapping_label


class AppPopup(Popup):
    """Popup estilizado sem moldura dupla e com ajuste responsivo ao ecrã."""

    def __init__(self, on_escape: Callable[[], None] | None = None, **kwargs):
        if isinstance(kwargs.get("title"), str):
            kwargs["title"] = tr(kwargs["title"])
        self._on_escape = on_escape
        self._desired_height = kwargs.get("height", dp(240))
        kwargs.setdefault("title_color", THEME["text_primary"])
        kwargs.setdefault("title_size", dp(15))
        kwargs.setdefault("separator_color", THEME["border"])
        kwargs.setdefault("background", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("overlay_color", (0, 0, 0, 0.72))
        super().__init__(**kwargs)
        _register_modal(self)
        self.bind(on_open=self._bind_window_events, on_dismiss=self._unbind_window_events)

    def _bind_window_events(self, *_args):
        Window.bind(size=self._on_window_size, on_key_down=self._on_window_key_down)
        self._on_window_size()

    def _unbind_window_events(self, *_args):
        Window.unbind(size=self._on_window_size, on_key_down=self._on_window_key_down)

    def _on_window_size(self, *_args):
        if self.size_hint_y is None:
            max_h = max(dp(140), Window.height - dp(24))
            self.height = min(self._desired_height, max_h)
            self.center_y = Window.height / 2

    def _on_window_key_down(self, _window, key, _scancode, _codepoint, _modifiers):
        if key == 27:  # Escape
            self.dismiss()
            if self._on_escape:
                self._on_escape()
            return True
        return False

_active_toast: BoxLayout | None = None
_active_toast_event = None

# Modais atualmente abertos. A navegação com Escape/voltar do Android consulta
# este registo para não roubar o evento a um diálogo que ainda está no ecrã.
_open_modals: list["ModalView"] = []


def _register_modal(modal: ModalView) -> None:
    # on_pre_open é disparado de imediato (on_open só chega no fim da animação).
    modal.bind(on_pre_open=_on_modal_opened, on_dismiss=_on_modal_dismiss)


def _on_modal_opened(modal: ModalView) -> None:
    if modal not in _open_modals:
        _open_modals.append(modal)


def _on_modal_dismiss(modal: ModalView) -> None:
    if modal in _open_modals:
        _open_modals.remove(modal)


def has_open_modal() -> bool:
    """True enquanto existir um diálogo visível."""
    _open_modals[:] = [modal for modal in _open_modals if getattr(modal, "_is_open", False)]
    return bool(_open_modals)


_TOAST_MIN_WIDTH = dp(240)
_TOAST_MAX_WIDTH = dp(420)
_TOAST_MARGIN = dp(16)
_TOAST_PADDING = [dp(14), dp(8)]


def _toast_width() -> float:
    """Largura útil sem depender de uma medição única feita na criação."""
    return min(_TOAST_MAX_WIDTH, max(_TOAST_MIN_WIDTH, Window.width - dp(32)))


def show_toast(message: str, kind: str = "success", duration: float = 2.2) -> None:
    """Exibe uma notificação flutuante não-bloqueante no canto inferior da janela."""
    global _active_toast, _active_toast_event

    if _active_toast_event is not None:
        _active_toast_event.cancel()
        _active_toast_event = None
    if _active_toast is not None and _active_toast.parent is not None:
        Window.unbind(size=_active_toast._toast_sync)
        _active_toast.parent.remove_widget(_active_toast)
        _active_toast = None

    if kind == "error":
        outline = THEME["crimson"]
        text_col = THEME["crimson"]
    elif kind == "info":
        outline = THEME["indigo"]
        text_col = THEME["text_primary"]
    else:
        outline = THEME["emerald"]
        text_col = THEME["emerald"]

    toast = BoxLayout(
        size_hint=(None, None),
        size=(_toast_width(), dp(42)),
        padding=_TOAST_PADDING,
        pos=(_TOAST_MARGIN, dp(18)),
    )
    apply_surface(toast, THEME["bg_elevated"], radius=10, outline_color=outline, outline_width=1.2)
    # Etiqueta com quebra de linha: mensagens longas (resumos de validação,
    # por exemplo) deixam de ser cortadas por uma altura fixa.
    lbl = make_wrapping_label(message, color=text_col, font_size=12, halign="center")
    lbl.bind(height=lambda _inst, value: setattr(toast, "height", max(dp(42), value + dp(16))))
    toast.add_widget(lbl)

    def _sync(*_args):
        width = _toast_width()
        toast.size = (width, toast.height)
        toast.pos = (max(_TOAST_MARGIN, Window.width - width - _TOAST_MARGIN), dp(18))

    toast._toast_sync = _sync
    Window.bind(size=_sync)

    try:
        Window.add_widget(toast)
    except Exception:
        Window.unbind(size=_sync)
        return

    _active_toast = toast

    def _dismiss(_dt):
        global _active_toast, _active_toast_event
        if toast.parent is not None:
            toast.parent.remove_widget(toast)
        if _active_toast is toast:
            _active_toast = None
        _active_toast_event = None
        Window.unbind(size=_sync)

    _active_toast_event = Clock.schedule_once(_dismiss, duration)


def _clamped_modal_height(desired: float) -> float:
    """Nunca maior que a área útil, para não cortar modais em ecrãs estreitos."""
    if Window.height <= 0:
        return desired
    return min(desired, max(dp(140), Window.height - dp(24)))


def _watch_modal_height(modal: ModalView, desired: float) -> None:
    """Mantém o modal dentro do ecrã mesmo depois de uma rotação/redimensionamento."""

    def _sync(*_args):
        modal.height = _clamped_modal_height(desired)
        if modal.parent is not None:
            modal.center_y = Window.height / 2

    Window.bind(size=_sync)
    modal.bind(on_dismiss=lambda *_args: Window.unbind(size=_sync))
    _sync()


def _create_modal(title: str, width_ratio: float = 0.85, height: float = 220):
    """Cria ModalView limpa com card arredondado e cabeçalho interno sem borda dupla."""
    modal = ModalView(
        size_hint=(width_ratio, None),
        height=_clamped_modal_height(dp(height)),
        background="",
        background_color=(0, 0, 0, 0),
        overlay_color=(0, 0, 0, 0.72),
        auto_dismiss=True,
    )
    _register_modal(modal)
    _watch_modal_height(modal, dp(height))
    card = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(12))
    apply_surface(card, THEME["bg_surface"], radius=12, outline_color=THEME["border"], outline_width=1.1)

    header = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(8))
    header.add_widget(make_label(title, height=30, color=THEME["text_primary"], font_size=15, bold=True))
    card.add_widget(header)

    divider = Widget(size_hint_y=None, height=dp(1))
    apply_surface(divider, THEME["border"], radius=0)
    card.add_widget(divider)

    modal.add_widget(card)
    return modal, card


def show_info_dialog(title: str, message: str, on_close: Callable[[], None] | None = None) -> AppPopup:
    """Exibe um diálogo informativo moderno com botão de confirmação."""
    box = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(12))
    apply_surface(box, THEME["bg_surface"], radius=12, outline_color=THEME["border"])

    scroll = ScrollView(bar_width=dp(4), scroll_type=["bars", "content"])
    lbl = make_label(message, height=None, color=THEME["text_primary"], font_size=13, halign="center")
    lbl.bind(texture_size=lambda inst, val: setattr(inst, "height", max(dp(40), val[1] + dp(8))))
    scroll.add_widget(lbl)
    box.add_widget(scroll)

    close_btn = AppButton(text="Entendido", variant="primary", height=48, font_size=13)
    popup = AppPopup(
        title=title,
        content=box,
        size_hint=(0.85, None),
        height=dp(240),
        on_escape=on_close,
    )

    def _dismiss(*_):
        popup.dismiss()
        if on_close:
            on_close()

    close_btn.bind(on_release=_dismiss)
    box.add_widget(close_btn)
    popup.open()
    return popup


def show_confirm_dialog(
    title: str,
    message: str,
    on_confirm: Callable[[], None],
    confirm_text: str = "Confirmar",
    is_danger: bool = False,
) -> ModalView:
    """Exibe um diálogo modal de confirmação com opções de Cancelar e Confirmar."""
    modal, card = _create_modal(title, width_ratio=0.82, height=225)

    lbl = make_label(message, height=None, color=THEME["text_primary"], font_size=13, halign="center")
    card.add_widget(lbl)

    actions = GridLayout(cols=2, size_hint_y=None, height=dp(42), spacing=dp(10))
    cancel_btn = AppButton(text="Cancelar", variant="secondary", height=42, font_size=12)
    confirm_btn = AppButton(
        text=confirm_text,
        variant="danger" if is_danger else "primary",
        height=42,
        font_size=12,
    )

    cancel_btn.bind(on_release=lambda *_: modal.dismiss())

    def _do_confirm(*_):
        modal.dismiss()
        on_confirm()

    confirm_btn.bind(on_release=_do_confirm)
    actions.add_widget(cancel_btn)
    actions.add_widget(confirm_btn)
    card.add_widget(actions)

    modal.open()
    return modal


def show_input_dialog(
    title: str,
    prompt: str,
    default_text: str,
    on_confirm: Callable[[str], str | None],
    confirm_text: str = "Salvar",
    hint: str = "Escreva aqui...",
    *,
    password: bool = False,
    confirm_password: bool = False,
    strength: bool = False,
) -> ModalView:
    """Diálogo modal de entrada com validação inline.

    Com `password=True` o campo fica mascarado (com botão mostrar/ocultar)
    e o valor **não** é aparado — espaços à volta podem fazer parte da
    frase. `confirm_password=True` pede a frase duas vezes (evita selar
    com um typo irreversível) e `strength=True` mostra a força estimada.
    """
    modal, card = _create_modal(
        title, width_ratio=0.82, height=255 + (44 if confirm_password else 0) + (22 if strength else 0))

    if prompt:
        card.add_widget(make_label(prompt, height=22, color=THEME["text_secondary"], font_size=12))

    row = BoxLayout(orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(42))
    text_field = AppTextInput(text=default_text, hint=hint, multiline=False, height=42,
                              password=password)
    row.add_widget(text_field)
    if password:
        toggle = AppButton(text="Mostrar", variant="ghost", height=42, font_size=11,
                           size_hint_x=0.28)

        def _toggle(_btn, _field=text_field, _button=toggle):
            _field.password = not _field.password
            _button.text = "Mostrar" if _field.password else "Ocultar"

        toggle.bind(on_release=_toggle)
        row.add_widget(toggle)
    card.add_widget(row)

    confirm_field = None
    if confirm_password:
        confirm_field = AppTextInput(text="", hint="Repita a palavra-passe",
                                     multiline=False, height=42, password=True)
        card.add_widget(confirm_field)

    strength_label = None
    if strength:
        from core.secure_cipher import passphrase_strength

        strength_label = make_label("", height=20, color=THEME["text_secondary"], font_size=11)

        def _on_strength(_inst, value):
            _score, label = passphrase_strength(value)
            strength_label.text = tr(f"Força: {label}")

        text_field.bind(text=_on_strength)
        card.add_widget(strength_label)

    error_label = make_label("", height=20, color=THEME["crimson"], font_size=11)
    card.add_widget(error_label)

    actions = GridLayout(cols=2, size_hint_y=None, height=dp(42), spacing=dp(10))
    cancel_btn = AppButton(text="Cancelar", variant="secondary", height=42, font_size=12)
    confirm_btn = AppButton(text=confirm_text, variant="primary", height=42, font_size=12)

    cancel_btn.bind(on_release=lambda *_: modal.dismiss())

    def _submit(*_):
        val = text_field.text if password else text_field.text.strip()
        if confirm_field is not None and confirm_field.text != val:
            error_label.text = tr("As palavras-passe não coincidem.")
            confirm_field.set_error_state(True)
            return
        err = on_confirm(val)
        if err:
            error_label.text = tr(str(err))
            text_field.set_error_state(True)
            return
        modal.dismiss()

    text_field.bind(on_text_validate=_submit)
    if confirm_field is not None:
        confirm_field.bind(on_text_validate=_submit)
    confirm_btn.bind(on_release=_submit)
    actions.add_widget(cancel_btn)
    actions.add_widget(confirm_btn)
    card.add_widget(actions)

    modal.open()
    Clock.schedule_once(lambda _dt: setattr(text_field, "focus", True), 0.1)
    return modal


def show_json_dialog(
    title: str,
    initial_text: str = "",
    mode: str = "export",
    on_import: Callable[[str], str | None] | None = None,
    on_copied: Callable[[], None] | None = None,
) -> ModalView:
    """Exibe o diálogo modal para importação ou exportação de JSON com suporte à área de transferência."""
    modal, card = _create_modal(title, width_ratio=0.90, height=430)

    editor = AppTextInput(
        text=initial_text,
        hint="Cole aqui o conteúdo JSON do alfabeto..." if mode == "import" else "",
        multiline=True,
        height=dp(260),
        readonly=(mode == "export"),
    )
    card.add_widget(editor)

    # Erros de importação têm de ser vistos: fechar em silêncio faria o
    # utilizador acreditar que um backup inválido foi restaurado.
    error_label = make_wrapping_label("", color=THEME["crimson"], font_size=11)
    card.add_widget(error_label)

    actions = GridLayout(cols=2, size_hint_y=None, height=dp(44), spacing=dp(8))

    if mode == "export":
        copy_btn = AppButton(text="Copiar JSON", icon_name="copy", variant="primary", height=44, font_size=12)

        def _copy(*_):
            try:
                Clipboard.copy(editor.text)
                show_toast("JSON copiado para a área de transferência!")
                if on_copied:
                    on_copied()
            except Exception as e:
                show_info_dialog("Erro", f"Não foi possível acessar a área de transferência: {e}")
            modal.dismiss()

        copy_btn.bind(on_release=_copy)
        actions.add_widget(copy_btn)
    else:
        import_btn = AppButton(text="Importar e Ativar", variant="primary", height=44, font_size=12)

        def _import(*_):
            if on_import is None:
                modal.dismiss()
                return
            error = on_import(editor.text)
            if error:
                error_label.text = str(error)
                editor.set_error_state(True)
                return
            modal.dismiss()

        import_btn.bind(on_release=_import)
        actions.add_widget(import_btn)

    close_btn = AppButton(text="Fechar", variant="secondary", height=44, font_size=12)
    close_btn.bind(on_release=lambda *_: modal.dismiss())
    actions.add_widget(close_btn)

    card.add_widget(actions)
    modal.open()
    return modal


def _picker_start_path() -> str:
    """Pasta inicial acessível: no Android, os ficheiros externos da app.

    O Android moderno (scoped storage) só deixa apps ler/escrever sem
    permissões especiais nas suas pastas próprias em /sdcard/Android/
    data/<pacote>/files — é aí que o seletor deve abrir por omissão.
    Qualquer falha cai para o diretório de dados da app.
    """
    if platform == "android":
        try:
            from jnius import autoclass

            activity = autoclass("org.kivy.android.PythonActivity").mActivity
            external_dirs = activity.getExternalFilesDirs(None)
            if external_dirs is not None and len(external_dirs) > 0:
                return str(external_dirs[0].getAbsolutePath())
        except Exception:
            pass
        try:
            from kivy.app import App

            running = App.get_running_app()
            if running is not None and running.user_data_dir:
                return str(running.user_data_dir)
        except Exception:
            pass
    return str(Path.home())


def show_file_picker(
    title: str,
    on_select: Callable[[str], None],
    *,
    save_mode: bool = False,
    default_filename: str = "kryphrasis_export.txt",
    filters: list[tuple[str, list[str]]] | None = None,
) -> ModalView:
    """Seletor de ficheiro/pasta num popup (Kivy FileChooser).

    Em modo de leitura devolve o caminho do ficheiro escolhido; em modo
    de gravação devolve pasta escolhida + nome do campo de texto.
    """
    modal, card = _create_modal(title, width_ratio=0.92, height=470)
    chooser = FileChooserIconView(
        path=_picker_start_path(),
        dirselect=False,
        multiple=False,
        filters=filters or [],
        size_hint_y=None,
        height=dp(250),
    )
    card.add_widget(chooser)
    if platform == "android":
        card.add_widget(make_wrapping_label(
            tr("No Android, escolha uma pasta acessível à aplicação ou use colar texto."),
            color=THEME["text_secondary"], font_size=11,
        ))

    filename_input = None
    if save_mode:
        filename_input = AppTextInput(
            text=default_filename, hint="nome-do-ficheiro.txt", multiline=False, height=42
        )
        card.add_widget(filename_input)

    error_label = make_wrapping_label("", color=THEME["crimson"], font_size=11)
    card.add_widget(error_label)

    actions = GridLayout(cols=2, size_hint_y=None, height=dp(44), spacing=dp(8))
    cancel_btn = AppButton(text="Cancelar", variant="secondary", height=44, font_size=12)
    confirm_btn = AppButton(
        text="Selecionar Pasta" if save_mode else "Selecionar Ficheiro",
        variant="primary", height=44, font_size=12,
    )

    def _choose(*_):
        if save_mode:
            folder = Path(chooser.path)
            name = (filename_input.text.strip() if filename_input else "") or default_filename
            if "/" in name or "\\" in name:
                error_label.text = tr("Escolha um ficheiro .json ou .txt com o alfabeto/backup.")
                return
            target = folder / name
        else:
            if not chooser.selection:
                error_label.text = tr("Escolha um ficheiro .json ou .txt com o alfabeto/backup.")
                return
            target = Path(chooser.selection[0])
            if target.is_dir():
                chooser.path = str(target)
                return
        modal.dismiss()
        on_select(str(target))

    chooser.bind(on_submit=lambda *_: _choose())
    cancel_btn.bind(on_release=lambda *_: modal.dismiss())
    confirm_btn.bind(on_release=_choose)
    actions.add_widget(cancel_btn)
    actions.add_widget(confirm_btn)
    card.add_widget(actions)
    modal.open()
    return modal
