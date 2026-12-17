"""Lectura pura de comprobantes: XML SRI (plano y envuelto en autorización) y RIDE PDF. Sin base de datos."""

from __future__ import annotations

import io
from decimal import Decimal
from pathlib import Path

import pytest

from app.modules.compras.domain import reglas
from app.modules.compras.domain.exceptions import (
    ArchivoExcedeLimite,
    ArchivoNoSoportado,
    RideIlegible,
    XmlInseguro,
    XmlInvalido,
)
from app.modules.compras.domain.importacion import LIMITE_ARCHIVO_BYTES, leer_ride, leer_xml, tipo_archivo

FIXTURES = Path(__file__).parent / "fixtures" / "sri"
CLAVE = "1512202601179001112200110010010000001231234567810"


def _xml_plano() -> bytes:
    return (FIXTURES / "factura_v110.xml").read_bytes()


def _xml_autorizado() -> bytes:
    return (FIXTURES / "factura_autorizada.xml").read_bytes()


def test_xml_plano_extrae_cabecera_y_numero():
    datos = leer_xml(_xml_plano())

    assert datos.formato == "XML"
    assert datos.clave_acceso == CLAVE
    assert datos.numero_documento == "001-001-000000123"
    assert datos.emisor_ruc == "1790011122001"
    assert datos.emisor_razon_social == "ACME SOCIEDAD ANONIMA"
    assert datos.comprador_identificacion == "1790012345001"
    assert str(datos.fecha_emision) == "2026-12-15"
    assert datos.numero_autorizacion is None
    assert datos.fecha_autorizacion_sri is None
    assert any("SIN AUTORIZACIÓN" in a for a in datos.advertencias)


def test_xml_plano_extrae_lineas_con_tarifa_y_descuento_en_porcentaje():
    datos = leer_xml(_xml_plano())

    assert len(datos.lineas) == 2
    primera, segunda = datos.lineas
    assert primera.codigo_principal == "P-001"
    assert primera.descripcion == "PRODUCTO IMPORTADO UNO"
    assert primera.cantidad == Decimal("2.000000")
    assert primera.precio_unitario == Decimal("10.000000")
    assert primera.descuento == Decimal("2.00")
    assert primera.descuento_porcentaje == Decimal("10.00")
    assert primera.subtotal == Decimal("18.00")
    assert primera.codigo_tarifa == "4"
    assert primera.tipo_impuesto == "15"
    assert segunda.codigo_principal == "SRV-1"
    assert segunda.codigo_tarifa == "0"
    assert segunda.tipo_impuesto == "0"


def test_xml_plano_totales_coinciden_con_el_calculo_del_backend():
    datos = leer_xml(_xml_plano())

    assert datos.totales["subtotal_15"] == Decimal("18.00")
    assert datos.totales["iva_15"] == Decimal("2.70")
    assert datos.totales["subtotal_0"] == Decimal("50.00")
    assert datos.totales["descuento"] == Decimal("2.00")
    assert datos.totales["total"] == Decimal("70.70")

    calculado = reglas.calcular_totales(
        [reglas.EntradaLinea(l.cantidad, l.precio_unitario, l.descuento_porcentaje, l.tipo_impuesto) for l in datos.lineas]
    )
    assert calculado.subtotal_15 == datos.totales["subtotal_15"]
    assert calculado.iva_15 == datos.totales["iva_15"]
    assert calculado.subtotal_0 == datos.totales["subtotal_0"]
    assert calculado.total == datos.totales["total"]


def test_xml_envuelto_en_autorizacion_toma_numero_y_fecha_de_autorizacion():
    datos = leer_xml(_xml_autorizado())

    assert datos.clave_acceso == CLAVE
    assert datos.numero_autorizacion == CLAVE
    assert datos.fecha_autorizacion_sri is not None
    assert datos.fecha_autorizacion_sri.isoformat() == "2026-12-15T10:30:00-05:00"
    assert datos.numero_documento == "001-001-000000123"
    assert len(datos.lineas) == 2
    assert datos.totales["total"] == Decimal("70.70")
    assert not any("SIN AUTORIZACIÓN" in a for a in datos.advertencias)


def test_xml_guarda_el_documento_completo_como_texto():
    datos = leer_xml(_xml_autorizado())
    assert datos.xml_content is not None
    assert datos.xml_content.startswith("<?xml")
    assert "<autorizacion>" in datos.xml_content


@pytest.mark.parametrize(
    "contenido",
    [
        b'<?xml version="1.0"?><!DOCTYPE factura [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><factura>&xxe;</factura>',
        b'<?xml version="1.0"?><!doctype factura><factura/>',
        b'<?xml version="1.0"?><!ENTITY x "y"><factura/>',
    ],
)
def test_xml_con_doctype_o_entidades_se_rechaza(contenido):
    with pytest.raises(XmlInseguro):
        leer_xml(contenido)


def test_xml_envuelto_con_doctype_interno_se_rechaza():
    interno = b'<?xml version="1.0"?><!DOCTYPE factura><factura/>'
    envuelto = b"<autorizacion><comprobante><![CDATA[" + interno + b"]]></comprobante></autorizacion>"
    with pytest.raises(XmlInseguro):
        leer_xml(envuelto)


def test_xml_que_no_es_factura_se_rechaza():
    with pytest.raises(XmlInvalido):
        leer_xml(b'<?xml version="1.0"?><nota_credito version="1.1.0"></nota_credito>')


def test_xml_mal_formado_se_rechaza():
    with pytest.raises(XmlInvalido):
        leer_xml(b"<factura><infoTributaria>")


def test_tipo_archivo_acepta_xml_y_pdf_por_extension_y_firma():
    assert tipo_archivo("factura.xml", _xml_plano()) == "XML"
    assert tipo_archivo("RIDE.PDF", b"%PDF-1.4\n%fake") == "RIDE"


def test_tipo_archivo_rechaza_extension_no_soportada():
    with pytest.raises(ArchivoNoSoportado):
        tipo_archivo("factura.exe", _xml_plano())


def test_tipo_archivo_rechaza_contenido_que_no_coincide_con_la_extension():
    with pytest.raises(ArchivoNoSoportado):
        tipo_archivo("factura.xml", b"%PDF-1.4 falso")
    with pytest.raises(ArchivoNoSoportado):
        tipo_archivo("ride.pdf", _xml_plano())


def test_tipo_archivo_rechaza_vacio():
    with pytest.raises(ArchivoNoSoportado):
        tipo_archivo("factura.xml", b"")


def test_tipo_archivo_rechaza_mas_de_dos_megas():
    grande = b"<" + b"a" * (LIMITE_ARCHIVO_BYTES + 1)
    with pytest.raises(ArchivoExcedeLimite):
        tipo_archivo("factura.xml", grande)


def _ride_pdf() -> bytes:
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(40, 800, "FACTURA")
    pdf.drawString(40, 780, "RUC: 1790011122001")
    pdf.drawString(40, 760, "RAZON SOCIAL: ACME SOCIEDAD ANONIMA")
    pdf.drawString(40, 740, "No. 001-001-000000123")
    pdf.drawString(40, 720, f"CLAVE DE ACCESO: {CLAVE}")
    pdf.drawString(40, 700, "FECHA DE EMISION: 15/12/2026")
    pdf.drawString(40, 680, "VALOR TOTAL: $70.70")
    pdf.save()
    return buffer.getvalue()


def test_ride_pdf_extrae_clave_numero_ruc_fecha_y_total():
    datos = leer_ride(_ride_pdf())

    assert datos.formato == "RIDE"
    assert datos.clave_acceso == CLAVE
    assert datos.numero_documento == "001-001-000000123"
    assert datos.emisor_ruc == "1790011122001"
    assert str(datos.fecha_emision) == "2026-12-15"
    assert datos.totales["total"] == Decimal("70.70")
    assert datos.lineas == []
    assert any("LÍNEAS NO LEÍDAS" in a for a in datos.advertencias)


def test_ride_pdf_sin_texto_devuelve_advertencia_y_no_rompe():
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    canvas.Canvas(buffer).save()
    datos = leer_ride(buffer.getvalue())

    assert datos.clave_acceso is None
    assert any("CLAVE DE ACCESO" in a for a in datos.advertencias)


def test_ride_pdf_corrupto_se_rechaza():
    with pytest.raises(RideIlegible):
        leer_ride(b"%PDF-1.4 esto no es un pdf valido")
