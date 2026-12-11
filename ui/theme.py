"""Sistema de design, paleta de cores e utilitários visuais modernos."""
from collections.abc import Sequence
from pathlib import Path

from kivy.core.text import LabelBase
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from core.i18n import tr

# Paleta refinada Obsidian Dark + Emerald Accent
THEME = {
    "bg_window": (0.051, 0.067, 0.090, 1.0),        # #0D1117 - Fundo profundo
    "bg_surface": (0.086, 0.106, 0.133, 1.0),       # #161B22 - Painéis e cards
    "bg_elevated": (0.129, 0.149, 0.176, 1.0),      # #21262D - Elementos interativos
    "bg_input": (0.035, 0.050, 0.068, 1.0),         # #090D11 - Superfície de input
    "border": (0.188, 0.212, 0.239, 1.0),           # #30363D - Bordas sutis
    "border_focus": (0.063, 0.725, 0.506, 0.7),     # Esmeralda translúcido para foco
    "text_primary": (1.0, 1.0, 1.0, 1.0),           # Branco - máximo contraste
    "text_secondary": (0.545, 0.580, 0.620, 1.0),   # #8B949E - Texto secundário / muted
    "text_dark": (0.04, 0.06, 0.08, 1.0),           # Texto em fundos claros
    "emerald": (0.063, 0.725, 0.506, 1.0),          # #10B981 - Primário vibrante
    "emerald_dark": (0.045, 0.550, 0.380, 1.0),     # Esmeralda pressed/ativo
    "emerald_subtle": (0.063, 0.725, 0.506, 0.14),  # Esmeralda de fundo para badges/abas
    "emerald_border": (0.063, 0.725, 0.506, 0.50),  # Borda esmeralda sutil
    "indigo": (0.388, 0.400, 0.945, 1.0),           # #6366F1 - Acento em fundo escuro
    "indigo_subtle": (0.388, 0.400, 0.945, 0.16),
    "indigo_button": (0.310, 0.275, 0.898, 1.0),    # #4F46E5 - Contraste com branco
    "danger_button": (0.725, 0.110, 0.110, 1.0),    # #B91C1C - Contraste com branco
    "amber": (0.961, 0.620, 0.043, 1.0),            # #F59E0B - Avisos / Atenção
    "amber_subtle": (0.961, 0.620, 0.043, 0.14),
    "crimson": (0.937, 0.267, 0.267, 1.0),          # #EF4444 - Erros / Ações destrutivas
    "crimson_subtle": (0.937, 0.267, 0.267, 0.15),  # Fundo de alerta
    "crimson_border": (0.937, 0.267, 0.267, 0.45),  # Borda de alerta
}

THEME_DARK = dict(THEME)

# Tema claro com os mesmos papéis semânticos (preferência `theme`: dark/light,
# aplicada no arranque porque os ecrãs leem THEME uma única vez ao construir).
THEME_LIGHT = {
    "bg_window": (0.95, 0.96, 0.98, 1.0),
    "bg_surface": (1.0, 1.0, 1.0, 1.0),
    "bg_elevated": (0.92, 0.94, 0.97, 1.0),
    "bg_input": (0.97, 0.98, 0.99, 1.0),
    "border": (0.80, 0.84, 0.89, 1.0),
    "border_focus": (0.02, 0.55, 0.38, 0.9),
    "text_primary": (0.05, 0.08, 0.12, 1.0),
    "text_secondary": (0.35, 0.40, 0.47, 1.0),
    "text_dark": (0.04, 0.06, 0.08, 1.0),
    "emerald": (0.02, 0.55, 0.38, 1.0),
    "emerald_dark": (0.02, 0.45, 0.31, 1.0),
    "emerald_subtle": (0.02, 0.55, 0.38, 0.12),
    "emerald_border": (0.02, 0.55, 0.38, 0.55),
    "indigo": (0.25, 0.27, 0.85, 1.0),
    "indigo_subtle": (0.25, 0.27, 0.85, 0.12),
    "indigo_button": (0.22, 0.20, 0.80, 1.0),
    "danger_button": (0.72, 0.10, 0.10, 1.0),
    "amber": (0.80, 0.48, 0.03, 1.0),
    "amber_subtle": (0.80, 0.48, 0.03, 0.12),
    "crimson": (0.78, 0.12, 0.16, 1.0),
    "crimson_subtle": (0.78, 0.12, 0.16, 0.10),
    "crimson_border": (0.78, 0.12, 0.16, 0.45),
}

_FONT_SCALE = 1.0


def set_theme(name: str | None) -> str:
    """Aplica o tema (dark/light) mutando THEME; devolve o nome aplicado."""
    target = THEME_LIGHT if name == "light" else THEME_DARK
    THEME.clear()
    THEME.update(target)
    return "light" if name == "light" else "dark"


def set_font_scale(scale: float) -> float:
    """Escala global de fontes (1.0/1.15/1.3), aplicada nos construtores."""
    global _FONT_SCALE
    _FONT_SCALE = min(1.5, max(0.85, float(scale)))
    return _FONT_SCALE


def get_font_scale() -> float:
    return _FONT_SCALE


# Roboto não contém vários símbolos criptográficos nem os marcadores U+241E/U+241F.
# A fonte Symbola é redistribuída com a respetiva licença em assets/fonts.
SYMBOL_FONT = "KryphrasisSymbols"
_FONT_PATH = Path(__file__).resolve().parents[1] / "assets" / "fonts" / "Symbola_hint.ttf"
if not _FONT_PATH.is_file():
    raise FileNotFoundError(f"Fonte de símbolos em falta: {_FONT_PATH}")
LabelBase.register(
    name=SYMBOL_FONT,
    fn_regular=str(_FONT_PATH),
    fn_bold=str(_FONT_PATH),
    fn_italic=str(_FONT_PATH),
    fn_bolditalic=str(_FONT_PATH),
)


def apply_surface(
    widget: Widget,
    fill_color: Sequence[float],
    radius: float = 10,
    outline_color: Sequence[float] | None = None,
    outline_width: float = 1.0,
) -> Widget:
    """Aplica superfície arredondada e contorno responsivo a um widget Kivy."""
    r_dp = dp(radius)
    with widget.canvas.before:
        widget._theme_fill_color = Color(*fill_color)
        widget._theme_rect = RoundedRectangle(
            pos=widget.pos, size=widget.size, radius=[r_dp] * 4
        )
        if outline_color:
            widget._theme_outline_color = Color(*outline_color)
            widget._theme_line = Line(
                rounded_rectangle=(widget.x, widget.y, widget.width, widget.height, r_dp),
                width=outline_width,
            )

    def _sync(inst, _val):
        inst._theme_rect.pos = inst.pos
        inst._theme_rect.size = inst.size
        if hasattr(inst, "_theme_line"):
            inst._theme_line.rounded_rectangle = (
                inst.x, inst.y, inst.width, inst.height, dp(radius)
            )

    widget.bind(pos=_sync, size=_sync)
    return widget


def format_count(count: int, singular: str, plural: str) -> str:
    """Formata contadores sem formas como '1 tokens' (traduz o substantivo)."""
    return f"{count} {tr(singular) if count == 1 else tr(plural)}"


def make_label(
    text: str,
    height: float | None = 26,
    color: Sequence[float] | None = None,
    font_size: float = 13,
    bold: bool = False,
    halign: str = "left",
) -> Label:
    """Cria um Label padronizado com quebra de linha ajustável."""
    lbl = Label(
        text=tr(text),
        color=color or THEME["text_secondary"],
        font_size=dp(font_size * _FONT_SCALE),
        bold=bold,
        halign=halign,
        valign="middle",
    )
    if height is not None:
        lbl.size_hint_y = None
        lbl.height = dp(height)
    lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
    return lbl


def make_wrapping_label(
    text: str,
    color: Sequence[float] | None = None,
    font_size: float = 12,
    halign: str = "left",
) -> Label:
    """Label com altura dinâmica; desaparece do layout quando está vazio."""
    lbl = Label(
        text=tr(text),
        color=color or THEME["text_secondary"],
        font_size=dp(font_size * _FONT_SCALE),
        halign=halign,
        valign="top",
        size_hint_y=None,
        height=0,
    )
    lbl.bind(size=lambda inst, _val: setattr(inst, "text_size", (inst.width, None)))

    def _sync_height(inst, _val):
        if getattr(inst, "_wrapping_height_sync", False):
            return
        inst._wrapping_height_sync = True
        try:
            # Não depender de um frame extra para feedback e mensagens de erro.
            inst.texture_update()
            # Mesmo antes da textura ficar pronta, texto visível nunca colapsa.
            inst.height = (
                max(dp(font_size + 8), inst.texture_size[1]) if inst.text else 0
            )
        finally:
            inst._wrapping_height_sync = False

    lbl.bind(texture_size=_sync_height, text=_sync_height, text_size=_sync_height)
    return lbl
