"""Listado, totales y exportación del resumen de cartera sobre la subconsulta agregada de cada módulo (solo SELECT)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.selectable import Subquery

from app.modules.resumen_cartera.application.dto import FiltrosResumen
from app.modules.resumen_cartera.application.views import FilaResumen, TotalesResumen
from app.shared.application.paginacion import Pagina, parsear_orden
from app.shared.domain.dinero import redondear
from app.shared.infrastructure.filtros.constructor import CARACTER_ESCAPE_LIKE, escapar_like
from app.shared.infrastructure.filtros.dependencias import aplicar_filtros
from app.shared.infrastructure.filtros.lista_blanca import CampoFiltro, ListaBlanca, construir_lista_blanca

ORDENABLES_BASE = frozenset(
    {
        "tercero_id",
        "nombre",
        "identificacion",
        "telefono",
        "correo",
        "documentos",
        "cuotas",
        "total",
        "pagado",
        "saldo",
        "por_vencer",
        "vencido_1_30",
        "vencido_31_60",
        "vencido_61_90",
        "vencido_mas_90",
    }
)
ORDEN_POR_DEFECTO = "nombre"
CAMPOS_MONTO = ("total", "pagado", "retencion", "saldo", "por_vencer", "vencido_1_30", "vencido_31_60", "vencido_61_90", "vencido_mas_90")
CAMPOS_CONTEO = ("documentos", "cuotas")


def _lista_blanca(sub: Subquery, incluye_retencion: bool) -> ListaBlanca:
    c = sub.c
    campos = [
        CampoFiltro("nombre", c.nombre, "text"),
        CampoFiltro("identificacion", c.identificacion, "text"),
        CampoFiltro("telefono", c.telefono, "text"),
        CampoFiltro("correo", c.correo, "text"),
        CampoFiltro("documentos", c.documentos, "number"),
        CampoFiltro("cuotas", c.cuotas, "number"),
        CampoFiltro("total", c.total, "number"),
        CampoFiltro("pagado", c.pagado, "number"),
        CampoFiltro("saldo", c.saldo, "number"),
        CampoFiltro("por_vencer", c.por_vencer, "number"),
        CampoFiltro("vencido_1_30", c.vencido_1_30, "number"),
        CampoFiltro("vencido_31_60", c.vencido_31_60, "number"),
        CampoFiltro("vencido_61_90", c.vencido_61_90, "number"),
        CampoFiltro("vencido_mas_90", c.vencido_mas_90, "number"),
        CampoFiltro("tercero_id", c.tercero_id, "number"),
    ]
    if incluye_retencion:
        campos.append(CampoFiltro("retencion", c.retencion, "number"))
    return construir_lista_blanca(*campos)


def _ordenables(incluye_retencion: bool) -> frozenset[str]:
    return ORDENABLES_BASE | {"retencion"} if incluye_retencion else ORDENABLES_BASE


def _filtrada(sub: Subquery, filtros: FiltrosResumen, incluye_retencion: bool):
    c = sub.c
    condiciones: list[Any] = []
    if filtros.busqueda:
        patron = f"%{escapar_like(filtros.busqueda)}%"
        condiciones.append(
            or_(
                c.nombre.ilike(patron, escape=CARACTER_ESCAPE_LIKE),
                c.identificacion.ilike(patron, escape=CARACTER_ESCAPE_LIKE),
            )
        )
    if filtros.solo_con_saldo:
        condiciones.append(c.saldo > 0)
    condiciones.extend(aplicar_filtros(filtros.condiciones, _lista_blanca(sub, incluye_retencion)))
    consulta = select(*c)
    return consulta.where(and_(*condiciones)) if condiciones else consulta


def _orden(filtrada: Subquery, orden: str | None, incluye_retencion: bool) -> tuple[Any, ...]:
    c = filtrada.c
    parseado = parsear_orden(orden, set(_ordenables(incluye_retencion)), ORDEN_POR_DEFECTO)
    columna = c[parseado.campo]
    direccion = columna.desc() if parseado.descendente else columna.asc()
    return (direccion.nulls_last(), c.tercero_id.asc())


def _fila(r: Any, incluye_retencion: bool) -> FilaResumen:
    return FilaResumen(
        tercero_id=r["tercero_id"],
        nombre=r["nombre"] or "",
        identificacion=r["identificacion"] or "",
        telefono=r["telefono"],
        correo=r["correo"],
        documentos=int(r["documentos"] or 0),
        cuotas=int(r["cuotas"] or 0),
        total=redondear(r["total"]),
        pagado=redondear(r["pagado"]),
        retencion=redondear(r["retencion"]) if incluye_retencion else None,
        saldo=redondear(r["saldo"]),
        por_vencer=redondear(r["por_vencer"]),
        vencido_1_30=redondear(r["vencido_1_30"]),
        vencido_31_60=redondear(r["vencido_31_60"]),
        vencido_61_90=redondear(r["vencido_61_90"]),
        vencido_mas_90=redondear(r["vencido_mas_90"]),
    )


async def listar(
    session: AsyncSession,
    sub: Subquery,
    filtros: FiltrosResumen,
    incluye_retencion: bool,
    pagina: int,
    tamanio: int,
) -> Pagina[FilaResumen]:
    filtrada = _filtrada(sub, filtros, incluye_retencion).subquery("filtrado")
    total = (await session.execute(select(func.count()).select_from(filtrada))).scalar_one()
    consulta = (
        select(*filtrada.c)
        .order_by(*_orden(filtrada, filtros.orden, incluye_retencion))
        .offset((pagina - 1) * tamanio)
        .limit(tamanio)
    )
    filas = (await session.execute(consulta)).mappings().all()
    return Pagina(
        elementos=[_fila(f, incluye_retencion) for f in filas],
        total=total,
        pagina=pagina,
        tamanio=tamanio,
    )


async def totales(
    session: AsyncSession, sub: Subquery, filtros: FiltrosResumen, incluye_retencion: bool
) -> TotalesResumen:
    """Suma de TODO lo filtrado (no solo la página)."""
    filtrada = _filtrada(sub, filtros, incluye_retencion).subquery("filtrado")
    c = filtrada.c
    columnas = [func.coalesce(func.sum(c[campo]), 0).label(campo) for campo in (*CAMPOS_CONTEO, *CAMPOS_MONTO)]
    fila = (await session.execute(select(*columnas).select_from(filtrada))).mappings().one()
    return TotalesResumen(
        documentos=int(fila["documentos"]),
        cuotas=int(fila["cuotas"]),
        total=redondear(fila["total"]),
        pagado=redondear(fila["pagado"]),
        retencion=redondear(fila["retencion"]) if incluye_retencion else None,
        saldo=redondear(fila["saldo"]),
        por_vencer=redondear(fila["por_vencer"]),
        vencido_1_30=redondear(fila["vencido_1_30"]),
        vencido_31_60=redondear(fila["vencido_31_60"]),
        vencido_61_90=redondear(fila["vencido_61_90"]),
        vencido_mas_90=redondear(fila["vencido_mas_90"]),
    )


async def listar_todas(
    session: AsyncSession, sub: Subquery, filtros: FiltrosResumen, incluye_retencion: bool, limite: int
) -> tuple[int, list[FilaResumen]]:
    """Todas las filas filtradas hasta `limite` (para exportar). Devuelve (total real, filas)."""
    filtrada = _filtrada(sub, filtros, incluye_retencion).subquery("filtrado")
    total = (await session.execute(select(func.count()).select_from(filtrada))).scalar_one()
    if total > limite:
        return total, []
    filas = (
        (await session.execute(select(*filtrada.c).order_by(*_orden(filtrada, filtros.orden, incluye_retencion))))
        .mappings()
        .all()
    )
    return total, [_fila(f, incluye_retencion) for f in filas]
