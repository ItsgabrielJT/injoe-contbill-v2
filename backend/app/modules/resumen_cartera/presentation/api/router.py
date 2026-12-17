"""Endpoints del resumen de cartera (solo lectura). Validación HTTP y llamada a los casos de uso."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query
from fastapi.responses import Response

from app.modules.resumen_cartera.application import casos_de_uso
from app.modules.resumen_cartera.application.dto import ContextoTenant, FiltrosResumen
from app.modules.resumen_cartera.domain import reglas
from app.modules.resumen_cartera.domain.exceptions import TerceroNoEncontrado
from app.modules.resumen_cartera.infrastructure.exportacion import generar_listado_archivo, pdf_estado_cuenta
from app.modules.resumen_cartera.presentation.api.dependencies import FiltrosDep, SesionDep, TenantDep
from app.modules.resumen_cartera.presentation.api.schemas import EstadoCuentaSchema, ListadoResumenSchema
from app.shared.application.paginacion import TAMANIO_PAGINA_DEFECTO, TAMANIO_PAGINA_MAXIMO
from app.shared.infrastructure.reloj import hoy

router = APIRouter(prefix="/resumen-cartera", tags=["resumen-cartera"])

PaginaQuery = Annotated[int, Query(ge=1)]
TamanioQuery = Annotated[int, Query(ge=1, le=TAMANIO_PAGINA_MAXIMO)]
FechaCorteQuery = Annotated[date | None, Query(description="Fecha de corte para antigüedad; por defecto hoy")]
TerceroPath = Annotated[int, Path(gt=0)]

TIPOS_EXPORTACION = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


async def _listar(
    session, tenant: ContextoTenant, tipo: str, filtros: FiltrosResumen, fecha_corte, pagina: int, tamanio: int
) -> ListadoResumenSchema:
    corte = fecha_corte or hoy()
    listado, totales = await casos_de_uso.listar_resumen(session, tenant, tipo, filtros, corte, pagina, tamanio)
    return ListadoResumenSchema.desde(listado, totales)


async def _exportar(
    session, tenant: ContextoTenant, tipo: str, filtros: FiltrosResumen, fecha_corte, formato: str
) -> Response:
    corte = fecha_corte or hoy()
    datos = await casos_de_uso.exportar_resumen(session, tenant, tipo, filtros, corte)
    contenido, nombre = generar_listado_archivo(formato, tipo, datos, filtros, corte)
    return Response(
        content=contenido,
        media_type=TIPOS_EXPORTACION[formato],
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


async def _estado(
    session,
    tenant: ContextoTenant,
    tipo: str,
    tercero_id: int,
    fecha_desde: date | None,
    fecha_hasta: date | None,
    formato: str,
) -> Response | EstadoCuentaSchema:
    try:
        vista = await casos_de_uso.estado_cuenta(
            session, tenant, tipo, tercero_id, fecha_desde, fecha_hasta, hoy()
        )
    except TerceroNoEncontrado as exc:
        raise HTTPException(status_code=404, detail=exc.mensaje) from exc
    if formato == "pdf":
        prefijo = "proveedor" if tipo == reglas.TIPO_PROVEEDOR else "cliente"
        return Response(
            content=pdf_estado_cuenta(vista),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="estado_cuenta_{prefijo}_{tercero_id}.pdf"'},
        )
    return EstadoCuentaSchema.desde(vista)


# ---------- clientes ----------


@router.get("/clientes", response_model=ListadoResumenSchema)
async def listar_clientes(
    filtros: FiltrosDep,
    tenant: TenantDep,
    session: SesionDep,
    fecha_corte: FechaCorteQuery = None,
    page: PaginaQuery = 1,
    size: TamanioQuery = TAMANIO_PAGINA_DEFECTO,
) -> ListadoResumenSchema:
    return await _listar(session, tenant, reglas.TIPO_CLIENTE, filtros, fecha_corte, page, size)


@router.get("/clientes/exportar")
async def exportar_clientes(
    filtros: FiltrosDep,
    tenant: TenantDep,
    session: SesionDep,
    fecha_corte: FechaCorteQuery = None,
    formato: Literal["xlsx", "pdf"] = "xlsx",
) -> Response:
    return await _exportar(session, tenant, reglas.TIPO_CLIENTE, filtros, fecha_corte, formato)


@router.get("/clientes/{cliente_id}/estado-cuenta", response_model=None)
async def estado_cuenta_cliente(
    cliente_id: TerceroPath,
    tenant: TenantDep,
    session: SesionDep,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
    formato: Literal["json", "pdf"] = "json",
) -> Response | EstadoCuentaSchema:
    return await _estado(session, tenant, reglas.TIPO_CLIENTE, cliente_id, fecha_desde, fecha_hasta, formato)


# ---------- proveedores ----------


@router.get("/proveedores", response_model=ListadoResumenSchema)
async def listar_proveedores(
    filtros: FiltrosDep,
    tenant: TenantDep,
    session: SesionDep,
    fecha_corte: FechaCorteQuery = None,
    page: PaginaQuery = 1,
    size: TamanioQuery = TAMANIO_PAGINA_DEFECTO,
) -> ListadoResumenSchema:
    return await _listar(session, tenant, reglas.TIPO_PROVEEDOR, filtros, fecha_corte, page, size)


@router.get("/proveedores/exportar")
async def exportar_proveedores(
    filtros: FiltrosDep,
    tenant: TenantDep,
    session: SesionDep,
    fecha_corte: FechaCorteQuery = None,
    formato: Literal["xlsx", "pdf"] = "xlsx",
) -> Response:
    return await _exportar(session, tenant, reglas.TIPO_PROVEEDOR, filtros, fecha_corte, formato)


@router.get("/proveedores/{proveedor_id}/estado-cuenta", response_model=None)
async def estado_cuenta_proveedor(
    proveedor_id: TerceroPath,
    tenant: TenantDep,
    session: SesionDep,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
    formato: Literal["json", "pdf"] = "json",
) -> Response | EstadoCuentaSchema:
    return await _estado(session, tenant, reglas.TIPO_PROVEEDOR, proveedor_id, fecha_desde, fecha_hasta, formato)
