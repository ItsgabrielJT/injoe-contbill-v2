"""Comprobantes de cobros y pagos llevan el logo de empresas.logo o, si no hay, el del sistema."""

import io
from datetime import date, datetime
from decimal import Decimal

from PIL import Image
from pypdf import PdfReader

from app.modules.cobros.application.views import AuditoriaCobro, DetalleCobro
from app.modules.cobros.infrastructure import documentos as docs_cobros
from app.modules.pagos.application.views import AuditoriaPago, DetallePago
from app.modules.pagos.infrastructure import documentos as docs_pagos
from app.shared.infrastructure.pdf import logo as modulo_logo
from app.shared.infrastructure.pdf.documento import Emisor


def _png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (40, 20), (41, 160, 245)).save(buffer, format="PNG")
    return buffer.getvalue()


def _auditoria_cobro() -> AuditoriaCobro:
    return AuditoriaCobro(None, None, None, None, None, None)


def _auditoria_pago() -> AuditoriaPago:
    return AuditoriaPago(None, None, None, None, None, None)


def _detalle_cobro() -> DetalleCobro:
    return DetalleCobro(
        id=1,
        numero=1,
        cliente_id=1,
        cliente_nombre="CLIENTE DE PRUEBA",
        identificacion="1790000000001",
        fecha=date(2026, 1, 10),
        descripcion=None,
        estado="PROCESADO",
        total=Decimal("100.00"),
        procesado_en=datetime(2026, 1, 10, 10, 0),
        procesado_por="ADMIN",
        anulacion=None,
        formas=[],
        cuotas=[],
        trazabilidad=[],
        auditoria=_auditoria_cobro(),
    )


def _detalle_pago() -> DetallePago:
    return DetallePago(
        id=1,
        numero=1,
        proveedor_id=1,
        proveedor_nombre="PROVEEDOR DE PRUEBA",
        identificacion="1790000000001",
        fecha=date(2026, 1, 10),
        descripcion=None,
        estado="PROCESADO",
        total=Decimal("100.00"),
        procesado_en=datetime(2026, 1, 10, 10, 0),
        procesado_por="ADMIN",
        anulacion=None,
        formas=[],
        cuotas=[],
        trazabilidad=[],
        auditoria=_auditoria_pago(),
    )


def test_comprobante_cobro_con_logo_genera_pdf(monkeypatch):
    espias: list = []

    def emisor_espia(*args, **kwargs):
        espias.append(kwargs)
        return Emisor(*args, **kwargs)

    monkeypatch.setattr(docs_cobros, "Emisor", emisor_espia)
    logo = _png()
    datos = docs_cobros.pdf_comprobante(_detalle_cobro(), ("INJOE SA", "1790000000001", "AV. PRUEBA 123", logo))
    assert datos.startswith(b"%PDF")
    assert len(PdfReader(io.BytesIO(datos)).pages) >= 1
    assert espias[-1]["logo"] == logo


def test_comprobante_pago_con_logo_genera_pdf(monkeypatch):
    espias: list = []

    def emisor_espia(*args, **kwargs):
        espias.append(kwargs)
        return Emisor(*args, **kwargs)

    monkeypatch.setattr(docs_pagos, "Emisor", emisor_espia)
    logo = _png()
    datos = docs_pagos.pdf_comprobante(_detalle_pago(), ("INJOE SA", "1790000000001", "AV. PRUEBA 123", logo))
    assert datos.startswith(b"%PDF")
    assert len(PdfReader(io.BytesIO(datos)).pages) >= 1
    assert espias[-1]["logo"] == logo


def test_comprobante_sin_logo_usa_predeterminado(monkeypatch):
    espias: list = []

    def emisor_espia(*args, **kwargs):
        espias.append(kwargs)
        return Emisor(*args, **kwargs)

    monkeypatch.setattr(docs_cobros, "Emisor", emisor_espia)
    datos = docs_cobros.pdf_comprobante(_detalle_cobro(), ("INJOE SA", "1790000000001", "AV. PRUEBA 123", None))
    assert datos.startswith(b"%PDF")
    assert espias[-1]["logo"] == modulo_logo.logo_o_predeterminado(None)
