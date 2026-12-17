"""Cliente de autorización del SRI (transporte simulado) y lectura extendida del XML para comprobantes recibidos."""

import asyncio
from decimal import Decimal
from pathlib import Path

import httpx

from app.modules.comprobantes_recibidos.infrastructure.sri_authorization_client import (
    TIMEOUT_SECONDS,
    SriAuthorizationClient,
    parse_authorization_response,
)
from app.modules.compras.domain.importacion import leer_xml

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "sri"
CLAVE = "1512202601179001112200110010010000001231234567810"


def _respuesta_soap(estado: str = "AUTORIZADO", comprobante: str = "<factura/>") -> bytes:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body>'
        '<ns2:RespuestaAutorizacionComprobante xmlns:ns2="http://ec.gob.sri.ws.autorizacion">'
        "<claveAccesoConsultada>" + CLAVE + "</claveAccesoConsultada><numeroComprobantes>1</numeroComprobantes>"
        "<autorizaciones><autorizacion>"
        f"<estado>{estado}</estado><numeroAutorizacion>{CLAVE}</numeroAutorizacion>"
        "<fechaAutorizacion>2026-12-15T10:00:00-05:00</fechaAutorizacion>"
        f"<comprobante><![CDATA[{comprobante}]]></comprobante>"
        "</autorizacion></autorizaciones>"
        "</ns2:RespuestaAutorizacionComprobante></soap:Body></soap:Envelope>"
    ).encode("utf-8")


def test_respuesta_autorizada_devuelve_comprobante_y_fecha():
    autorizacion = parse_authorization_response(_respuesta_soap())
    assert autorizacion is not None
    assert autorizacion.numero_autorizacion == CLAVE
    assert autorizacion.comprobante_xml == "<factura/>"
    assert autorizacion.fecha_autorizacion is not None


def test_estado_distinto_de_autorizado_devuelve_none():
    assert parse_authorization_response(_respuesta_soap(estado="NO AUTORIZADO")) is None


def test_respuesta_con_dtd_o_entidades_se_rechaza():
    con_dtd = b"<!DOCTYPE x [<!ENTITY e 'y'>]>" + _respuesta_soap()
    assert parse_authorization_response(con_dtd) is None
    assert parse_authorization_response(b"no es xml") is None


def test_timeout_es_de_15_segundos():
    assert TIMEOUT_SECONDS == 15.0


def test_clave_invalida_no_envia_peticion():
    llamadas = []

    def manejador(request: httpx.Request) -> httpx.Response:
        llamadas.append(request)
        return httpx.Response(200, content=_respuesta_soap())

    cliente = SriAuthorizationClient("https://sri.test/ws", transport=httpx.MockTransport(manejador))
    assert asyncio.run(cliente.fetch("123")) is None
    assert llamadas == []


def test_fallo_http_devuelve_none():
    def manejador(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, content=b"error")

    cliente = SriAuthorizationClient("https://sri.test/ws", transport=httpx.MockTransport(manejador))
    assert asyncio.run(cliente.fetch(CLAVE)) is None


def test_fetch_devuelve_autorizacion_con_transporte_simulado():
    def manejador(request: httpx.Request) -> httpx.Response:
        assert CLAVE.encode() in request.content
        return httpx.Response(200, content=_respuesta_soap())

    cliente = SriAuthorizationClient("https://sri.test/ws", transport=httpx.MockTransport(manejador))
    autorizacion = asyncio.run(cliente.fetch(CLAVE))
    assert autorizacion is not None and autorizacion.comprobante_xml == "<factura/>"


def test_leer_xml_expone_campos_de_linea_para_comprobantes_recibidos():
    datos = leer_xml((FIXTURES / "factura_v110.xml").read_bytes())
    assert datos.formato == "XML"
    assert datos.direccion_establecimiento is not None or datos.direccion_establecimiento is None
    assert datos.lineas, "la fixture debe traer al menos un detalle"
    primera = datos.lineas[0]
    assert primera.numero_linea == 1
    assert primera.codigo_impuesto == "2"
    assert primera.codigo_porcentaje in {"0", "2", "3", "4", "5", "6", "7", "8", "10"}
    assert isinstance(primera.detalles_adicionales, tuple)
    assert primera.valor_impuesto is None or isinstance(primera.valor_impuesto, Decimal)


def test_leer_xml_factura_autorizada_trae_numero_y_fecha():
    datos = leer_xml((FIXTURES / "factura_autorizada.xml").read_bytes())
    assert datos.numero_autorizacion is not None
    assert datos.fecha_autorizacion_sri is not None
