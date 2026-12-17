"""Verifica que el PDF de factura no sobrepone textos ni se sale del margen.

Genera un PDF y lo parsea con `pdftotext -bbox-layout` (cajas de cada palabra en puntos).
"""

import re
import subprocess
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.modules.facturacion.domain.entities import EstadoFactura, Factura, TipoReceptor
from app.modules.facturacion.infrastructure import pdf_email
from app.modules.facturacion.infrastructure.pdf_email import generar_pdf_factura
from app.shared.infrastructure.pdf.documento import MARGEN

PDFTOTEXT = Path("/opt/homebrew/bin/pdftotext")
ANCHO_PAGINA = 595.28
ALTO_MINIMO_TEXTO = 30  # las palabras más altas son la marca de agua diagonal
PATRON_PALABRA = re.compile(r'<word xMin="([\d.-]+)" yMin="([\d.-]+)" xMax="([\d.-]+)" yMax="([\d.-]+)">')


def _palabras_por_pagina(pdf_bytes: bytes, tmp_path: Path) -> list[list[tuple[float, float, float, float]]]:
    ruta_pdf = tmp_path / "factura.pdf"
    ruta_html = tmp_path / "factura.html"
    ruta_pdf.write_bytes(pdf_bytes)
    subprocess.run([str(PDFTOTEXT), "-bbox-layout", str(ruta_pdf), str(ruta_html)], check=True)
    texto = ruta_html.read_text(encoding="utf-8")
    paginas = []
    for bloque in texto.split("<page ")[1:]:
        cajas = []
        for x_min, y_min, x_max, y_max in PATRON_PALABRA.findall(bloque):
            caja = (float(x_min), float(y_min), float(x_max), float(y_max))
            if caja[3] - caja[1] > ALTO_MINIMO_TEXTO:
                continue
            cajas.append(caja)
        paginas.append(cajas)
    return paginas


def _verificar_plantilla(pdf_bytes: bytes, tmp_path: Path) -> None:
    paginas = _palabras_por_pagina(pdf_bytes, tmp_path)
    assert paginas, "pdftotext no devolvió páginas"

    limite_izq = MARGEN - 0.5
    limite_der = ANCHO_PAGINA - MARGEN + 0.5
    for numero, cajas in enumerate(paginas, start=1):
        assert cajas, f"página {numero} sin palabras"
        for x_min, _, x_max, _ in cajas:
            assert x_min >= limite_izq, f"página {numero}: palabra fuera del margen izquierdo: x_min={x_min:.2f}"
            assert x_max <= limite_der, f"página {numero}: palabra fuera del margen derecho: x_max={x_max:.2f}"

        for i, (ax0, ay0, ax1, ay1) in enumerate(cajas):
            for bx0, by0, bx1, by1 in cajas[i + 1:]:
                ancho = min(ax1, bx1) - max(ax0, bx0)
                alto = min(ay1, by1) - max(ay0, by0)
                if ancho > 0 and alto > 0:
                    assert ancho * alto <= 1.0, (
                        f"página {numero}: textos superpuestos: {(ax0, ay0, ax1, ay1)} y {(bx0, by0, bx1, by1)}"
                    )


@pytest.fixture
def requiere_pdftotext():
    if not PDFTOTEXT.exists():
        pytest.skip("pdftotext no instalado en /opt/homebrew/bin")


def _item(i: int, descripcion: str) -> SimpleNamespace:
    return SimpleNamespace(
        codigo=f"PROD-{i:04d}-CODIGO-EXTENSO-PARA-PRUEBA",
        descripcion=descripcion,
        cantidad=Decimal("3"),
        precio_unitario=Decimal("1234.56"),
        descuento_porcentaje=Decimal("10"),
        tipo_impuesto="15",
        total=Decimal("3333.33"),
    )


def _factura(*, cliente: dict, items: list, forma_nombre: str, total: Decimal, notas=None, terminos=None) -> Factura:
    clave = "1" * 49
    return Factura(
        id=1,
        empresa_id=1,
        punto_emision_id=1,
        usuario_id=1,
        numero="001-001-000000123",
        tipo_receptor=TipoReceptor.CLIENTE,
        estado=EstadoFactura.AUTORIZADA,
        fecha_emision=date(2026, 12, 16),
        fecha_autorizacion=datetime(2026, 12, 16, 10, 0, 0),
        clave_acceso=clave,
        numero_autorizacion=clave,
        subtotal_15=total,
        iva_15=total * Decimal("0.15"),
        total=total,
        notas=notas,
        terminos=terminos,
        cliente_nombres=cliente["nombres"],
        cliente_identificacion=cliente["identificacion"],
        cliente_correo=cliente["correo"],
        cliente_direccion=cliente["direccion"],
        cliente_telefono=cliente["telefono"],
        forma_pago_sri_codigo="20",
        forma_pago_nombre=forma_nombre,
        items=items,
    )


def _factura_larga(**extra) -> Factura:
    return _factura(
        cliente={
            "nombres": ("CLIENTE DE PRUEBA CON NOMBRE MUY LARGO Y APELLIDOS EXTENSOS " * 5)[:100],
            "identificacion": "1790000000001",
            "correo": ("correo.muy.largo.de.prueba" * 4)[:80],
            "direccion": ("AVENIDA DE LOS SHYRIS Y CALLE DE LAS ORQUIDEAS " * 10)[:200],
            "telefono": "022345678 EXTENSION 1234567 CELULAR 0991234567 " * 2,
        },
        items=[
            _item(i, "CONCEPTO DE SERVICIO CON DESCRIPCIÓN EXTENSA DE PRUEBA " * 4)
            for i in range(1, 26)
        ],
        forma_nombre="TRANSFERENCIA BANCARIA CON MUCHAS REFERENCIAS Y DETALLE LARGO " * 2,
        total=Decimal("1234567.89"),
        **extra,
    )


def _factura_corta() -> Factura:
    return _factura(
        cliente={
            "nombres": "Acme S.A.",
            "identificacion": "1790000000001",
            "correo": "a@a.com",
            "direccion": "Calle 1",
            "telefono": "022222222",
        },
        items=[_item(1, "Servicio")],
        forma_nombre="Efectivo",
        total=Decimal("10.00"),
    )


def _empresa_larga() -> SimpleNamespace:
    return SimpleNamespace(
        nombre=("RAZON SOCIAL DEL EMISOR EXTREMADAMENTE LARGA " * 3)[:100],
        ruc="1790000000001",
        direccion=("CALLE PRINCIPAL Y AVENIDA SECUNDARIA NUMERO 123 " * 10)[:200],
        telefono="022345678 EXTENSION 1234567 " * 2,
        correo=("contacto.empresa.de.prueba" * 3)[:80],
        ruta_logo=None,
        entorno_sri=None,
    )


def _empresa_corta() -> SimpleNamespace:
    return SimpleNamespace(
        nombre="Injoe Demo SA",
        ruc="1790000000001",
        direccion="Av. Principal 1",
        telefono="022345678",
        correo="demo@demo.com",
        ruta_logo=None,
        entorno_sri=None,
    )


def test_factura_con_textos_largos_no_se_superpone_ni_sale_del_margen(tmp_path, requiere_pdftotext, monkeypatch):
    # Etiqueta larga y valor de 240 caracteres en información adicional.
    monkeypatch.setattr(
        pdf_email,
        "filas_info_adicional",
        lambda *_args, **_kwargs: [("ETIQUETA DE INFORMACIÓN ADICIONAL MUY LARGA PARA PRUEBA", "TEXTO " * 40)],
    )
    punto = SimpleNamespace(direccion=("SUCURSAL CENTRO COMERCIAL PLAZA NORTE LOCAL 45 " * 10)[:200])
    pdf = generar_pdf_factura(_factura_larga(), _empresa_larga(), punto)
    _verificar_plantilla(pdf, tmp_path)
    assert len(_palabras_por_pagina(pdf, tmp_path)) >= 2, "el caso largo debe paginar"


def test_factura_con_notas_y_terminos_largos_no_se_superpone_ni_sale_del_margen(tmp_path, requiere_pdftotext):
    factura = _factura_larga(notas=("NOTA DE PRUEBA DEL COMPROBANTE " * 20)[:240],
                             terminos=("TERMINOS Y CONDICIONES DE PRUEBA " * 10)[:240])
    punto = SimpleNamespace(direccion="Av. Principal 1")
    _verificar_plantilla(generar_pdf_factura(factura, _empresa_larga(), punto), tmp_path)


def test_factura_con_textos_cortos_no_se_superpone_ni_sale_del_margen(tmp_path, requiere_pdftotext):
    punto = SimpleNamespace(direccion=None)
    _verificar_plantilla(generar_pdf_factura(_factura_corta(), _empresa_corta(), punto), tmp_path)
