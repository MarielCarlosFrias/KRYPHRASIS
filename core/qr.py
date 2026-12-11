"""Códigos QR: gerar a matriz (segno) e ler imagens (zxing-cpp + Pillow).

Âmbito formal da leitura de QR: **a partir de ficheiros de imagem**
(PNG/JPG) no desktop e na CLI. A leitura por câmara em direto não está
incluída: exigiria `zxing-cpp` nativo também no Android via
python-for-android (sem receita p4a) e permissões de câmara — no
Android a app gera QRs, mas a leitura faz-se por ficheiro/clipboard.
As dependências de leitura são importadas tardiamente e, se faltarem,
o erro diz exatamente o que instalar.
"""

def qr_matrix(content: str) -> tuple[tuple[int, ...], ...]:
    """Matriz (linhas de 0/1, sem zona de silêncio) do QR de `content`."""
    try:
        import segno
    except ImportError as exc:
        raise RuntimeError(
            "A biblioteca de QR (segno) não está instalada nesta versão."
        ) from exc
    qr = segno.make(content, error="m")
    return tuple(tuple(int(cell) for cell in row) for row in qr.matrix)


def decode_qr_from_image_bytes(data: bytes) -> str:
    """Texto do primeiro QR legível numa imagem (bytes PNG/JPG/...)."""
    try:
        import zxingcpp
    except ImportError as exc:
        raise RuntimeError(
            "A leitura de QR (zxing-cpp) não está instalada nesta versão. "
            "No desktop: pip install zxing-cpp Pillow."
        ) from exc
    try:
        from PIL import Image
    except ImportError as exc:
        raise RuntimeError(
            "A leitura de QR (Pillow) não está instalada nesta versão."
        ) from exc
    import io

    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception as exc:
        raise ValueError("Não foi possível abrir a imagem.") from exc
    results = zxingcpp.read_barcodes(image)
    if not results:
        raise ValueError("Nenhum código QR encontrado na imagem.")
    text = results[0].text
    if not text:
        raise ValueError("O código QR não contém texto legível.")
    return str(text)


def encode_qr_png(content: str, out_path: str, scale: int = 10, border: int = 4) -> None:
    """Grava um PNG com o QR de `content` (CLI/desktop; requer segno+Pillow)."""
    try:
        import segno
    except ImportError as exc:
        raise RuntimeError(
            "A biblioteca de QR (segno) não está instalada nesta versão."
        ) from exc
    qr = segno.make(content, error="m")
    qr.save(out_path, kind="png", scale=scale, border=border)
