from decimal import Decimal

import pytest
from reportlab.pdfbase.pdfmetrics import stringWidth

from app.shared.domain.dinero import formatear
from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion
from app.shared.infrastructure.exportacion.pdf_listado import (
    FUENTE,
    FUENTE_NEGRITA,
    TAMANO_CELDA,
    _anchos,
    _minimos,
)

COLUMNAS_COMPRAS = [
    ColumnaExportacion(clave="identificacion", titulo="Identificación"),
    ColumnaExportacion(clave="num_documento", titulo="Núm. documento"),
    ColumnaExportacion(clave="estado", titulo="Estado"),
    ColumnaExportacion(clave="procesada", titulo="Procesada"),
    ColumnaExportacion(clave="fecha", titulo="Fecha"),
    ColumnaExportacion(clave="proveedor", titulo="Proveedor", ancho_pdf=200),
    ColumnaExportacion(clave="ruc", titulo="RUC"),
    ColumnaExportacion(clave="razon", titulo="Razón social", ancho_pdf=180),
    ColumnaExportacion(clave="subtotal", titulo="Subtotal", numerica=True, moneda=True),
    ColumnaExportacion(clave="iva", titulo="IVA", numerica=True, moneda=True),
    ColumnaExportacion(clave="total", titulo="Total", numerica=True, moneda=True),
    ColumnaExportacion(clave="saldo", titulo="Saldo", numerica=True, moneda=True),
    ColumnaExportacion(clave="tipo", titulo="Tipo"),
    ColumnaExportacion(clave="observacion", titulo="Observación", ancho_pdf=160),
    ColumnaExportacion(clave="usuario", titulo="Usuario"),
    ColumnaExportacion(clave="creado", titulo="Creado"),
]
FILAS_COMPRAS = [
    {
        "identificacion": "IDENTIFICACIÓN",
        "num_documento": "001-001-000000123",
        "estado": "PROCESADA",
        "procesada": "PROCESADA",
        "fecha": "2026-01-02",
        "proveedor": "ACME S.A.",
        "ruc": "1790000000001",
        "razon": "PROVEEDOR DE PRUEBA",
        "subtotal": Decimal("1234.50"),
        "iva": Decimal("148.14"),
        "total": Decimal("1382.64"),
        "saldo": Decimal("0"),
        "tipo": "FACTURA",
        "observacion": "SIN OBSERVACIONES",
        "usuario": "ADMIN",
        "creado": "2026-01-02 10:00",
    },
]
TOTALES_COMPRAS = {"subtotal": Decimal("1234.50"), "total": Decimal("1382.64")}
DISPONIBLE_A3 = 1105.5  # A3 apaisado menos márgenes de 15 mm


def _texto_mostrado(columna: ColumnaExportacion, valor: object) -> str:
    if columna.numerica and valor is not None:
        return formatear(valor, simbolo="$" if columna.moneda else "")
    return str(valor)


def _palabra_mas_larga_mas_padding(textos: list[tuple[str, str]]) -> float:
    return max(stringWidth(palabra, fuente, TAMANO_CELDA) for texto, fuente in textos
               for palabra in texto.split()) + 2 * 6 + 1


def test_anchos_cada_columna_al_menos_palabra_mas_larga_mas_padding():
    anchos = _anchos(COLUMNAS_COMPRAS, DISPONIBLE_A3, FILAS_COMPRAS, TOTALES_COMPRAS)

    assert len(anchos) == len(COLUMNAS_COMPRAS)
    assert abs(sum(anchos) - DISPONIBLE_A3) < 1e-6
    for indice, columna in enumerate(COLUMNAS_COMPRAS):
        textos = [(columna.titulo.upper(), FUENTE_NEGRITA)]
        textos += [(_texto_mostrado(columna, fila[columna.clave]), FUENTE) for fila in FILAS_COMPRAS]
        if columna.clave in TOTALES_COMPRAS:
            textos.append((_texto_mostrado(columna, TOTALES_COMPRAS[columna.clave]), FUENTE_NEGRITA))
        assert anchos[indice] >= _palabra_mas_larga_mas_padding(textos) - 1e-6, columna.titulo


def test_anchos_no_parte_identificacion_ni_numero_de_documento():
    anchos = _anchos(COLUMNAS_COMPRAS, DISPONIBLE_A3, FILAS_COMPRAS, TOTALES_COMPRAS)
    indice_identificacion = 0
    indice_documento = 1
    assert anchos[indice_identificacion] >= stringWidth("IDENTIFICACIÓN", FUENTE_NEGRITA, TAMANO_CELDA) + 13
    assert anchos[indice_documento] >= stringWidth("001-001-000000123", FUENTE, TAMANO_CELDA) + 13


def test_anchos_sobrante_se_reparte_proporcional_a_pesos_sobre_minimos():
    columnas = [
        ColumnaExportacion(clave="a", titulo="A", ancho_pdf=100),
        ColumnaExportacion(clave="b", titulo="B", ancho_pdf=300),
    ]
    anchos = _anchos(columnas, 400)
    minimos = _minimos(columnas, [], None)
    assert abs(sum(anchos) - 400) < 1e-6
    sobrante_a, sobrante_b = anchos[0] - minimos[0], anchos[1] - minimos[1]
    assert abs(sobrante_b / sobrante_a - 3) < 1e-6


def test_anchos_si_no_cabe_el_minimo_aplica_tope_y_conserva_columnas_cortas():
    columnas = [
        ColumnaExportacion(clave="corta", titulo="A", ancho_pdf=100),
        ColumnaExportacion(clave="gigante", titulo="B", ancho_pdf=200),
        ColumnaExportacion(clave="corta2", titulo="C", ancho_pdf=300),
    ]
    disponible = 200.0
    filas = [{"corta": "X", "gigante": "TOKENMUYLARGOSINESPACIOS" * 4, "corta2": "Y"}]
    minimos = _minimos(columnas, filas, None)
    assert sum(minimos) > disponible

    anchos = _anchos(columnas, disponible, filas)

    assert sum(anchos) == pytest.approx(disponible)
    # las columnas cortas conservan su mínimo; solo la columna gigante queda recortada
    assert anchos[0] == pytest.approx(minimos[0])
    assert anchos[2] == pytest.approx(minimos[2])
    assert anchos[1] < minimos[1]
    assert all(ancho >= 0 for ancho in anchos)
