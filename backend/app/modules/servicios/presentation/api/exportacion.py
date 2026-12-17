"""Columnas y resumen de filtros del listado de servicios exportado (xlsx/pdf)."""

from __future__ import annotations

from collections.abc import Sequence

from app.modules.servicios.domain.entities import CategoriaServicio
from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro

COLUMNAS_SERVICIOS = [
    ColumnaExportacion("codigo", "CÓDIGO"),
    ColumnaExportacion("nombre", "NOMBRE"),
    ColumnaExportacion("descripcion", "DESCRIPCIÓN"),
    ColumnaExportacion("categoria", "CATEGORÍA"),
    ColumnaExportacion("tipo_impuesto", "TIPO DE IMPUESTO"),
    ColumnaExportacion("precio_venta", "PRECIO DE VENTA", numerica=True, moneda=True),
    ColumnaExportacion("aplica_iva", "APLICA IVA"),
    ColumnaExportacion("peso", "PESO", numerica=True),
    ColumnaExportacion("activo", "ACTIVO"),
    ColumnaExportacion("creado_en", "FECHA DE REGISTRO"),
]


def resumen_filtros(
    search: str | None,
    categoria: CategoriaServicio | None,
    activo: bool | None,
    condiciones: Sequence[CondicionFiltro],
) -> str | None:
    partes: list[str] = []
    if search:
        partes.append(f"BÚSQUEDA: {search}")
    if categoria:
        partes.append(f"CATEGORÍA: {categoria.value}")
    if activo is not None:
        partes.append(f"ACTIVO: {'SÍ' if activo else 'NO'}")
    partes.extend(f"{condicion.field} {condicion.op} {condicion.value}" for condicion in condiciones)
    return " · ".join(partes) or None
