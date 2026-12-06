"""Gera conjunto de ícones PNG vetoriais rasterizados com anti-aliasing via Pillow."""
from pathlib import Path
from PIL import Image, ImageDraw

ICONS_DIR = Path("assets/icons")
ICONS_DIR.mkdir(parents=True, exist_ok=True)

SIZE = 256
OUT_SIZE = (64, 64)
WHITE = (240, 246, 252, 255)
LINE_W = 16


def new_canvas():
    return Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))


def save_icon(img: Image.Image, name: str):
    res = img.resize(OUT_SIZE, Image.Resampling.LANCZOS)
    res.save(ICONS_DIR / f"{name}.png", "PNG")
    # Versão escura para botões com fundo esmeralda/verde
    dark_img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    # Troca pixels brancos por escuros
    r, g, b, a = res.split()
    dark_rgb = Image.new("RGB", OUT_SIZE, (10, 20, 15))
    dark = Image.merge("RGBA", (*dark_rgb.split(), a))
    dark.save(ICONS_DIR / f"{name}_dark.png", "PNG")


def gen_lock():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    # Corpo do cadeado
    d.rounded_rectangle([48, 100, 208, 224], radius=24, outline=WHITE, width=LINE_W)
    # Arco do cadeado
    d.arc([76, 36, 180, 140], start=180, end=0, fill=WHITE, width=LINE_W)
    # Buraco da fechadura
    d.ellipse([116, 144, 140, 168], fill=WHITE)
    d.line([128, 164, 128, 192], fill=WHITE, width=8)
    save_icon(img, "lock")


def gen_unlock():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    # Corpo do cadeado
    d.rounded_rectangle([48, 108, 208, 228], radius=24, outline=WHITE, width=LINE_W)
    # Arco aberto
    d.arc([76, 24, 180, 128], start=180, end=0, fill=WHITE, width=LINE_W)
    d.line([76, 76, 76, 108], fill=WHITE, width=LINE_W)
    # Buraco da fechadura
    d.ellipse([116, 152, 140, 176], fill=WHITE)
    d.line([128, 172, 128, 198], fill=WHITE, width=8)
    save_icon(img, "unlock")


def gen_alphabet():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    # Desenho geométrico da letra 'A' e 'B'
    # Traço esquerdo do A
    d.line([56, 208, 108, 48], fill=WHITE, width=LINE_W)
    # Traço direito do A
    d.line([108, 48, 160, 208], fill=WHITE, width=LINE_W)
    # Barra horizontal do A
    d.line([78, 148, 138, 148], fill=WHITE, width=LINE_W)
    # Ponto decorativo / símbolo ao lado
    d.rounded_rectangle([178, 96, 216, 208], radius=10, outline=WHITE, width=LINE_W)
    save_icon(img, "alphabet")


def gen_vault():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    # Caixa do cofre
    d.rounded_rectangle([40, 40, 216, 216], radius=24, outline=WHITE, width=LINE_W)
    # Volante central do cofre (círculo)
    d.ellipse([92, 92, 164, 164], outline=WHITE, width=LINE_W)
    # Raios do volante
    d.line([128, 76, 128, 92], fill=WHITE, width=LINE_W)
    d.line([128, 164, 128, 180], fill=WHITE, width=LINE_W)
    d.line([76, 128, 92, 128], fill=WHITE, width=LINE_W)
    d.line([164, 128, 180, 128], fill=WHITE, width=LINE_W)
    # Fechadura / dobradiça lateral
    d.line([216, 76, 226, 76], fill=WHITE, width=12)
    d.line([216, 180, 226, 180], fill=WHITE, width=12)
    save_icon(img, "vault")


def gen_copy():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    # Papel de trás
    d.rounded_rectangle([84, 40, 216, 172], radius=16, outline=WHITE, width=LINE_W)
    # Papel da frente
    d.rounded_rectangle([40, 84, 172, 216], radius=16, fill=(13, 17, 23, 255), outline=WHITE, width=LINE_W)
    save_icon(img, "copy")


def gen_send():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    # Seta para a direita (arrow-right moderna)
    d.line([48, 128, 200, 128], fill=WHITE, width=LINE_W)
    d.line([144, 72, 200, 128], fill=WHITE, width=LINE_W)
    d.line([144, 184, 200, 128], fill=WHITE, width=LINE_W)
    save_icon(img, "send")


def gen_dice():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([48, 48, 208, 208], radius=32, outline=WHITE, width=LINE_W)
    # Pontos do dado (5 pontos)
    pts = [(88, 88), (168, 88), (128, 128), (88, 168), (168, 168)]
    for x, y in pts:
        d.ellipse([x - 12, y - 12, x + 12, y + 12], fill=WHITE)
    save_icon(img, "dice")


def gen_refresh():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    d.arc([52, 52, 204, 204], start=45, end=330, fill=WHITE, width=LINE_W)
    # Ponta da seta
    d.polygon([(194, 60), (220, 100), (168, 96)], fill=WHITE)
    save_icon(img, "refresh")


def gen_swap():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    # Seta superior (direita)
    d.line([56, 92, 190, 92], fill=WHITE, width=LINE_W)
    d.line([156, 62, 190, 92], fill=WHITE, width=LINE_W)
    d.line([156, 122, 190, 92], fill=WHITE, width=LINE_W)
    # Seta inferior (esquerda)
    d.line([66, 164, 200, 164], fill=WHITE, width=LINE_W)
    d.line([66, 164, 100, 134], fill=WHITE, width=LINE_W)
    d.line([66, 164, 100, 194], fill=WHITE, width=LINE_W)
    save_icon(img, "swap")


def gen_trash():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    # Tampa
    d.line([56, 68, 200, 68], fill=WHITE, width=LINE_W)
    d.line([100, 48, 156, 48], fill=WHITE, width=LINE_W)
    # Cesto
    d.line([72, 68, 84, 216], fill=WHITE, width=LINE_W)
    d.line([184, 68, 172, 216], fill=WHITE, width=LINE_W)
    d.line([84, 216, 172, 216], fill=WHITE, width=LINE_W)
    # Listras verticais
    d.line([112, 100, 112, 184], fill=WHITE, width=LINE_W - 4)
    d.line([144, 100, 144, 184], fill=WHITE, width=LINE_W - 4)
    save_icon(img, "trash")


def gen_plus():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    d.line([128, 56, 128, 200], fill=WHITE, width=LINE_W)
    d.line([56, 128, 200, 128], fill=WHITE, width=LINE_W)
    save_icon(img, "plus")


def gen_check():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    d.line([52, 136, 108, 192], fill=(16, 185, 129, 255), width=LINE_W + 4)
    d.line([108, 192, 208, 72], fill=(16, 185, 129, 255), width=LINE_W + 4)
    save_icon(img, "check")


def gen_alert():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    d.polygon([(128, 44), (220, 212), (36, 212)], outline=(239, 68, 68, 255), width=LINE_W)
    d.line([128, 96, 128, 156], fill=(239, 68, 68, 255), width=LINE_W)
    d.ellipse([120, 174, 136, 190], fill=(239, 68, 68, 255))
    save_icon(img, "alert")


def gen_paste():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([52, 52, 184, 216], radius=20, outline=WHITE, width=LINE_W)
    d.rounded_rectangle([92, 32, 144, 68], radius=10, fill=WHITE)
    d.line([92, 124, 144, 124], fill=WHITE, width=LINE_W - 2)
    d.line([92, 162, 144, 162], fill=WHITE, width=LINE_W - 2)
    save_icon(img, "paste")


def gen_eraser():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    d.polygon([(64, 176), (144, 60), (208, 108), (128, 212), (56, 212)], outline=WHITE, width=LINE_W)
    d.line([98, 128, 162, 174], fill=WHITE, width=LINE_W - 2)
    d.line([56, 212, 208, 212], fill=WHITE, width=LINE_W - 2)
    save_icon(img, "eraser")


def gen_save():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    d.polygon([(44, 44), (184, 44), (212, 72), (212, 212), (44, 212)], outline=WHITE, width=LINE_W)
    d.rectangle([82, 44, 164, 96], outline=WHITE, width=LINE_W - 4)
    d.rounded_rectangle([76, 140, 180, 212], radius=10, outline=WHITE, width=LINE_W - 4)
    save_icon(img, "save")


def gen_download():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    d.line([128, 44, 128, 164], fill=WHITE, width=LINE_W)
    d.line([84, 124, 128, 168], fill=WHITE, width=LINE_W)
    d.line([172, 124, 128, 168], fill=WHITE, width=LINE_W)
    d.line([48, 184, 48, 212], fill=WHITE, width=LINE_W)
    d.line([48, 212, 208, 212], fill=WHITE, width=LINE_W)
    d.line([208, 212, 208, 184], fill=WHITE, width=LINE_W)
    save_icon(img, "download")


def gen_upload():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    d.line([128, 168, 128, 48], fill=WHITE, width=LINE_W)
    d.line([84, 88, 128, 44], fill=WHITE, width=LINE_W)
    d.line([172, 88, 128, 44], fill=WHITE, width=LINE_W)
    d.line([48, 184, 48, 212], fill=WHITE, width=LINE_W)
    d.line([48, 212, 208, 212], fill=WHITE, width=LINE_W)
    d.line([208, 212, 208, 184], fill=WHITE, width=LINE_W)
    save_icon(img, "upload")


def gen_sparkles():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    # Estrela principal
    d.polygon(
        [(116, 36), (134, 98), (196, 116), (134, 134), (116, 196), (98, 134), (36, 116), (98, 98)],
        outline=WHITE,
        width=LINE_W - 2,
    )
    # Brilho secundário
    d.line([190, 164, 190, 212], fill=WHITE, width=LINE_W - 4)
    d.line([166, 188, 214, 188], fill=WHITE, width=LINE_W - 4)
    save_icon(img, "sparkles")


def gen_sliders():
    img = new_canvas()
    d = ImageDraw.Draw(img)
    for y, cx in [(68, 92), (128, 164), (188, 108)]:
        d.line([44, y, 212, y], fill=WHITE, width=LINE_W - 4)
        d.ellipse([cx - 20, y - 20, cx + 20, y + 20], fill=WHITE)
    save_icon(img, "sliders")


if __name__ == "__main__":
    gen_lock()
    gen_unlock()
    gen_alphabet()
    gen_vault()
    gen_copy()
    gen_send()
    gen_dice()
    gen_refresh()
    gen_swap()
    gen_trash()
    gen_plus()
    gen_check()
    gen_alert()
    gen_paste()
    gen_eraser()
    gen_save()
    gen_download()
    gen_upload()
    gen_sparkles()
    gen_sliders()
    print("Ícones gerados com sucesso!")
