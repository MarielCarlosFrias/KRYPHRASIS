"""Campos de entrada de texto padronizados e com realce de foco."""
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

from core.i18n import tr
from ui.theme import SYMBOL_FONT, THEME, apply_surface, get_font_scale


class AppTextInput(TextInput):
    """TextInput estilizado com bordas refinadas e realce no foco."""

    def __init__(
        self,
        text: str = "",
        hint: str = "",
        multiline: bool = False,
        height: float = 44,
        readonly: bool = False,
        radius: float = 8,
        **kwargs
    ):
        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(height))
        kwargs.setdefault("padding", [dp(12), dp(10)])
        kwargs.setdefault("font_size", dp(14))
        # Escala de fonte da preferência (1.0/1.15/1.3), se configurada.
        if get_font_scale() != 1.0:
            kwargs["font_size"] = kwargs["font_size"] * get_font_scale()
        kwargs.setdefault("font_name", SYMBOL_FONT)
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_active", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("foreground_color", THEME["text_primary"])
        kwargs.setdefault("hint_text_color", (0.72, 0.77, 0.82, 1.0))
        kwargs.setdefault("cursor_color", THEME["emerald"])
        kwargs.setdefault(
            "selection_color",
            (THEME["emerald"][0], THEME["emerald"][1], THEME["emerald"][2], 0.35),
        )

        super().__init__(
            text=text,
            hint_text=tr(hint),
            multiline=multiline,
            readonly=readonly,
            **kwargs
        )
        self.radius = radius
        self.has_error = False
        self._focus_scroll_event = None
        apply_surface(
            self,
            THEME["bg_input"],
            radius=radius,
            outline_color=THEME["border"],
            outline_width=1.0,
        )
        self.bind(focus=self._on_textinput_focus_change)
        self._update_visual_state()

    def _on_textinput_focus_change(self, _instance, is_focused):
        self._update_visual_state()
        if self._focus_scroll_event is not None:
            self._focus_scroll_event.cancel()
            self._focus_scroll_event = None
        if is_focused and not self.readonly:
            # Espera o layout estabilizar; sem animação para não competir com o
            # deslocamento da janela causado pelo teclado virtual no Android.
            self._focus_scroll_event = Clock.schedule_once(self._scroll_into_view, 0)

    def _scroll_into_view(self, _dt):
        self._focus_scroll_event = None
        if not self.focus or not self.parent:
            return

        ancestor = self.parent
        while ancestor is not None and not isinstance(ancestor, ScrollView):
            ancestor = ancestor.parent
        if ancestor is None or not ancestor.parent:
            return

        try:
            ancestor.scroll_to(self, padding=dp(12), animate=False)
        except (AttributeError, ValueError):
            # Um campo pode ser removido entre o foco e esta chamada diferida.
            # A rolagem auxiliar nunca deve impedir a digitação.
            return

    def _update_visual_state(self):
        if not hasattr(self, "_theme_outline_color"):
            return
        if self.has_error:
            self._theme_outline_color.rgba = THEME["crimson"]
            self._theme_fill_color.rgba = THEME["crimson_subtle"]
            line_width = 1.4
        else:
            self._theme_fill_color.rgba = THEME["bg_input"]
            is_active = self.focus and not self.readonly
            self._theme_outline_color.rgba = (
                THEME["border_focus"] if is_active else THEME["border"]
            )
            line_width = 1.4 if is_active else 1.0
        if hasattr(self, "_theme_line"):
            self._theme_line.width = line_width

    def set_error_state(self, has_error: bool):
        """Altera a borda e fundo apenas quando o estado realmente muda."""
        normalized = bool(has_error)
        if self.has_error == normalized:
            return
        self.has_error = normalized
        self._update_visual_state()
