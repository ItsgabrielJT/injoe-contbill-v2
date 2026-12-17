"""Cliente SOAP del WS público de autorización del SRI (autorizacionComprobante), solo lectura.

- La URL llega de configuración (SRI_AUTHORIZATION_URL), nunca del usuario. Timeout de 15 s.
- La clave de acceso se valida (49 dígitos) antes de enviar: no se envía nada si no cumple.
- Cualquier fallo (red, timeout, HTTP, respuesta no parseable, estado distinto de AUTORIZADO) devuelve None:
  el llamador decide el motivo. Nunca lanza por el SRI.
- La respuesta se rechaza si trae DTD o entidades (sin defusedxml: comprobación previa con la biblioteca estándar).
"""

from __future__ import annotations

import asyncio
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import httpx

TIMEOUT_SECONDS = 15.0
AUTHORIZED_STATE = "AUTORIZADO"
MAX_IN_FLIGHT = 4
MAX_RESPUESTA_BYTES = 5 * 1024 * 1024  # tope de la respuesta del SRI, leída en streaming (B1)
_ACCESS_KEY = re.compile(r"\d{49}")
_ZONA_ECUADOR = timezone(timedelta(hours=-5))
_SOAP_ENVELOPE = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" '
    'xmlns:ec="http://ec.gob.sri.ws.autorizacion">'
    "<soapenv:Header/>"
    "<soapenv:Body>"
    "<ec:autorizacionComprobante>"
    "<claveAccesoComprobante>{key}</claveAccesoComprobante>"
    "</ec:autorizacionComprobante>"
    "</soapenv:Body>"
    "</soapenv:Envelope>"
)


@dataclass(frozen=True)
class SriAuthorization:
    comprobante_xml: str
    numero_autorizacion: str | None
    fecha_autorizacion: datetime | None


class SriAuthorizationClient:
    def __init__(
        self,
        url: str,
        timeout: float = TIMEOUT_SECONDS,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._url = url
        self._timeout = timeout
        self._transport = transport

    async def fetch(self, access_key: str) -> SriAuthorization | None:
        if not _ACCESS_KEY.fullmatch(access_key or ""):
            return None
        body = _SOAP_ENVELOPE.format(key=access_key)
        try:
            async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
                async with client.stream(
                    "POST",
                    self._url,
                    content=body.encode("utf-8"),
                    headers={"Content-Type": "text/xml; charset=utf-8", "SOAPAction": ""},
                ) as response:
                    response.raise_for_status()
                    contenido = bytearray()
                    async for trozo in response.aiter_bytes():
                        contenido.extend(trozo)
                        if len(contenido) > MAX_RESPUESTA_BYTES:
                            return None
        except (httpx.HTTPError, httpx.InvalidURL):
            return None
        return parse_authorization_response(bytes(contenido))


_SEMAFORO_SRI = asyncio.Semaphore(MAX_IN_FLIGHT)


async def consultar_sri_limitado(cliente, clave: str) -> SriAuthorization | None:
    """Consulta al SRI con el límite global de 4 en vuelo. Cualquier fallo devuelve None."""
    async with _SEMAFORO_SRI:
        try:
            return await cliente.fetch(clave)
        except Exception:
            return None


def parse_authorization_response(content: bytes) -> SriAuthorization | None:
    """Devuelve la autorización solo si el estado es AUTORIZADO y trae el comprobante."""
    if b"<!DOCTYPE" in content.upper() or b"<!ENTITY" in content.upper():
        return None
    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        return None
    autorizacion = _find(root, "autorizacion")
    if autorizacion is None or _text(autorizacion, "estado") != AUTHORIZED_STATE:
        return None
    comprobante = _text(autorizacion, "comprobante")
    if not comprobante:
        return None
    return SriAuthorization(
        comprobante_xml=comprobante,
        numero_autorizacion=_text(autorizacion, "numeroAutorizacion"),
        fecha_autorizacion=parse_authorization_datetime(_text(autorizacion, "fechaAutorizacion")),
    )


def parse_authorization_datetime(raw: str | None) -> datetime | None:
    """fechaAutorizacion: ISO 8601 con zona o dd/mm/aaaa HH:MM:SS (hora de Guayaquil)."""
    if not raw:
        return None
    texto = raw.strip()
    try:
        return datetime.fromisoformat(texto)
    except ValueError:
        pass
    try:
        return datetime.strptime(texto, "%d/%m/%Y %H:%M:%S").replace(tzinfo=_ZONA_ECUADOR)
    except ValueError:
        return None


def _find(root: ET.Element, name: str) -> ET.Element | None:
    for node in root.iter():
        if isinstance(node.tag, str) and node.tag.rsplit("}", 1)[-1] == name:
            return node
    return None


def _text(root: ET.Element, name: str) -> str | None:
    node = _find(root, name)
    if node is None or node.text is None:
        return None
    return node.text.strip() or None
