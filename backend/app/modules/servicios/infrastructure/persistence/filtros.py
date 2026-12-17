"""Lista blanca de filtros y orden de servicios: expresiones SQL reales, nunca texto del cliente."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import Date, case, cast, func

from app.modules.servicios.domain.entities import CategoriaServicio, TipoImpuesto
from app.modules.servicios.domain.exceptions import FiltroAvanzadoInvalido
from app.modules.servicios.infrastructure.persistence.models import ServicioModel
from app.shared.application.paginacion import parsear_orden
from app.shared.infrastructure.filtros.constructor import construir_condiciones
from app.shared.infrastructure.filtros.errores import ErrorFiltroAvanzado
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro
from app.shared.infrastructure.filtros.lista_blanca import CampoFiltro, construir_lista_blanca

ORDEN_DEFECTO = "nombre"
SI_NO = ("SI", "NO")


def lista_blanca() -> dict[str, CampoFiltro]:
    modelo = ServicioModel
    return construir_lista_blanca(
        CampoFiltro("codigo", modelo.codigo, "text"),
        CampoFiltro("nombre", modelo.nombre, "text"),
        CampoFiltro("descripcion", modelo.descripcion, "text"),
        CampoFiltro("categoria", modelo.categoria, "enum", tuple(c.value for c in CategoriaServicio)),
        CampoFiltro("tipo_impuesto", modelo.tipo_impuesto, "enum", tuple(t.value for t in TipoImpuesto)),
        CampoFiltro("precio_venta", modelo.precio_venta, "number"),
        CampoFiltro("peso", modelo.peso, "number"),
        CampoFiltro("aplica_iva", case((modelo.aplica_iva.is_(True), "SI"), else_="NO"), "enum", SI_NO),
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
    campo = lista[criterio.campo]
    expresion = func.lower(campo.expresion) if campo.tipo == "text" else campo.expresion
    return [expresion.desc() if criterio.descendente else expresion.asc(), ServicioModel.id]
