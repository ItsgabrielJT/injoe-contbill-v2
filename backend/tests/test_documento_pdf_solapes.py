"""Verifica que la plantilla de documentos no sobrepone textos ni se sale del margen.

Genera un PDF y lo parsea con `pdftotext -bbox-layout` (cajas de cada palabra en puntos).
"""

import re
from datetime import datetime
from pathlib import Path
import subprocess

import pytest

from app.shared.infrastructure.pdf.documento import (
    LEYENDA_INTERNO,
    Anulacion,
    Caja,
    Columna,
    Documento,
    Emisor,
    MARGEN,
    Tabla,
    Tercero,
    Total,
    generar_pdf_documento,
)

PDFTOTEXT = Path("/opt/homebrew/bin/pdftotext")
ANCHO_PAGINA = 595.28
ALTO_MINIMO_TEXTO = 30  # las palabras más altas son la marca ANULADO diagonal
PATRON_PALABRA = re.compile(r'<word xMin="([\d.-]+)" yMin="([\d.-]+)" xMax="([\d.-]+)" yMax="([\d.-]+)">')


def _palabras_por_pagina(pdf_bytes: bytes, tmp_path: Path) -> list[list[tuple[float, float, float, float]]]:
    ruta_pdf = tmp_path / "documento.pdf"
    ruta_html = tmp_path / "documento.html"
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


def _documento_largo() -> Documento:
    return Documento(
        emisor=Emisor(
            nombre=("RAZON SOCIAL DEL EMISOR " * 10)[:100],
            ruc="1790000000001",
            direccion_matriz=("CALLE PRINCIPAL Y AVENIDA SECUNDARIA NUMERO 123 " * 10)[:200],
            direccion_sucursal=("SUCURSAL CENTRO COMERCIAL PLAZA NORTE LOCAL 45 " * 10)[:200],
            obligado_contabilidad="SI",
        ),
        caja=Caja(
            titulo="COMPROBANTE DE RETENCIÓN ELECTRÓNICA",
            numero="001-001-000000123",
            campos=[
                ("FECHA Y HORA DE AUTORIZACIÓN", "15/12/2026 15:30:00"),
                ("NÚMERO DE AUTORIZACIÓN", "1" * 49),
                ("AMBIENTE", "PRUEBAS (1)"),
                ("EMISIÓN", "NORMAL (1)"),
                ("TIPO DE COMPROBANTE", "RETENCIÓN"),
                ("MONEDA", "DÓLAR"),
            ],
            clave_acceso="1" * 49,
        ),
        tercero=Tercero(
            nombre=("CLIENTE DE PRUEBA CON NOMBRE MUY LARGO " * 5)[:100],
            identificacion="1790000000001",
            fecha="16/12/2026",
            direccion=("AVENIDA DE LOS SHYRIS Y CALLE DE LAS ORQUIDEAS " * 10)[:200],
            telefono="022345678",
            correo=("correo.muy.largo.de.prueba" * 4)[:80],
        ),
        tablas=[
            Tabla(
                titulo="Detalle de la retención",
                columnas=[
                    Columna("codigo", "Código", 22),
                    Columna("descripcion", "Descripción", 60),
                    Columna("total", "Total", 24, alineacion="derecha"),
                ],
                filas=[
                    {
                        "codigo": f"COD-{i:03d}",
                        "descripcion": "CONCEPTO DE RETENCIÓN CON DESCRIPCIÓN EXTENSA " * 3,
                        "total": f"$ {i * 1111.11:,.2f}",
                    }
                    for i in range(1, 25)
                ],
            )
        ],
        totales=[
            Total("TOTAL DE RETENCIÓN EN EL PERIODO FISCAL ACTUAL CON DESCUENTOS", "$1,234,567.89", destacado=True),
            Total("SUBTOTAL", "$1,000,000.00"),
        ],
        pago_lineas=[("TRANSFERENCIA BANCARIA BANCO PICHINCHA", "$1,234,567.89 · TRF-80-3EA44C93-REFERENCIA-LARGA")],
        informacion_adicional=[("DESCRIPCIÓN DEL COBRO REALIZADO", "TEXTO " * 40)],
        anulacion=Anulacion(
            motivo="ANULACIÓN POR ERROR EN EL MONTO DEL COBRO Y EN LA FORMA DE PAGO REGISTRADA " * 2,
            usuario="ADMINISTRADOR DEL SISTEMA DE PRUEBA",
            fecha=datetime(2026, 12, 16, 10, 0),
        ),
        leyenda=LEYENDA_INTERNO,
        pie="Documento de prueba",
    )


def _documento_corto() -> Documento:
    return Documento(
        emisor=Emisor(nombre="Injoe Demo SA", ruc="1790000000001", direccion_matriz="Av. Principal 1",
                      obligado_contabilidad="SI"),
        caja=Caja(
            titulo="factura",
            numero="001-001-000000001",
            campos=[("Ambiente:", "PRUEBAS")],
            clave_acceso="1" * 49,
        ),
        tercero=Tercero(nombre="Acme S.A.", identificacion="1790000000001", fecha="16/12/2026",
                        direccion="Calle 1", correo="a@a.com"),
        tablas=[
            Tabla(
                titulo="Detalle",
                columnas=[Columna("descripcion", "Descripción", 60), Columna("total", "Total", 24, "derecha")],
                filas=[{"descripcion": "Servicio", "total": "10.00"}],
            )
        ],
        totales=[Total("Total", "10.00", destacado=True)],
        pago_lineas=[("Efectivo", "10.00")],
        informacion_adicional=[("Observación", "Sin novedades")],
        pie="Pie",
    )


@pytest.fixture
def requiere_pdftotext():
    if not PDFTOTEXT.exists():
        pytest.skip("pdftotext no instalado en /opt/homebrew/bin")


def test_documento_con_textos_largos_no_se_superpone_ni_sale_del_margen(tmp_path, requiere_pdftotext):
    _verificar_plantilla(generar_pdf_documento(_documento_largo()), tmp_path)


def test_documento_con_textos_cortos_no_se_superpone_ni_sale_del_margen(tmp_path, requiere_pdftotext):
    _verificar_plantilla(generar_pdf_documento(_documento_corto()), tmp_path)
