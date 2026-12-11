#!/usr/bin/env python3
"""CLI headless do KRYPHRASIS: criptar, selar, resolver — sem GUI.

Exemplos:
    python cli.py encrypt --mapping alfabeto.json --text "olá mundo"
    python cli.py Caesar?  ->  python cli.py caesar 3 --text "ataque"
    python cli.py seal --passphrase "frase longa" --text "segredo"
    python cli.py open --passphrase "frase longa" --text "KRYPH2:…"
    python cli.py solve --text-file cifrado.txt --language pt

Texto a processar: --text, --text-file ou stdin (quando omitido).
Mapeamento: --mapping FILE (JSON {"name":…, "mapping":{…}} ou o mapa
direto) ou --alphabet NAME a partir do ficheiro de dados (--data).
"""

import argparse
import json
import sys
from pathlib import Path

from core.cipher import (
    decrypt_text_with_mapping,
    encrypt_text_with_mapping,
    generate_affine_mapping,
    generate_atbash_mapping,
    generate_caesar_mapping,
    generate_keyword_mapping,
)
from core.classical import (
    playfair_decrypt,
    playfair_encrypt,
    vigenere_decrypt,
    vigenere_encrypt,
)
from core.secure_cipher import decrypt_with_passphrase, encrypt_with_passphrase
from core.solver import guess_confidence, solve_substitution
from core.validator import inspect_mapping
from storage.alphabet_repository import AlphabetRepository


def _read_text(args: argparse.Namespace) -> str:
    if getattr(args, "text", None) is not None:
        return args.text
    if getattr(args, "text_file", None):
        return Path(args.text_file).read_text(encoding="utf-8")
    return sys.stdin.read()


def _load_mapping(args: argparse.Namespace) -> dict[str, str]:
    if getattr(args, "mapping", None):
        payload = json.loads(Path(args.mapping).read_text(encoding="utf-8"))
        mapping = payload.get("mapping", payload) if isinstance(payload, dict) else payload
        if not isinstance(mapping, dict):
            raise ValueError("O ficheiro de mapeamento não contém um objeto.")
        return {str(k): str(v) for k, v in mapping.items()}
    if getattr(args, "alphabet", None):
        data_path = Path(args.data) if getattr(args, "data", None) else _default_data_path()
        repository = AlphabetRepository(data_path)
        saved, _active = repository.load()
        if args.alphabet not in saved:
            raise ValueError(f"Alfabeto não encontrado nos dados: {args.alphabet}")
        return dict(saved[args.alphabet])
    raise ValueError("Indique --mapping FILE ou --alphabet NOME.")


def _default_data_path() -> Path:
    return Path.home() / ".local" / "share" / "kryphrasis" / "kryphrasis.json"


def _checked_mapping(mapping: dict[str, str]) -> dict[str, str]:
    validation = inspect_mapping(mapping)
    if not validation.is_valid:
        raise ValueError(f"Mapeamento inválido: {validation.summary}")
    return mapping


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kryphrasis", description="KRYPHRASIS — CLI de cifras")
    sub = parser.add_subparsers(dest="command", required=True)

    def _text_args(p):
        p.add_argument("--text", help="texto direto (predefinido: stdin)")
        p.add_argument("--text-file", help="ficheiro de texto de entrada")

    def _mapping_args(p):
        p.add_argument("--mapping", help="ficheiro JSON com o mapeamento")
        p.add_argument("--alphabet", help="nome do alfabeto no ficheiro de dados")
        p.add_argument("--data", help="ficheiro de dados do KRYPHRASIS")

    p_enc = sub.add_parser("encrypt", help="cifrar com um alfabeto guardado/mapeamento")
    _text_args(p_enc)
    _mapping_args(p_enc)
    p_enc.add_argument("--strip-accents", action="store_true")

    p_dec = sub.add_parser("decrypt", help="decifrar com um alfabeto guardado/mapeamento")
    _text_args(p_dec)
    _mapping_args(p_dec)

    for name, help_text in (("caesar", "gerar modelo César e cifrar"),
                            ("atbash", "gerar modelo Atbash e cifrar"),
                            ("keyword", "gerar alfabeto por palavra-chave e cifrar"),
                            ("affine", "gerar modelo Afim (a,b) e cifrar")):
        p_gen = sub.add_parser(name, help=help_text)
        _text_args(p_gen)
        if name == "caesar":
            p_gen.add_argument("shift", nargs="?", type=int, default=3)
        elif name == "keyword":
            p_gen.add_argument("word")
        elif name == "affine":
            p_gen.add_argument("a", type=int)
            p_gen.add_argument("b", type=int)
        p_gen.add_argument("--strip-accents", action="store_true")

    p_vig = sub.add_parser("vigenere", help="Vigenère (subcomando encrypt/decrypt)")
    _text_args(p_vig)
    p_vig.add_argument("--key", required=True)
    p_vig.add_argument("--decrypt", action="store_true")

    p_play = sub.add_parser("playfair", help="Playfair (subcomando encrypt/decrypt)")
    _text_args(p_play)
    p_play.add_argument("--key", required=True)
    p_play.add_argument("--decrypt", action="store_true")

    p_seal = sub.add_parser("seal", help="selar com palavra-passe (KRYPH2)")
    _text_args(p_seal)
    p_seal.add_argument("--passphrase", required=True)
    p_seal.add_argument("--legacy-v1", action="store_true", help="emitir formato KRYPH1")

    p_open = sub.add_parser("open", help="abrir um selo KRYPH1/KRYPH2")
    _text_args(p_open)
    p_open.add_argument("--passphrase", required=True)

    p_solve = sub.add_parser("solve", help="resolver substituição por frequências/trigramas")
    _text_args(p_solve)
    p_solve.add_argument("--language", default="pt", choices=["pt", "en"])
    p_solve.add_argument("--confidence", action="store_true",
                         help="mostrar confiança por token (JSON)")

    p_validate = sub.add_parser("validate", help="validar um ficheiro de mapeamento")
    p_validate.add_argument("mapping")

    p_list = sub.add_parser("list", help="listar alfabetos do ficheiro de dados")
    p_list.add_argument("--data")

    p_qr_read = sub.add_parser("qr-read", help="ler texto de um QR de imagem (requer zxing-cpp+Pillow)")
    p_qr_read.add_argument("image")

    p_qr_make = sub.add_parser("qr-make", help="gravar PNG com o QR do texto (requer segno+Pillow)")
    _text_args(p_qr_make)
    p_qr_make.add_argument("--out", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        command = args.command
        if command == "qr-read":
            from core.qr import decode_qr_from_image_bytes

            print(decode_qr_from_image_bytes(Path(args.image).read_bytes()))
            return 0

        if command == "qr-make":
            from core.qr import encode_qr_png

            encode_qr_png(_read_text(args).strip(), args.out)
            return 0

        if command == "validate":
            payload = json.loads(Path(args.mapping).read_text(encoding="utf-8"))
            mapping = payload.get("mapping", payload) if isinstance(payload, dict) else payload
            validation = inspect_mapping(
                {str(k): str(v) for k, v in mapping.items()} if isinstance(mapping, dict) else {})
            print(validation.summary)
            return 0 if validation.is_valid else 1

        if command == "list":
            data_path = Path(args.data) if args.data else _default_data_path()
            saved, active = AlphabetRepository(data_path).load()
            for name in saved:
                marker = " (ativo)" if name == active else ""
                print(f"{name}{marker}")
            return 0

        text = _read_text(args).rstrip("\n") if command not in ("seal", "open") else _read_text(args).strip()

        if command == "encrypt":
            mapping = _checked_mapping(_load_mapping(args))
            print(encrypt_text_with_mapping(mapping, text,
                                            remove_accents=args.strip_accents))
        elif command == "decrypt":
            mapping = _checked_mapping(_load_mapping(args))
            reverse = {v.strip(): k for k, v in mapping.items() if v.strip()}
            print(decrypt_text_with_mapping(text, reverse))
        elif command == "caesar":
            mapping = generate_caesar_mapping(shift=args.shift)
            print(encrypt_text_with_mapping(mapping, text,
                                            remove_accents=args.strip_accents))
        elif command == "atbash":
            mapping = generate_atbash_mapping()
            print(encrypt_text_with_mapping(mapping, text,
                                            remove_accents=args.strip_accents))
        elif command == "keyword":
            mapping = generate_keyword_mapping(args.word)
            print(encrypt_text_with_mapping(mapping, text,
                                            remove_accents=args.strip_accents))
        elif command == "affine":
            mapping = generate_affine_mapping(args.a, args.b)
            print(encrypt_text_with_mapping(mapping, text,
                                            remove_accents=args.strip_accents))
        elif command == "vigenere":
            fn = vigenere_decrypt if args.decrypt else vigenere_encrypt
            print(fn(text, args.key))
        elif command == "playfair":
            fn = playfair_decrypt if args.decrypt else playfair_encrypt
            print(fn(text, args.key))
        elif command == "seal":
            print(encrypt_with_passphrase(text, args.passphrase,
                                          version=1 if args.legacy_v1 else 2))
        elif command == "open":
            print(decrypt_with_passphrase(text, args.passphrase))
        elif command == "solve":
            solved = solve_substitution(text, language=args.language)
            if args.confidence:
                print(json.dumps({
                    "guesses": solved,
                    "confidence": guess_confidence(text, solved, language=args.language),
                }, ensure_ascii=False, indent=2))
            else:
                print(decrypt_text_with_mapping(text, solved))
        result = 0
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    return result


if __name__ == "__main__":
    raise SystemExit(main())
