"""Columnas y resumen de filtros del listado de clientes exportado (xlsx/pdf)."""

from __future__ import annotations

from collections.abc import Sequence

from app.modules.clientes.domain.entities import TipoCliente
from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro

COLUMNAS_CLIENTES = [
    ColumnaExportacion("identificacion", "IDENTIFICACIÓN"),
    ColumnaExportacion("tipo_cliente", "TIPO DE CLIENTE"),
    ColumnaExportacion("nombres", "NOMBRES"),
    ColumnaExportacion("razon_social", "RAZÓN SOCIAL"),
    ColumnaExportacion("correo", "CORREO"),
    ColumnaExportacion("telefono", "TELÉFONO"),
    ColumnaExportacion("direccion", "DIRECCIÓN"),
    ColumnaExportacion("provincia", "PROVINCIA"),
    ColumnaExportacion("canton", "CANTÓN"),
    ColumnaExportacion("parroquia", "PARROQUIA"),
    ColumnaExportacion("activo", "ACTIVO"),
    ColumnaExportacion("creado_en", "FECHA DE REGISTRO"),
]


def resumen_filtros(
    search: str | None,
    tipo_cliente: TipoCliente | None,
    activo: bool | None,
    condiciones: Sequence[CondicionFiltro],
) -> str | None:
    partes: list[str] = []
    if search:
        partes.append(f"BÚSQUEDA: {search}")
    if tipo_cliente:
        partes.append(f"TIPO DE CLIENTE: {tipo_cliente.value}")
    if activo is not None:
        partes.append(f"ACTIVO: {'SÍ' if activo else 'NO'}")
    partes.extend(f"{condicion.field} {condicion.op} {condicion.value}" for condicion in condiciones)
    return " · ".join(partes) or None
