"""Lista blanca de filtros y orden de facturas: expresiones SQL reales, nunca texto del cliente."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import Date, cast, func, select

from app.modules.clientes.infrastructure.persistence.models import ClienteModel
from app.modules.facturacion.domain.entities import EstadoFactura, TipoReceptor
from app.modules.facturacion.domain.exceptions import FiltroAvanzadoInvalido
from app.modules.facturacion.infrastructure.persistence.models import FacturaModel
from app.shared.application.paginacion import parsear_orden
from app.shared.infrastructure.filtros.constructor import construir_condiciones
from app.shared.infrastructure.filtros.errores import ErrorFiltroAvanzado
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro
from app.shared.infrastructure.filtros.lista_blanca import CampoFiltro, construir_lista_blanca


def _subtotal() -> Any:
    modelo = FacturaModel
    return (
        func.coalesce(modelo.subtotal_15, 0)
        + func.coalesce(modelo.subtotal_5, 0)
        + func.coalesce(modelo.subtotal_0, 0)
        + func.coalesce(modelo.subtotal_objeto, 0)
        + func.coalesce(modelo.subtotal_exento, 0)
    )


def _subconsulta_cliente(columna: Any) -> Any:
    return select(columna).where(ClienteModel.id == FacturaModel.cliente_id).scalar_subquery()


def lista_blanca() -> dict[str, CampoFiltro]:
    modelo = FacturaModel
    return construir_lista_blanca(
        CampoFiltro("numero", modelo.numero, "text"),
        CampoFiltro("clave_acceso", modelo.clave_acceso, "text"),
        CampoFiltro("estado", modelo.estado, "enum", tuple(e.value for e in EstadoFactura)),
        CampoFiltro("tipo_receptor", modelo.tipo_receptor, "enum", tuple(t.value for t in TipoReceptor)),
        CampoFiltro("cliente", _subconsulta_cliente(ClienteModel.nombres), "text"),
        CampoFiltro("identificacion", _subconsulta_cliente(ClienteModel.identificacion), "text"),
        CampoFiltro("fecha_emision", modelo.fecha_emision, "date"),
        CampoFiltro("fecha_vencimiento", modelo.fecha_vencimiento, "date"),
        CampoFiltro("subtotal", _subtotal(), "number"),
        CampoFiltro("iva", func.coalesce(modelo.iva_15, 0) + func.coalesce(modelo.iva_5, 0), "number"),
        CampoFiltro("total", modelo.total, "number"),
        CampoFiltro("creado_en", cast(modelo.creado_en, Date), "date"),
    )


def condiciones_sql(condiciones: Sequence[CondicionFiltro]) -> list[Any]:
    if not condiciones:
        return []
    try:
        return construir_condiciones(list(condiciones), lista_blanca())
    except ErrorFiltroAvanzado as exc:
        raise FiltroAvanzadoInvalido(str(exc)) from exc


def orden_sql(orden: str | None) -> list[Any]:
    """Sin orden válido: el listado de siempre (más recientes primero)."""
    lista = lista_blanca()
    if not orden or orden.lstrip("-") not in lista:
        return [FacturaModel.creado_en.desc()]
    criterio = parsear_orden(orden, set(lista), "creado_en")
    campo = lista[criterio.campo]
    expresion = func.lower(campo.expresion) if campo.tipo == "text" else campo.expresion
    return [expresion.desc() if criterio.descendente else expresion.asc(), FacturaModel.id.desc()]
