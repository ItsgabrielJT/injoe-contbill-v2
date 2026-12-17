"""Lista blanca de filtros y orden de clientes: expresiones SQL reales, nunca texto del cliente."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import Date, String, case, cast, func

from app.modules.clientes.domain.entities import TipoCliente
from app.modules.clientes.domain.exceptions import FiltroAvanzadoInvalido
from app.modules.clientes.infrastructure.persistence.models import ClienteModel
from app.shared.application.paginacion import parsear_orden
from app.shared.infrastructure.filtros.constructor import construir_condiciones
from app.shared.infrastructure.filtros.errores import ErrorFiltroAvanzado
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro
from app.shared.infrastructure.filtros.lista_blanca import CampoFiltro, construir_lista_blanca

ORDEN_DEFECTO = "nombres"
SI_NO = ("SI", "NO")


def lista_blanca() -> dict[str, CampoFiltro]:
    modelo = ClienteModel
    return construir_lista_blanca(
        CampoFiltro("identificacion", modelo.identificacion, "text"),
        CampoFiltro("nombres", modelo.nombres, "text"),
        CampoFiltro("razon_social", modelo.razon_social, "text"),
        CampoFiltro("tipo_cliente", modelo.tipo_cliente, "enum", tuple(t.value for t in TipoCliente)),
        CampoFiltro("provincia", modelo.provincia, "text"),
        CampoFiltro("canton", modelo.canton, "text"),
        CampoFiltro("parroquia", modelo.parroquia, "text"),
        CampoFiltro("correos", cast(modelo.correos, String), "text"),
        CampoFiltro("activo", case((modelo.activo.is_(True), "SI"), else_="NO"), "enum", SI_NO),
        CampoFiltro("creado_en", cast(modelo.creado_en, Date), "date"),
        CampoFiltro("actualizado_en", cast(modelo.actualizado_en, Date), "date"),
    )


def condiciones_sql(condiciones: Sequence[CondicionFiltro]) -> list[Any]:
    if not condiciones:
        return []
    try:
        return construir_condiciones(list(condiciones), lista_blanca())
    except ErrorFiltroAvanzado as exc:
        raise FiltroAvanzadoInvalido(str(exc)) from exc


def orden_sql(orden: str | None) -> list[Any]:
    lista = lista_blanca()
    criterio = parsear_orden(orden, set(lista), ORDEN_DEFECTO)
    expresion = lista[criterio.campo].expresion
    if lista[criterio.campo].tipo == "text":
        expresion = func.lower(expresion)
    return [expresion.desc() if criterio.descendente else expresion.asc(), ClienteModel.id]
