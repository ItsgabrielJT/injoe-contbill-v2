"""Logo de empresa para PDF y Excel (copia segura de la lógica privada de facturacion/infrastructure/pdf_email.py).

Orden: URL pública (validación anti-SSRF en cada redirección) → archivo dentro de carpetas del sistema
(sin salir de ellas) → logo predeterminado del sistema. Devuelve bytes de imagen o None.
"""

from __future__ import annotations

import io
import ipaddress
import logging
import socket
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from reportlab.lib.utils import ImageReader

from app.core.config import settings

logger = logging.getLogger(__name__)

RAIZ_REPOSITORIO = Path(__file__).resolve().parents[5]
DIRECTORIO_PUBLICO = RAIZ_REPOSITORIO / "frontend" / "public"
LOGO_SISTEMA = DIRECTORIO_PUBLICO / "logos" / "logo_injoe_web.png"
MAX_BYTES_LOGO = 5 * 1024 * 1024
TIMEOUT_SEGUNDOS = 5


def _validar_url_publica(url: str) -> None:
    partes = urlsplit(url)
    if partes.scheme not in {"http", "https"} or not partes.hostname or partes.username or partes.password:
        raise ValueError("La URL del logo no es válida")
    try:
        direcciones = socket.getaddrinfo(partes.hostname, partes.port or (443 if partes.scheme == "https" else 80))
    except OSError as exc:
        raise ValueError("No se pudo resolver el host del logo") from exc
    for direccion in direcciones:
        if not ipaddress.ip_address(direccion[4][0]).is_global:
            raise ValueError("La URL del logo debe apuntar a un host público")


class _RedireccionSegura(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _validar_url_publica(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _es_imagen(datos: bytes) -> bool:
    try:
        ImageReader(io.BytesIO(datos)).getSize()
    except Exception:
        return False
    return True


def _descargar(url: str) -> bytes | None:
    try:
        _validar_url_publica(url)
        solicitud = Request(url, headers={"User-Agent": "INJOE-CONTBILL/1.0"})
        with build_opener(_RedireccionSegura()).open(solicitud, timeout=TIMEOUT_SEGUNDOS) as respuesta:
            if not respuesta.headers.get_content_type().startswith("image/"):
                return None
            contenido = respuesta.read(MAX_BYTES_LOGO + 1)
        if len(contenido) > MAX_BYTES_LOGO:
            logger.warning("Se omitió el logo remoto por exceder el tamaño permitido")
            return None
        return contenido if contenido and _es_imagen(contenido) else None
    except Exception:
        logger.warning("No se pudo cargar el logo remoto de la empresa", exc_info=True)
        return None


def _leer_local(archivo: Path) -> bytes | None:
    try:
        if archivo.is_file() and 0 < archivo.stat().st_size <= MAX_BYTES_LOGO:
            datos = archivo.read_bytes()
            return datos if _es_imagen(datos) else None
    except OSError:
        return None
    return None


def _ruta_dentro_de(base: Path, ruta: str) -> bytes | None:
    """Solo lee archivos cuya ruta resuelta queda dentro de `base` (evita ../ y rutas absolutas)."""
    base_resuelta = base.resolve()
    candidato = (base_resuelta / ruta.lstrip("/\\")).resolve()
    if not candidato.is_relative_to(base_resuelta):
        return None
    return _leer_local(candidato)


def _ruta_local(ruta: str) -> bytes | None:
    for base in (settings.logo_storage_path.parent, DIRECTORIO_PUBLICO):
        datos = _ruta_dentro_de(base, ruta)
        if datos:
            return datos
    return None


def obtener_logo(ruta_logo: str | None) -> bytes | None:
    """Logo de la empresa como bytes. Si no hay o no es válido, el logo predeterminado del sistema (o None)."""
    if ruta_logo and ruta_logo.strip():
        ruta = ruta_logo.strip()
        datos = _descargar(ruta) if urlsplit(ruta).scheme in {"http", "https"} else _ruta_local(ruta)
        if datos:
            return datos
    return _leer_local(LOGO_SISTEMA)
