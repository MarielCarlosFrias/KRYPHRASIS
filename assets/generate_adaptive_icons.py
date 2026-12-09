"""Gera os ícones adaptativos do Android a partir do ícone da marca KRYPHRASIS.

O foreground recebe o logótipo recortado do ícone de origem sobre fundo
transparente; o background é uma cor sólida (#0D1117), igual à da interface.
"""
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

BRANDING_DIR = Path("assets/branding")
SOURCE_ICON = BRANDING_DIR / "app_icon.png"

# 108 dp a 3x (xxxhdpi) -> 324 px, como pedido pelas diretrizes de ícones adaptativos
ICON_SIZE_PX = 324
# O logótipo ocupa ~60% do centro para não ser cortado pelas máscaras do sistema
ICON_SCALE = 0.6
BACKGROUND_COLOR = (13, 17, 23)  # #0D1117
# Distância ao fundo abaixo da qual um pixel não conta como logótipo
EDGE_SOFT = 8   # abaixo deste valor o pixel fica totalmente transparente
EDGE_FULL = 48  # acima deste valor o pixel fica totalmente opaco


def border_color(img: Image.Image) -> tuple[int, int, int]:
    """Devolve a cor de fundo do ícone, medida nas bordas (mediana por canal)."""
    width, height = img.size
    frame = Image.new("RGB", (2 * width + 2 * height, 1))
    frame.paste(img.crop((0, 0, width, 1)), (0, 0))
    frame.paste(img.crop((0, height - 1, width, height)), (width, 0))
    frame.paste(img.crop((0, 0, 1, height)), (2 * width, 0))
    frame.paste(img.crop((width - 1, 0, width, height)), (2 * width + height, 0))
    return tuple(round(v) for v in ImageStat.Stat(frame).median)


def logo_alpha(rgb: Image.Image, bg_color: tuple[int, int, int]) -> Image.Image:
    """Máscara de alpha do logótipo: 0 no fundo, 255 no logótipo, rampa no contorno."""
    fundo = Image.new("RGB", rgb.size, bg_color)
    diff = ImageChops.difference(rgb, fundo)
    r, g, b = diff.split()
    dist = ImageChops.lighter(ImageChops.lighter(r, g), b)
    # Rampa suave para preservar o anti-aliasing das arestas do logótipo
    lut = [0] * EDGE_SOFT
    lut += [
        min(255, round((v - EDGE_SOFT) * 255 / (EDGE_FULL - EDGE_SOFT)))
        for v in range(EDGE_SOFT, 256)
    ]
    return dist.point(lut)


def gen_adaptive_foreground() -> None:
    """Cria adaptive_foreground.png (324x324) com o logótipo centrado e fundo transparente."""
    src = Image.open(SOURCE_ICON).convert("RGBA")
    rgb = src.convert("RGB")
    alpha = logo_alpha(rgb, border_color(rgb))

    # Recorta as margens que ficaram transparentes
    logo = src.crop(alpha.getbbox())
    logo.putalpha(alpha.crop(alpha.getbbox()))

    # Escala o logótipo para caber em ~60% do centro
    target = int(ICON_SIZE_PX * ICON_SCALE)
    scale = min(target / logo.width, target / logo.height)
    logo = logo.resize(
        (max(1, round(logo.width * scale)), max(1, round(logo.height * scale))),
        Image.Resampling.LANCZOS,
    )

    canvas = Image.new("RGBA", (ICON_SIZE_PX, ICON_SIZE_PX), (0, 0, 0, 0))
    offset = (
        (ICON_SIZE_PX - logo.width) // 2,
        (ICON_SIZE_PX - logo.height) // 2,
    )
    canvas.paste(logo, offset, logo)
    canvas.save(BRANDING_DIR / "adaptive_foreground.png", "PNG")


def gen_adaptive_background() -> None:
    """Cria adaptive_background.png (324x324) com a cor sólida #0D1117."""
    back = Image.new("RGB", (ICON_SIZE_PX, ICON_SIZE_PX), BACKGROUND_COLOR)
    back.save(BRANDING_DIR / "adaptive_background.png", "PNG")


if __name__ == "__main__":
    gen_adaptive_foreground()
    gen_adaptive_background()
    print("Ícones adaptativos gerados com sucesso!")
