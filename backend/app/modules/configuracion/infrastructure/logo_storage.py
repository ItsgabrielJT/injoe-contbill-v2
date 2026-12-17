from __future__ import annotations

import io
import warnings
from pathlib import Path

from PIL import Image, UnidentifiedImageError

MAX_LOGO_BYTES = 5 * 1024 * 1024
MAX_PIXELES_LOGO = 25_000_000
LADO_MAXIMO_LOGO = (1024, 1024)
FORMATOS_LOGO = ["PNG", "JPEG", "WEBP"]
ALLOWED_LOGO_TYPES = {"image/png", "image/jpeg", "image/webp"}
ALLOWED_LOGO_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


def validar_y_normalizar_logo(contenido: bytes, nombre: str | None, content_type: str | None) -> bytes:
    if not contenido:
        raise ValueError("El archivo del logo está vacío")
    if len(contenido) > MAX_LOGO_BYTES:
        raise ValueError("El logo no puede superar 5 MB")
    extension = Path(nombre or "").suffix.lower()
    if extension not in ALLOWED_LOGO_EXTENSIONS:
        raise ValueError("El logo debe ser PNG, JPEG o WebP")
    if content_type and content_type.lower() not in ALLOWED_LOGO_TYPES:
        raise ValueError("El logo debe ser PNG, JPEG o WebP")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(contenido), formats=FORMATOS_LOGO) as imagen:
                imagen.verify()
            with Image.open(io.BytesIO(contenido), formats=FORMATOS_LOGO) as imagen:
                if imagen.width < 1 or imagen.height < 1:
                    raise ValueError("La imagen del logo no tiene dimensiones válidas")
                if imagen.width * imagen.height > MAX_PIXELES_LOGO:
                    raise ValueError("El logo excede las dimensiones permitidas")
                if imagen.mode in {"RGBA", "LA"} or "transparency" in imagen.info:
                    normalizada = imagen.convert("RGBA")
                else:
                    normalizada = imagen.convert("RGB")
        normalizada.thumbnail(LADO_MAXIMO_LOGO)
        salida = io.BytesIO()
        normalizada.save(salida, format="PNG", optimize=True)
        resultado = salida.getvalue()
        if len(resultado) > MAX_LOGO_BYTES:
            raise ValueError("El logo no puede superar 5 MB")
        return resultado
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError("El logo excede las dimensiones permitidas") from exc
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("El archivo no contiene una imagen válida") from exc
