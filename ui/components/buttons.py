"""Botões padronizados para o KRYPHRASIS — ícones desenhados via canvas (sem add_widget).

A abordagem anterior adicionava filhos (AnchorLayout → Image) ao Button via
add_widget().  Isso fazia com que os filhos participassem do dispatch de
on_touch_down e interceptassem eventos destinados a outros widgets (TextInput).

Agora o ícone é desenhado como uma instrução Rectangle no canvas.after do
botão, e o texto é exibido pelo mecanismo nativo do Label (super‑classe de
Button).  Nenhum filho é adicionado → nenhum conflito de touch.
"""
from pathlib import Path

from kivy.clock import Clock
from kivy.core.image import Image as CoreImage
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.behaviors import FocusBehavior
from kivy.uix.button import Button

from core.i18n import tr
from ui.theme import SYMBOL_FONT, THEME, apply_surface


class AppButton(FocusBehavior, Button):
    """Botão moderno com temas semânticos, cantos arredondados e ícone via canvas."""

    # Tamanho do ícone em dp
    _ICON_SIZE = 18
    # Espaço entre ícone e texto
    _ICON_PAD = 6

    def __init__(
        self,
        text: str = "",
        icon_name: str | None = None,
        variant: str = "secondary",
        height: float = 44,
        font_size: float = 13,
        radius: float = 8,
        **kwargs,
    ):
        text = tr(text)
        self.variant = variant
        self.radius = radius
        self.icon_name = icon_name
        self._icon_visible = True
        self._icon_texture = None
        self._icon_color: Color | None = None
        self._icon_rect: Rectangle | None = None

        kwargs.setdefault("size_hint_y", None)
        kwargs.setdefault("height", dp(height))
        kwargs.setdefault("bold", True)
        kwargs.setdefault("font_name", SYMBOL_FONT)
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")

        super().__init__(**kwargs)

        # Só depois de super().__init__() as propriedades do Kivy estão disponíveis.
        fill_color, text_color, outline_color = self._resolve_colors(variant)

        # Texto — usa a propriedade nativa do Label/Button
        # Adiciona espaço à esquerda para o ícone ocupar
        self._btn_text = text
        self.font_size = dp(font_size)
        self.color = text_color
        self.markup = False

        self.text = f"    {text}" if icon_name else text

        # Fundo arredondado e texto contido na largura disponível.
        apply_surface(
            self,
            fill_color,
            radius=radius,
            outline_color=outline_color or (0, 0, 0, 0),
        )
        self.bind(
            state=self._on_state_change,
            size=self._update_text_size,
            focus=self._on_focus_change,
            disabled=self._on_disabled_change,
        )
        self._update_text_size()

        # Carrega a textura do ícone e desenha no canvas.after
        if icon_name:
            self._load_icon(variant)
            self.bind(
                pos=self._update_icon_pos,
                size=self._update_icon_pos,
                texture_size=self._update_icon_pos,
            )
            # Agenda atualizações após o layout resolver os tamanhos e fontes
            Clock.schedule_once(lambda _: self._update_icon_pos(), 0)
            Clock.schedule_once(lambda _: self._update_icon_pos(), 0.1)

    def _update_text_size(self, *_args):
        show_icon = self.icon_name and self._icon_visible
        reserved = dp(self._ICON_SIZE + self._ICON_PAD) if show_icon else 0
        self.text_size = (
            max(0, self.width - dp(16) - reserved),
            max(0, self.height - dp(4)),
        )

    def set_icon_visible(self, visible: bool):
        """Remove o espaço do ícone em ecrãs estreitos sem destruir o botão."""
        self._icon_visible = bool(visible)
        self.text = (
            f"    {self._btn_text}"
            if self.icon_name and self._icon_visible
            else self._btn_text
        )
        self._update_text_size()
        self._update_icon_pos()

    def keyboard_on_key_down(self, window, keycode, text, modifiers):
        """Enter/Espaço ativa; Tab mantém a navegação nativa do FocusBehavior."""
        if keycode[1] in ("enter", "kp_enter", "spacebar") and not self.disabled:
            self.dispatch("on_press")
            self.dispatch("on_release")
            return True
        return super().keyboard_on_key_down(window, keycode, text, modifiers)

    # -----------------------------------------------------------------
    #  Ícone — carregamento e desenho via canvas
    # -----------------------------------------------------------------
    def _resolve_icon_path(self, variant: str) -> str:
        if not self.icon_name:
            return ""
        suffix = "_dark" if variant == "primary" else ""
        icons_dir = Path(__file__).resolve().parents[2] / "assets" / "icons"
        p = icons_dir / f"{self.icon_name}{suffix}.png"
        if not p.exists():
            p = icons_dir / f"{self.icon_name}.png"
        return str(p)

    def _load_icon(self, variant: str):
        path = self._resolve_icon_path(variant)
        if not path:
            return
        try:
            tex = CoreImage(path).texture
        except Exception:
            return
        self._icon_texture = tex

        with self.canvas.after:
            _, text_color, _ = self._resolve_colors(variant)
            tint = (1, 1, 1, 1) if variant == "primary" else text_color
            self._icon_color = Color(*tint)
            self._icon_rect = Rectangle(
                texture=tex, size=(dp(self._ICON_SIZE), dp(self._ICON_SIZE))
            )

    def _update_icon_pos(self, *_args):
        if not self._icon_rect:
            return
        if not self._icon_visible:
            self._icon_rect.size = (0, 0)
            return
        icon_sz = dp(self._ICON_SIZE)

        # Posiciona o ícone à esquerda do centro do botão,
        # deslocado para a esquerda da metade da largura do texto + padding
        # Heurística: o texture_size do Button contém a largura real do texto
        if self.texture_size[0] > 0:
            content_w = self.texture_size[0] + icon_sz + dp(self._ICON_PAD)
            icon_x = self.center_x - content_w / 2
        else:
            icon_x = self.x + dp(12)

        icon_y = self.center_y - icon_sz / 2
        self._icon_rect.pos = (icon_x, icon_y)
        self._icon_rect.size = (icon_sz, icon_sz)

    # -----------------------------------------------------------------
    #  Cores e variantes
    # -----------------------------------------------------------------
    _DISABLED_COLORS = (
        THEME["bg_surface"],
        THEME["text_secondary"],
        THEME["border"],
    )

    def _resolve_colors(self, variant: str):
        """Cores efetivas; um botão desativado nunca parece clicável."""
        if self.disabled:
            return self._DISABLED_COLORS
        return self._colors_for_variant(variant)

    @staticmethod
    def _colors_for_variant(variant: str):
        if variant == "primary":
            return THEME["emerald"], THEME["text_dark"], None
        if variant == "tab_active":
            return THEME["emerald_subtle"], THEME["emerald"], THEME["emerald"]
        if variant == "emerald_subtle":
            return THEME["emerald_subtle"], THEME["emerald"], THEME["emerald_border"]
        if variant == "indigo":
            return THEME["indigo_button"], THEME["text_primary"], None
        if variant == "danger":
            return THEME["danger_button"], THEME["text_primary"], None
        if variant == "danger_subtle":
            return THEME["crimson_subtle"], THEME["crimson"], THEME["crimson_border"]
        if variant == "outline":
            return THEME["bg_surface"], THEME["text_primary"], THEME["border"]
        if variant == "ghost":
            return (0, 0, 0, 0), THEME["text_primary"], None
        # secondary (default)
        return THEME["bg_elevated"], THEME["text_primary"], THEME["border"]

    def _on_disabled_change(self, _instance, disabled):
        """Atualiza o aspeto sem depender de state/focus para o feedback visual."""
        fill_color, text_color, outline_color = self._resolve_colors(self.variant)
        if hasattr(self, "_theme_fill_color"):
            self._theme_fill_color.rgba = fill_color
        self.color = text_color
        if hasattr(self, "_theme_outline_color"):
            self._theme_outline_color.rgba = outline_color or (0, 0, 0, 0)
        if self._icon_color is not None:
            self._icon_color.rgba = text_color

    def _on_state_change(self, _instance, state):
        if not hasattr(self, "_theme_fill_color"):
            return
        if self.disabled:
            self._theme_fill_color.rgba = self._DISABLED_COLORS[0]
            return
        if state == "down":
            if self.variant == "primary":
                self._theme_fill_color.rgba = THEME["emerald_dark"]
            elif self.variant == "danger":
                self._theme_fill_color.rgba = (0.75, 0.18, 0.18, 1.0)
            elif self.variant == "tab_active":
                self._theme_fill_color.rgba = THEME["emerald_border"]
            else:
                self._theme_fill_color.rgba = THEME["bg_surface"]
        else:
            fill_color, _, _ = self._resolve_colors(self.variant)
            self._theme_fill_color.rgba = fill_color

    def _on_focus_change(self, _instance, focused):
        if not hasattr(self, "_theme_outline_color") or self.disabled:
            return
        if focused:
            self._theme_outline_color.rgba = THEME["text_primary"]
        else:
            _, _, outline = self._resolve_colors(self.variant)
            self._theme_outline_color.rgba = outline or (0, 0, 0, 0)

    def set_variant(self, variant: str):
        """Muda a variante visual do botão em tempo de execução."""
        self.variant = variant
        fill_color, text_color, _outline_color = self._resolve_colors(variant)
        if hasattr(self, "_theme_fill_color"):
            self._theme_fill_color.rgba = fill_color
        self.color = text_color

        self._on_focus_change(self, self.focus)

        if self._icon_color:
            self._icon_color.rgba = (1, 1, 1, 1) if variant == "primary" else text_color

        # Atualiza ícone para a variante correta
        if self.icon_name and self._icon_rect:
            path = self._resolve_icon_path(variant)
            if path:
                try:
                    tex = CoreImage(path).texture
                    self._icon_texture = tex
                    self._icon_rect.texture = tex
                except Exception:
                    pass
