"""Lista blanca de filtros y orden de productos y movimientos de inventario: expresiones SQL reales, nunca texto del cliente."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import Date, case, cast, func, select

from app.modules.identidad.infrastructure.persistence.models import UsuarioModel
from app.modules.inventario.domain.entities import TipoImpuesto, TipoMovimiento
from app.modules.inventario.domain.exceptions import FiltroAvanzadoInvalido
from app.modules.inventario.infrastructure.persistence.models import (
    BodegaModel,
    CategoriaProductoModel,
    ExistenciaModel,
    MovimientoInventarioModel,
    ProductoModel,
)
from app.shared.application.paginacion import parsear_orden
from app.shared.infrastructure.filtros.constructor import construir_condiciones
from app.shared.infrastructure.filtros.errores import ErrorFiltroAvanzado
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro
from app.shared.infrastructure.filtros.lista_blanca import CampoFiltro, construir_lista_blanca

SI_NO = ("SI", "NO")


def _si_no(expresion: Any) -> Any:
    return case((expresion.is_(True), "SI"), else_="NO")


def _stock_producto() -> Any:
    """Existencias sumadas de todas las bodegas del producto (correlacionada)."""
    return (
        select(func.coalesce(func.sum(ExistenciaModel.cantidad), 0))
        .where(ExistenciaModel.producto_id == ProductoModel.id)
        .scalar_subquery()
    )


def productos_lista_blanca() -> dict[str, CampoFiltro]:
    modelo = ProductoModel
    return construir_lista_blanca(
        CampoFiltro("codigo", modelo.codigo, "text"),
        CampoFiltro("codigo_barras", modelo.codigo_barras, "text"),
        CampoFiltro("nombre", modelo.nombre, "text"),
        CampoFiltro("descripcion", modelo.descripcion, "text"),
        CampoFiltro(
            "categoria",
            select(CategoriaProductoModel.nombre).where(CategoriaProductoModel.id == modelo.categoria_id).scalar_subquery(),
            "text",
        ),
        CampoFiltro("precio_venta", modelo.precio_venta, "number"),
        CampoFiltro("stock_total", _stock_producto(), "number"),
        CampoFiltro("stock_minimo", modelo.stock_minimo, "number"),
        CampoFiltro("unidad_medida", modelo.unidad_medida, "text"),
        CampoFiltro("peso", modelo.peso, "number"),
        CampoFiltro("tipo_impuesto", modelo.tipo_impuesto, "enum", tuple(t.value for t in TipoImpuesto)),
        CampoFiltro("aplica_iva", _si_no(modelo.aplica_iva), "enum", SI_NO),
        CampoFiltro("aplica_inventario", _si_no(modelo.aplica_inventario), "enum", SI_NO),
        CampoFiltro("activo", _si_no(modelo.activo), "enum", SI_NO),
        CampoFiltro("creado_en", cast(modelo.creado_en, Date), "date"),
        CampoFiltro("actualizado_en", cast(modelo.actualizado_en, Date), "date"),
    )


def movimientos_lista_blanca() -> dict[str, CampoFiltro]:
    modelo = MovimientoInventarioModel
    return construir_lista_blanca(
        CampoFiltro("codigo", modelo.codigo, "text"),
        CampoFiltro("tipo", modelo.tipo, "enum", tuple(t.value for t in TipoMovimiento)),
        CampoFiltro(
            "bodega",
            select(BodegaModel.nombre).where(BodegaModel.id == modelo.bodega_id).scalar_subquery(),
            "text",
        ),
        CampoFiltro("origen_tipo", modelo.origen_tipo, "text"),
        CampoFiltro("origen_numero", modelo.origen_numero, "text"),
        CampoFiltro("origen_fecha", modelo.origen_fecha, "date"),
        CampoFiltro("tercero_nombre", modelo.tercero_nombre, "text"),
        CampoFiltro("tercero_identificacion", modelo.tercero_identificacion, "text"),
        CampoFiltro(
            "usuario_nombre",
            select(UsuarioModel.nombre_completo).where(UsuarioModel.id == modelo.usuario_id).scalar_subquery(),
            "text",
        ),
        CampoFiltro("motivo", modelo.motivo, "text"),
        CampoFiltro("creado_en", cast(modelo.creado_en, Date), "date"),
    )


def _condiciones(lista: dict[str, CampoFiltro], condiciones: Sequence[CondicionFiltro]) -> list[Any]:
    if not condiciones:
        return []
    try:
        return construir_condiciones(list(condiciones), lista)
    except ErrorFiltroAvanzado as exc:
        raise FiltroAvanzadoInvalido(str(exc)) from exc


def productos_condiciones_sql(condiciones: Sequence[CondicionFiltro]) -> list[Any]:
    return _condiciones(productos_lista_blanca(), condiciones)


def movimientos_condiciones_sql(condiciones: Sequence[CondicionFiltro]) -> list[Any]:
    return _condiciones(movimientos_lista_blanca(), condiciones)


def productos_orden_sql(orden: str | None) -> list[Any]:
    lista = productos_lista_blanca()
    criterio = parsear_orden(orden, set(lista), "nombre")
    campo = lista[criterio.campo]
    expresion = func.lower(campo.expresion) if campo.tipo == "text" else campo.expresion
    return [expresion.desc() if criterio.descendente else expresion.asc(), ProductoModel.id]


def movimientos_orden_sql(orden: str | None) -> list[Any]:
    """Sin orden válido: el listado de siempre (más recientes primero)."""
    lista = movimientos_lista_blanca()
    if not orden or orden.lstrip("-") not in lista:
        return [MovimientoInventarioModel.creado_en.desc(), MovimientoInventarioModel.id.desc()]
    criterio = parsear_orden(orden, set(lista), "creado_en")
    campo = lista[criterio.campo]
    expresion = func.lower(campo.expresion) if campo.tipo == "text" else campo.expresion
    return [expresion.desc() if criterio.descendente else expresion.asc(), MovimientoInventarioModel.id.desc()]
