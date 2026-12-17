"""Columnas y resumen de filtros del listado de facturas exportado (xlsx/pdf)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from app.modules.facturacion.domain.entities import EstadoFactura
from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro

COLUMNAS_FACTURAS = [
    ColumnaExportacion("numero", "NÚMERO"),
    ColumnaExportacion("fecha_emision", "FECHA DE EMISIÓN"),
    ColumnaExportacion("estado", "ESTADO"),
    ColumnaExportacion("tipo_receptor", "TIPO DE RECEPTOR"),
    ColumnaExportacion("cliente_identificacion", "IDENTIFICACIÓN"),
    ColumnaExportacion("cliente", "CLIENTE"),
    ColumnaExportacion("forma_pago", "FORMA DE PAGO"),
    ColumnaExportacion("fecha_vencimiento", "FECHA DE VENCIMIENTO"),
    ColumnaExportacion("subtotal", "SUBTOTAL", numerica=True, moneda=True),
    ColumnaExportacion("iva", "IVA", numerica=True, moneda=True),
    ColumnaExportacion("descuento", "DESCUENTO", numerica=True, moneda=True),
    ColumnaExportacion("total", "TOTAL", numerica=True, moneda=True),
    ColumnaExportacion("clave_acceso", "CLAVE DE ACCESO"),
    ColumnaExportacion("numero_autorizacion", "NÚM. AUTORIZACIÓN"),
]


def resumen_filtros(
    search: str | None,
    estado: EstadoFactura | None,
    cliente_id: int | None,
    fecha_desde: date | None,
    fecha_hasta: date | None,
    condiciones: Sequence[CondicionFiltro],
) -> str | None:
    partes: list[str] = []
    if search:
        partes.append(f"BÚSQUEDA: {search}")
    if estado:
        partes.append(f"ESTADO: {estado.value}")
    if cliente_id is not None:
        partes.append(f"CLIENTE ID: {cliente_id}")
    if fecha_desde or fecha_hasta:
        partes.append(f"EMISIÓN: {fecha_desde or ''} A {fecha_hasta or ''}")
    partes.extend(f"{condicion.field} {condicion.op} {condicion.value}" for condicion in condiciones)
    return " · ".join(partes) or None
