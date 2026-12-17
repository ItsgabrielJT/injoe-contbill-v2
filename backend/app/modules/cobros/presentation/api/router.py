"""Endpoints de cobros a clientes. Solo HTTP: validación, dependencias y llamada a los casos de uso."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import Response

from app.modules.cobros.application.dto import ContextoTenant, FiltrosCobros
from app.modules.cobros.application.use_cases.cobros import (
    AnularCobroUseCase,
    CrearCobroUseCase,
    CuotasPendientesUseCase,
    ExportarCobrosUseCase,
    ListarAuditoriaCobrosUseCase,
    ListarCobrosUseCase,
    ObtenerCobroUseCase,
)
from app.modules.cobros.infrastructure.documentos import generar_archivo, pdf_comprobante
from app.modules.cobros.infrastructure.persistence.repositories import SqlAlchemyCobrosRepositorio
from app.modules.cobros.presentation.api.dependencies import (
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
from app.modules.cobros.presentation.api.schemas import (
    AnularIn,
    AuditoriaListadoOut,
    CobroIn,
    CuotaPendienteOut,
    DetalleCobroOut,
    ListadoCobrosOut,
)
from app.shared.application.paginacion import TAMANIO_PAGINA_DEFECTO, TAMANIO_PAGINA_MAXIMO, normalizar_busqueda, parsear_orden
from app.shared.infrastructure.filtros.dependencias import parametro_filtros
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro

router = APIRouter(prefix="/cobros", tags=["cobros"])

CAMPOS_ORDEN = {"numero", "fecha", "total", "estado", "cliente"}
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
    cliente_id: Annotated[int | None, Query(gt=0)] = None,
    forma_pago_id: Annotated[int | None, Query(gt=0)] = None,
    cuenta_bancaria_id: Annotated[int | None, Query(gt=0)] = None,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
) -> FiltrosCobros:
    return FiltrosCobros(
        pagina=page,
        tamanio=size,
        busqueda=normalizar_busqueda(search),
        estado=estado,
        cliente_id=cliente_id,
        forma_pago_id=forma_pago_id,
        cuenta_bancaria_id=cuenta_bancaria_id,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        condiciones=tuple(condiciones),
        orden=_orden(sort),
    )


@router.get("", response_model=ListadoCobrosOut)
async def listar_cobros(
    filtros: Annotated[FiltrosCobros, Depends(get_filtros)],
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ListarCobrosUseCase, Depends(get_listar)],
) -> ListadoCobrosOut:
    return ListadoCobrosOut.desde(await use_case.execute(filtros, tenant))


@router.get("/cuotas-pendientes", response_model=list[CuotaPendienteOut])
async def cuotas_pendientes(
    cliente_id: Annotated[int, Query(gt=0)],
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[CuotasPendientesUseCase, Depends(get_pendientes)],
) -> list[CuotaPendienteOut]:
    return [CuotaPendienteOut.desde(c) for c in await use_case.execute(tenant, cliente_id)]


@router.get("/exportar")
async def exportar_cobros(
    filtros: Annotated[FiltrosCobros, Depends(get_filtros)],
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ExportarCobrosUseCase, Depends(get_exportar)],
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
    use_case: Annotated[ListarAuditoriaCobrosUseCase, Depends(get_auditoria)],
    page: PaginaQuery = 1,
    size: TamanioQuery = TAMANIO_PAGINA_DEFECTO,
    search: Annotated[str | None, Query(max_length=200)] = None,
) -> AuditoriaListadoOut:
    return AuditoriaListadoOut.desde(await use_case.execute(tenant, page, size, search))


@router.post("", response_model=DetalleCobroOut, status_code=201)
async def crear_cobro(
    cuerpo: CobroIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[CrearCobroUseCase, Depends(get_crear)],
    obtener: Annotated[ObtenerCobroUseCase, Depends(get_obtener)],
) -> DetalleCobroOut:
    creado = await use_case.execute(cuerpo.a_entrada(), tenant)
    return DetalleCobroOut.de(await obtener.execute(creado.id, tenant))


@router.get("/{cobro_id}", response_model=DetalleCobroOut)
async def obtener_cobro(
    cobro_id: Annotated[int, Path(gt=0)],
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerCobroUseCase, Depends(get_obtener)],
) -> DetalleCobroOut:
    return DetalleCobroOut.de(await use_case.execute(cobro_id, tenant))


@router.post("/{cobro_id}/anular", response_model=DetalleCobroOut)
async def anular_cobro(
    cobro_id: Annotated[int, Path(gt=0)],
    cuerpo: AnularIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[AnularCobroUseCase, Depends(get_anular)],
    obtener: Annotated[ObtenerCobroUseCase, Depends(get_obtener)],
) -> DetalleCobroOut:
    await use_case.execute(cobro_id, cuerpo.motivo, tenant)
    return DetalleCobroOut.de(await obtener.execute(cobro_id, tenant))


@router.get("/{cobro_id}/pdf")
async def pdf_de_cobro(
    cobro_id: Annotated[int, Path(gt=0)],
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerCobroUseCase, Depends(get_obtener)],
    repo: Annotated[SqlAlchemyCobrosRepositorio, Depends(get_repo)],
) -> Response:
    detalle = await use_case.execute(cobro_id, tenant)
    empresa = await repo.datos_empresa(tenant)
    contenido = pdf_comprobante(detalle, (empresa[0], empresa[1], empresa[2]))
    return Response(
        content=contenido,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="cobro_{detalle.numero:09d}.pdf"'},
    )
