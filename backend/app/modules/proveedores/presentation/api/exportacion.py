"""Columnas y resumen de filtros del listado de proveedores exportado (xlsx/pdf)."""

from __future__ import annotations

from collections.abc import Sequence

from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro

COLUMNAS_PROVEEDORES = [
    ColumnaExportacion("identificacion", "IDENTIFICACIÓN"),
    ColumnaExportacion("nombres", "NOMBRES"),
    ColumnaExportacion("tipo_persona", "TIPO DE PERSONA"),
    ColumnaExportacion("razon_social", "RAZÓN SOCIAL"),
    ColumnaExportacion("correo", "CORREO"),
    ColumnaExportacion("telefono", "TELÉFONO"),
    ColumnaExportacion("direccion", "DIRECCIÓN"),
    ColumnaExportacion("provincia", "PROVINCIA"),
    ColumnaExportacion("canton", "CANTÓN"),
    ColumnaExportacion("parroquia", "PARROQUIA"),
    ColumnaExportacion("retenciones", "RETENCIONES"),
    ColumnaExportacion("grupo", "GRUPO"),
    ColumnaExportacion("activo", "ACTIVO"),
    ColumnaExportacion("creado_en", "FECHA DE REGISTRO"),
]


def resumen_filtros(
    search: str | None,
    activo: bool | None,
    condiciones: Sequence[CondicionFiltro],
) -> str | None:
    partes: list[str] = []
    if search:
        partes.append(f"BÚSQUEDA: {search}")
    if activo is not None:
        partes.append(f"ACTIVO: {'SÍ' if activo else 'NO'}")
    partes.extend(f"{condicion.field} {condicion.op} {condicion.value}" for condicion in condiciones)
    return " · ".join(partes) or None
