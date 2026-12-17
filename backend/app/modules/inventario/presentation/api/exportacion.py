"""Columnas y resumen de filtros del listado de productos exportado (xlsx/pdf)."""

from __future__ import annotations

from collections.abc import Sequence

from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro

COLUMNAS_PRODUCTOS = [
    ColumnaExportacion("codigo", "CÓDIGO"),
    ColumnaExportacion("codigo_barras", "CÓDIGO DE BARRAS"),
    ColumnaExportacion("nombre", "NOMBRE"),
    ColumnaExportacion("descripcion", "DESCRIPCIÓN"),
    ColumnaExportacion("categoria", "CATEGORÍA"),
    ColumnaExportacion("precio_venta", "PRECIO DE VENTA", numerica=True, moneda=True),
    ColumnaExportacion("tipo_impuesto", "TIPO DE IMPUESTO"),
    ColumnaExportacion("aplica_iva", "APLICA IVA"),
    ColumnaExportacion("aplica_inventario", "APLICA INVENTARIO"),
    ColumnaExportacion("stock_minimo", "STOCK MÍNIMO", numerica=True),
    ColumnaExportacion("stock_total", "STOCK TOTAL", numerica=True),
    ColumnaExportacion("unidad_medida", "UNIDAD DE MEDIDA"),
    ColumnaExportacion("peso", "PESO", numerica=True),
    ColumnaExportacion("activo", "ACTIVO"),
    ColumnaExportacion("creado_en", "FECHA DE REGISTRO"),
]


def resumen_filtros(
    search: str | None,
    categoria_id: int | None,
    activo: bool | None,
    aplica_inventario: bool | None,
    condiciones: Sequence[CondicionFiltro],
) -> str | None:
    partes: list[str] = []
    if search:
        partes.append(f"BÚSQUEDA: {search}")
    if categoria_id is not None:
        partes.append(f"CATEGORÍA ID: {categoria_id}")
    if activo is not None:
        partes.append(f"ACTIVO: {'SÍ' if activo else 'NO'}")
    if aplica_inventario is not None:
        partes.append(f"APLICA INVENTARIO: {'SÍ' if aplica_inventario else 'NO'}")
    partes.extend(f"{condicion.field} {condicion.op} {condicion.value}" for condicion in condiciones)
    return " · ".join(partes) or None
