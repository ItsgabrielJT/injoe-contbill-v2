"""Endpoints de pagos a proveedores. Solo HTTP: validación, dependencias y llamada a los casos de uso."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import Response

from app.modules.pagos.application.dto import ContextoTenant, FiltrosPagos
from app.modules.pagos.application.use_cases.pagos import (
    AnularPagoUseCase,
    CrearPagoUseCase,
    CuotasPendientesUseCase,
    ExportarPagosUseCase,
    ListarAuditoriaPagosUseCase,
    ListarPagosUseCase,
    ObtenerPagoUseCase,
)
from app.modules.pagos.infrastructure.documentos import generar_archivo, pdf_comprobante
from app.modules.pagos.infrastructure.persistence.repositories import SqlAlchemyPagosRepositorio
from app.modules.pagos.presentation.api.dependencies import (
    get_anular,
    get_auditoria,
    get_crear,
    get_exportar,
    get_listar,
    get_obtener,
    get_pendientes,
    get_repo,
    get_tenant,
)
from app.modules.pagos.presentation.api.schemas import (
    AnularIn,
    AuditoriaListadoOut,
    CuotaPendienteOut,
    DetallePagoOut,
    ListadoPagosOut,
    PagoIn,
)
from app.shared.application.paginacion import TAMANIO_PAGINA_DEFECTO, TAMANIO_PAGINA_MAXIMO, normalizar_busqueda, parsear_orden
from app.shared.infrastructure.filtros.dependencias import parametro_filtros
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro

router = APIRouter(prefix="/pagos", tags=["pagos"])

CAMPOS_ORDEN = {"numero", "fecha", "total", "estado", "proveedor"}
PaginaQuery = Annotated[int, Query(ge=1)]
TamanioQuery = Annotated[int, Query(ge=1, le=TAMANIO_PAGINA_MAXIMO)]


def _orden(valor: str | None) -> str:
    if not valor:
        return "-fecha"
    orden = parsear_orden(valor, CAMPOS_ORDEN, "fecha")
    return f"-{orden.campo}" if orden.descendente else orden.campo


def get_filtros(
    condiciones: Annotated[list[CondicionFiltro], Depends(parametro_filtros)],
    page: PaginaQuery = 1,
    size: TamanioQuery = TAMANIO_PAGINA_DEFECTO,
    search: Annotated[str | None, Query(max_length=200)] = None,
    sort: Annotated[str | None, Query(max_length=64)] = None,
    estado: Literal["PROCESADO", "ANULADO"] | None = None,
    proveedor_id: Annotated[int | None, Query(gt=0)] = None,
    forma_pago_id: Annotated[int | None, Query(gt=0)] = None,
    cuenta_bancaria_id: Annotated[int | None, Query(gt=0)] = None,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
) -> FiltrosPagos:
    return FiltrosPagos(
        pagina=page,
        tamanio=size,
        busqueda=normalizar_busqueda(search),
        estado=estado,
        proveedor_id=proveedor_id,
        forma_pago_id=forma_pago_id,
        cuenta_bancaria_id=cuenta_bancaria_id,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        condiciones=tuple(condiciones),
        orden=_orden(sort),
    )


@router.get("", response_model=ListadoPagosOut)
async def listar_pagos(
    filtros: Annotated[FiltrosPagos, Depends(get_filtros)],
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ListarPagosUseCase, Depends(get_listar)],
) -> ListadoPagosOut:
    return ListadoPagosOut.desde(await use_case.execute(filtros, tenant))


@router.get("/cuotas-pendientes", response_model=list[CuotaPendienteOut])
async def cuotas_pendientes(
    proveedor_id: Annotated[int, Query(gt=0)],
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[CuotasPendientesUseCase, Depends(get_pendientes)],
) -> list[CuotaPendienteOut]:
    return [CuotaPendienteOut.desde(c) for c in await use_case.execute(tenant, proveedor_id)]


@router.get("/exportar")
async def exportar_pagos(
    filtros: Annotated[FiltrosPagos, Depends(get_filtros)],
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ExportarPagosUseCase, Depends(get_exportar)],
    formato: Literal["xlsx", "pdf"] = "xlsx",
) -> Response:
    datos = await use_case.execute(filtros, tenant)
    contenido, nombre = generar_archivo(formato, datos, filtros)
    tipos = {
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "pdf": "application/pdf",
    }
    return Response(
        content=contenido,
        media_type=tipos[formato],
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.get("/auditoria", response_model=AuditoriaListadoOut)
async def listar_auditoria(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ListarAuditoriaPagosUseCase, Depends(get_auditoria)],
    page: PaginaQuery = 1,
    size: TamanioQuery = TAMANIO_PAGINA_DEFECTO,
    search: Annotated[str | None, Query(max_length=200)] = None,
) -> AuditoriaListadoOut:
    return AuditoriaListadoOut.desde(await use_case.execute(tenant, page, size, search))


@router.post("", response_model=DetallePagoOut, status_code=201)
async def crear_pago(
    cuerpo: PagoIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[CrearPagoUseCase, Depends(get_crear)],
    obtener: Annotated[ObtenerPagoUseCase, Depends(get_obtener)],
) -> DetallePagoOut:
    creado = await use_case.execute(cuerpo.a_entrada(), tenant)
    return DetallePagoOut.de(await obtener.execute(creado.id, tenant))


@router.get("/{pago_id}", response_model=DetallePagoOut)
async def obtener_pago(
    pago_id: Annotated[int, Path(gt=0)],
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerPagoUseCase, Depends(get_obtener)],
) -> DetallePagoOut:
    return DetallePagoOut.de(await use_case.execute(pago_id, tenant))


@router.post("/{pago_id}/anular", response_model=DetallePagoOut)
async def anular_pago(
    pago_id: Annotated[int, Path(gt=0)],
    cuerpo: AnularIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[AnularPagoUseCase, Depends(get_anular)],
    obtener: Annotated[ObtenerPagoUseCase, Depends(get_obtener)],
) -> DetallePagoOut:
    await use_case.execute(pago_id, cuerpo.motivo, tenant)
    return DetallePagoOut.de(await obtener.execute(pago_id, tenant))


@router.get("/{pago_id}/pdf")
async def pdf_de_pago(
    pago_id: Annotated[int, Path(gt=0)],
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerPagoUseCase, Depends(get_obtener)],
    repo: Annotated[SqlAlchemyPagosRepositorio, Depends(get_repo)],
) -> Response:
    detalle = await use_case.execute(pago_id, tenant)
    empresa = await repo.datos_empresa(tenant)
    contenido = pdf_comprobante(detalle, (empresa[0], empresa[1], empresa[2]))
    return Response(
        content=contenido,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="pago_{detalle.numero:09d}.pdf"'},
    )

