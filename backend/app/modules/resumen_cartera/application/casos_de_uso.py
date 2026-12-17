"""Casos de uso del resumen de cartera: listado, exportación y estado de cuenta (solo lectura)."""

from __future__ import annotations

from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.selectable import Subquery

from app.modules.cuentas_por_cobrar import public as cxc
from app.modules.cuentas_por_pagar import public as cxp
from app.modules.resumen_cartera.application.dto import ContextoTenant, FiltrosResumen
from app.modules.resumen_cartera.application.views import (
    DatosExportacionResumen,
    EstadoCuentaVista,
    FilaResumen,
    TerceroEstado,
    TotalesResumen,
)
from app.modules.resumen_cartera.domain import reglas
from app.modules.resumen_cartera.domain.estado import calcular_estado
from app.modules.resumen_cartera.domain.exceptions import ExportacionExcedeLimite
from app.modules.resumen_cartera.infrastructure import estado as fuente_estado
from app.modules.resumen_cartera.infrastructure import listado
from app.shared.application.paginacion import Pagina
from app.shared.infrastructure.reloj import ahora

MAX_FILAS_EXPORTACION = 5000


def _subconsulta(tipo: str, tenant: ContextoTenant, corte: date) -> tuple[Subquery, bool]:
    """Subconsulta agregada del módulo dueño de la cartera y si tiene retención (solo proveedores)."""
    if tipo == reglas.TIPO_PROVEEDOR:
        return cxp.subconsulta_resumen_proveedores(tenant, corte), True
    return cxc.subconsulta_resumen_clientes(tenant, corte), False


async def listar_resumen(
    session: AsyncSession,
    tenant: ContextoTenant,
    tipo: str,
    filtros: FiltrosResumen,
    corte: date,
    pagina: int,
    tamanio: int,
) -> tuple[Pagina[FilaResumen], TotalesResumen]:
    sub, incluye_retencion = _subconsulta(tipo, tenant, corte)
    listado_pagina = await listado.listar(session, sub, filtros, incluye_retencion, pagina, tamanio)
    totales = await listado.totales(session, sub, filtros, incluye_retencion)
    return listado_pagina, totales


async def exportar_resumen(
    session: AsyncSession,
    tenant: ContextoTenant,
    tipo: str,
    filtros: FiltrosResumen,
    corte: date,
) -> DatosExportacionResumen:
    sub, incluye_retencion = _subconsulta(tipo, tenant, corte)
    total, filas = await listado.listar_todas(session, sub, filtros, incluye_retencion, MAX_FILAS_EXPORTACION)
    if total > MAX_FILAS_EXPORTACION:
        raise ExportacionExcedeLimite(MAX_FILAS_EXPORTACION)
    totales = await listado.totales(session, sub, filtros, incluye_retencion)
    empresa, ruc, ruta_logo = await cxp.encabezado_empresa(session, tenant)
    usuario = await cxp.nombre_usuario(session, tenant.usuario_id)
    return DatosExportacionResumen(
        filas=filas,
        totales=totales,
        empresa=empresa,
        ruc=ruc,
        ruta_logo=ruta_logo,
        usuario=usuario,
    )


async def estado_cuenta(
    session: AsyncSession,
    tenant: ContextoTenant,
    tipo: str,
    tercero_id: int,
    desde: date | None,
    hasta: date | None,
    hoy: date,
) -> EstadoCuentaVista:
    """Estado de cuenta a la fecha `hasta` (por defecto hoy). Desde None = desde el inicio."""
    reglas.validar_rango(desde, hasta)
    corte = hasta or hoy
    if tipo == reglas.TIPO_PROVEEDOR:
        reunido = await fuente_estado.reunir_proveedor(session, tenant, tercero_id)
    else:
        reunido = await fuente_estado.reunir_cliente(session, tenant, tercero_id)
    estado = calcular_estado(reunido.cuotas, reunido.abonos, corte, desde)
    empresa, ruc, ruta_logo = await cxp.encabezado_empresa(session, tenant)
    usuario = await cxp.nombre_usuario(session, tenant.usuario_id)
    direccion = await cxp.direccion_empresa(session, tenant)
    return EstadoCuentaVista(
        tercero=TerceroEstado(
            tipo=reunido.tipo,
            id=reunido.id,
            nombre=reunido.nombre,
            identificacion=reunido.identificacion,
            telefono=reunido.telefono,
            correo=reunido.correo,
        ),
        estado=estado,
        desde=desde,
        hasta=corte,
        empresa=empresa,
        ruc=ruc,
        ruta_logo=ruta_logo,
        usuario=usuario,
        generado_en=ahora(),
        direccion=direccion,
    )
