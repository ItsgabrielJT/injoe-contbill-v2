"""Punto único de salida de listados: Excel y PDF pasan por aquí (mismo encabezado, colores y totales)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from app.shared.infrastructure.exportacion.excel import construir_xlsx
from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion, EncabezadoListado
from app.shared.infrastructure.exportacion.pdf_listado import construir_pdf
from app.shared.infrastructure.exportacion.texto import valor_celda

FormatoListado = Literal["xlsx", "pdf"]


def generar_listado(
    formato: FormatoListado,
    encabezado: EncabezadoListado,
    columnas: Sequence[ColumnaExportacion],
    filas: Sequence[dict],
    totales: dict | None = None,
) -> bytes:
    """Genera el listado en `xlsx` o `pdf`.

    - Textos en MAYÚSCULAS, fechas dd/mm/yyyy, montos Decimal como número.
    - `totales`: fila TOTALES al pie con los valores por clave de columna (solo columnas con total).
    """
    if formato not in ("xlsx", "pdf"):
        raise ValueError(f"Formato de exportación no soportado: {formato}")
    columnas_lista = list(columnas)
    filas_normalizadas = [
        {columna.clave: valor_celda(fila.get(columna.clave)) for columna in columnas_lista} for fila in filas
    ]
    totales_normalizados = (
        {clave: valor_celda(valor) for clave, valor in totales.items()} if totales is not None else None
    )
    if formato == "xlsx":
        return construir_xlsx(encabezado, columnas_lista, filas_normalizadas, totales_normalizados)
    return construir_pdf(encabezado, columnas_lista, filas_normalizadas, totales_normalizados)
