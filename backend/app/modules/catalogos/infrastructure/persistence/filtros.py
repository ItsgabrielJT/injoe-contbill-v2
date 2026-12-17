"""Lista blanca de filtros y orden de cada catálogo: expresiones SQL reales, nunca texto del cliente.

Los campos de auditoría (fechas y nombres de usuario) también son filtrables y ordenables.
Las fechas de auditoría se comparan por día del servidor (CAST a date).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pydantic import ValidationError
from sqlalchemy import Date, case, cast
from sqlalchemy.orm import aliased

from app.modules.catalogos.application.dto import FiltroCondicion
from app.modules.catalogos.domain import reglas
from app.modules.catalogos.domain.entities import Catalogo
from app.modules.catalogos.domain.exceptions import DatosInvalidos
from app.modules.catalogos.infrastructure.persistence.models import BancoModel, CuentaBancariaModel, FormaPagoModel
from app.modules.facturacion.infrastructure.persistence.models import FormaPagoSriModel
from app.modules.identidad.infrastructure.persistence.models import UsuarioModel
from app.shared.application.paginacion import parsear_orden
from app.shared.infrastructure.filtros.constructor import construir_condiciones
from app.shared.infrastructure.filtros.errores import ErrorFiltroAvanzado
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro
from app.shared.infrastructure.filtros.lista_blanca import CampoFiltro, construir_lista_blanca

CREADOR = aliased(UsuarioModel, name="usuario_creador")
ACTUALIZADOR = aliased(UsuarioModel, name="usuario_actualizador")
ELIMINADOR = aliased(UsuarioModel, name="usuario_eliminador")

SI_NO = ("SI", "NO")

ORDEN_DEFECTO: dict[Catalogo, str] = {
    Catalogo.TIPOS_CREDITO: "orden",
    Catalogo.GRUPOS_PROVEEDOR: "codigo",
    Catalogo.BANCOS: "nombre",
    Catalogo.CUENTAS_BANCARIAS: "numero_cuenta",
    Catalogo.TIPOS_RETENCION: "tipo",
    Catalogo.FORMAS_PAGO: "codigo",
}


def _si_no(expresion: Any) -> Any:
    return case((expresion.is_(True), "SI"), else_="NO")


def _auditoria(modelo: Any) -> list[CampoFiltro]:
    return [
        CampoFiltro("creado_en", cast(modelo.creado_en, Date), "date"),
        CampoFiltro("actualizado_en", cast(modelo.actualizado_en, Date), "date"),
        CampoFiltro("eliminado_en", cast(modelo.eliminado_en, Date), "date"),
        CampoFiltro("creado_por_nombre", CREADOR.nombre_completo, "text"),
        CampoFiltro("actualizado_por_nombre", ACTUALIZADOR.nombre_completo, "text"),
        CampoFiltro("eliminado_por_nombre", ELIMINADOR.nombre_completo, "text"),
    ]


def _propios(catalogo: Catalogo, modelo: Any) -> list[CampoFiltro]:
    if catalogo is Catalogo.TIPOS_CREDITO:
        return [
            CampoFiltro("nombre", modelo.nombre, "text"),
            CampoFiltro("cuotas", modelo.cuotas, "number"),
            CampoFiltro("periodicidad", modelo.periodicidad, "enum", reglas.PERIODICIDADES),
            CampoFiltro("orden", modelo.orden, "number"),
            CampoFiltro("aplica_venta", _si_no(modelo.aplica_venta), "enum", SI_NO),
            CampoFiltro("aplica_compra", _si_no(modelo.aplica_compra), "enum", SI_NO),
        ]
    if catalogo is Catalogo.GRUPOS_PROVEEDOR:
        return [
            CampoFiltro("codigo", modelo.codigo, "text"),
            CampoFiltro("nombre", modelo.nombre, "text"),
            CampoFiltro("descripcion", modelo.descripcion, "text"),
        ]
    if catalogo is Catalogo.BANCOS:
        return [CampoFiltro("nombre", modelo.nombre, "text")]
    if catalogo is Catalogo.CUENTAS_BANCARIAS:
        return [
            CampoFiltro("numero_cuenta", modelo.numero_cuenta, "text"),
            CampoFiltro("banco_nombre", BancoModel.nombre, "text"),
            CampoFiltro("tipo", modelo.tipo, "enum", reglas.TIPOS_CUENTA),
            CampoFiltro("saldo", modelo.saldo, "number"),
        ]
    if catalogo is Catalogo.FORMAS_PAGO:
        return [
            CampoFiltro("codigo", modelo.codigo, "text"),
            CampoFiltro("nombre", modelo.nombre, "text"),
            CampoFiltro("aplica_venta", _si_no(modelo.aplica_venta), "enum", SI_NO),
            CampoFiltro("aplica_compra", _si_no(modelo.aplica_compra), "enum", SI_NO),
        ]
    return [  # TIPOS_RETENCION
        CampoFiltro("tipo", modelo.tipo, "enum", reglas.TIPOS_RETENCION),
        CampoFiltro("codigo_sri", modelo.codigo_sri, "text"),
        CampoFiltro("porcentaje", modelo.porcentaje, "number"),
        CampoFiltro("nombre", modelo.nombre, "text"),
    ]


def lista_blanca(catalogo: Catalogo, modelo: Any) -> dict[str, CampoFiltro]:
    campos = _propios(catalogo, modelo) + [CampoFiltro("activo", _si_no(modelo.activo), "enum", SI_NO)] + _auditoria(modelo)
    return construir_lista_blanca(*campos)


def campos_filtrables(catalogo: Catalogo, modelo: Any) -> list[str]:
    return list(lista_blanca(catalogo, modelo))


def unir_todo(stmt: Any, catalogo: Catalogo, modelo: Any) -> Any:
    """Uniones de solo lectura necesarias para columnas, filtros y orden. Todas son LEFT JOIN por clave primaria."""
    stmt = (
        stmt.outerjoin(CREADOR, modelo.creado_por == CREADOR.id)
        .outerjoin(ACTUALIZADOR, modelo.actualizado_por == ACTUALIZADOR.id)
        .outerjoin(ELIMINADOR, modelo.eliminado_por == ELIMINADOR.id)
    )
    if catalogo is Catalogo.CUENTAS_BANCARIAS:
        stmt = stmt.outerjoin(BancoModel, CuentaBancariaModel.banco_id == BancoModel.id)
    if catalogo is Catalogo.FORMAS_PAGO:
        stmt = stmt.outerjoin(FormaPagoSriModel, FormaPagoModel.forma_pago_sri_id == FormaPagoSriModel.id)
    return stmt


def condiciones_sql(catalogo: Catalogo, modelo: Any, condiciones: Sequence[FiltroCondicion]) -> list[Any]:
    if not condiciones:
        return []
    try:
        estructuradas = [CondicionFiltro(field=c.campo, op=c.op, value=c.valor) for c in condiciones]
        return construir_condiciones(estructuradas, lista_blanca(catalogo, modelo))
    except (ErrorFiltroAvanzado, ValidationError) as exc:
        raise DatosInvalidos(str(exc)) from exc


def orden_sql(catalogo: Catalogo, modelo: Any, orden: str | None) -> list[Any]:
    lista = lista_blanca(catalogo, modelo)
    criterio = parsear_orden(orden, set(lista), ORDEN_DEFECTO[catalogo])
    expresion = lista[criterio.campo].expresion
    return [expresion.desc() if criterio.descendente else expresion.asc(), modelo.id]
