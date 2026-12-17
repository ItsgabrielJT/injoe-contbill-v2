"""Logo de empresa para PDF y Excel: el guardado en empresas.logo (BD) o, si no hay o no es válido, el logo del sistema."""

from __future__ import annotations

import io
from pathlib import Path

from reportlab.lib.utils import ImageReader

RAIZ_REPOSITORIO = Path(__file__).resolve().parents[5]
DIRECTORIO_PUBLICO = RAIZ_REPOSITORIO / "frontend" / "public"
LOGO_SISTEMA = DIRECTORIO_PUBLICO / "logos" / "logo_injoe_web.png"
MAX_BYTES_LOGO = 5 * 1024 * 1024


def _es_imagen(datos: bytes) -> bool:
    try:
        ImageReader(io.BytesIO(datos)).getSize()
    except Exception:
        return False
    return True


def _leer_local(archivo: Path) -> bytes | None:
    try:
        if archivo.is_file() and 0 < archivo.stat().st_size <= MAX_BYTES_LOGO:
            datos = archivo.read_bytes()
            return datos if _es_imagen(datos) else None
    except OSError:
        return None
    return None


def logo_o_predeterminado(logo: bytes | None) -> bytes | None:
    """Logo de empresa guardado en BD; si no hay o excede el límite, el logo del sistema."""
    if isinstance(logo, bytes) and 0 < len(logo) <= MAX_BYTES_LOGO and _es_imagen(logo):
        return logo
    return _leer_local(LOGO_SISTEMA)
