import io
from datetime import datetime
from decimal import Decimal

import pytest
from openpyxl import load_workbook
from PIL import Image as PilImage
from pypdf import PdfReader

from app.shared.infrastructure.exportacion.listado import generar_listado
from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion, EncabezadoListado

COLUMNAS = [
    ColumnaExportacion(clave="proveedor", titulo="Proveedor", ancho=30),
    ColumnaExportacion(clave="total", titulo="Total", numerica=True, moneda=True, ancho_pdf=120),
    ColumnaExportacion(clave="saldo", titulo="Saldo", numerica=True, moneda=True),
]
FILAS = [
    {"proveedor": "acme s.a.", "total": Decimal("1234.5"), "saldo": Decimal("1000")},
    {"proveedor": "=HYPERLINK(\"http://x\")", "total": Decimal("10"), "saldo": Decimal("0")},
    {"proveedor": "+CMD", "total": Decimal("5"), "saldo": Decimal("-3.10")},
    {"proveedor": "@SUM(A1)", "total": Decimal("2"), "saldo": Decimal("0")},
    {"proveedor": "\tTAB", "total": Decimal("3"), "saldo": Decimal("0")},
]
TOTALES = {"total": Decimal("1254.50"), "saldo": Decimal("996.90")}
ENCABEZADO = EncabezadoListado(
    titulo="Cuentas por pagar",
    empresa="Injoe Demo",
    ruc="1790000000001",
    usuario="admin",
    filtros="Estado: pendiente",
    generado_en=datetime(2026, 12, 16, 10, 30),
)


def _logo_png():
    buffer = io.BytesIO()
    PilImage.new("RGB", (40, 20), (41, 160, 245)).save(buffer, format="PNG")
    return buffer.getvalue()


def _hoja_excel(datos):
    libro = load_workbook(io.BytesIO(datos))
    return libro.active


def _fila_de(hoja, texto):
    for fila in hoja.iter_rows():
        for celda in fila:
            if celda.value == texto:
                return celda.row
    raise AssertionError(f"No se encontró {texto!r}")


def test_excel_encabezados_en_mayusculas_y_fecha_guayaquil():
    hoja = _hoja_excel(generar_listado("xlsx", ENCABEZADO, COLUMNAS, FILAS, TOTALES))
    fila_titulos = _fila_de(hoja, "PROVEEDOR")
    assert [hoja.cell(row=fila_titulos, column=c).value for c in (1, 2, 3)] == ["PROVEEDOR", "TOTAL", "SALDO"]
    textos = [str(c.value) for fila in hoja.iter_rows() for c in fila if c.value is not None]
    assert "CUENTAS POR PAGAR" in textos
    assert any("GENERADO: 16/12/2026 10:30" in t for t in textos)


def test_excel_montos_son_numeros_con_formato_y_hay_fila_totales():
    hoja = _hoja_excel(generar_listado("xlsx", ENCABEZADO, COLUMNAS, FILAS, TOTALES))
    fila_titulos = _fila_de(hoja, "PROVEEDOR")
    primera = hoja.cell(row=fila_titulos + 1, column=2)
    assert primera.value == 1234.5
    assert primera.number_format == "#,##0.00"
    fila_total = _fila_de(hoja, "TOTALES")
    assert hoja.cell(row=fila_total, column=2).value == 1254.5
    assert hoja.cell(row=fila_total, column=3).value == 996.9
    assert hoja.cell(row=fila_total, column=2).number_format == "#,##0.00"


def test_excel_neutraliza_formulas_y_prefijos_de_texto():
    hoja = _hoja_excel(generar_listado("xlsx", ENCABEZADO, COLUMNAS, FILAS, TOTALES))
    fila_titulos = _fila_de(hoja, "PROVEEDOR")
    valores = [hoja.cell(row=fila_titulos + i, column=1).value for i in range(1, len(FILAS) + 1)]
    assert "'=HYPERLINK(\"HTTP://X\")" in valores or "'=HYPERLINK(\"http://x\")" in valores
    assert "'+CMD" in valores
    assert "'@SUM(A1)" in valores
    assert "'\tTAB" in valores
    for fila in hoja.iter_rows():
        for celda in fila:
            if isinstance(celda.value, str) and celda.value.startswith("="):
                pytest.fail(f"Quedó una fórmula viva en {celda.coordinate}")


def test_excel_con_logo_no_rompe_la_tabla():
    encabezado = EncabezadoListado(
        titulo="Listado", empresa="Demo", ruc=None, logo=_logo_png(), generado_en=datetime(2026, 1, 2, 3, 4)
    )
    hoja = _hoja_excel(generar_listado("xlsx", encabezado, COLUMNAS, FILAS))
    assert _fila_de(hoja, "PROVEEDOR") > 4
    assert len(hoja._images) == 1


def test_pdf_listado_se_genera_con_totales_y_paginado():
    datos = generar_listado("pdf", ENCABEZADO, COLUMNAS, FILAS, TOTALES)
    assert datos.startswith(b"%PDF")
    texto = "".join(pagina.extract_text() for pagina in PdfReader(io.BytesIO(datos)).pages)
    assert "TOTALES" in texto
    assert "1,234.50" in texto
    assert "PÁGINA 1 DE 1" in texto


def test_pdf_listado_muchas_filas_pagina_y_logo():
    filas = [{"proveedor": f"PROVEEDOR {i}", "total": Decimal(i), "saldo": Decimal("1")} for i in range(160)]
    datos = generar_listado("pdf", ENCABEZADO.__class__(**{**ENCABEZADO.__dict__, "logo": _logo_png()}),
                            COLUMNAS, filas, {"total": Decimal("12720")})
    lector = PdfReader(io.BytesIO(datos))
    assert len(lector.pages) > 1
    assert "PÁGINA 2 DE" in lector.pages[1].extract_text() or "PÁGINA 2 DE" in "".join(
        p.extract_text() for p in lector.pages)


def test_formato_desconocido_se_rechaza():
    with pytest.raises(ValueError):
        generar_listado("csv", ENCABEZADO, COLUMNAS, FILAS)
