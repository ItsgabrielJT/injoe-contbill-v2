"""Endpoints de cuentas por cobrar. Solo HTTP: validación, dependencias y llamada a los casos de uso."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import Response

from app.modules.cuentas_por_cobrar.application.dto import ContextoTenant, FiltrosCuentas
from app.modules.cuentas_por_cobrar.application.use_cases.anteriores import (
    GenerarCuentasAnteriores,
    VistaPreviaCuentasAnteriores,
)
from app.modules.cuentas_por_cobrar.application.use_cases.consultas import (
    ExportarCuentasPorCobrar,
    ListarAuditoriaCuentasPorCobrar,
    ListarCambiosDocumento,
    ListarCuentasPorCobrar,
    ObtenerDocumentoCuentasPorCobrar,
)
from app.modules.cuentas_por_cobrar.application.use_cases.cronograma import EditarCronogramaDocumento
from app.modules.cuentas_por_cobrar.presentation.api.dependencies import (
    get_auditoria_use_case,
    get_cambios_use_case,
    get_cronograma_use_case,
    get_documento_use_case,
    get_exportar_use_case,
    get_generar_anteriores,
    get_listar_use_case,
    get_tenant,
    get_vista_previa_anteriores,
)
from app.modules.cuentas_por_cobrar.presentation.api.exportacion import generar_archivo
from app.modules.cuentas_por_cobrar.presentation.api.schemas import (
    AuditoriaListadoSchema,
    CambioCronogramaSchema,
    CambiosListadoSchema,
    DocumentoSchema,
    GenerarAnterioresSchema,
    ListadoCuentasSchema,
    ResultadoAnterioresSchema,
    VistaPreviaAnterioresSchema,
)
from app.shared.application.paginacion import TAMANIO_PAGINA_DEFECTO, TAMANIO_PAGINA_MAXIMO, normalizar_busqueda
from app.shared.infrastructure.filtros.dependencias import parametro_filtros
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro

router = APIRouter(prefix="/cuentas-por-cobrar", tags=["cuentas-por-cobrar"])

PATRON_TIPO = "^(FAC)$"
TipoDocumentoPath = Annotated[str, Path(pattern=PATRON_TIPO, description="FAC (factura)")]
CarteraQuery = Literal["POR_VENCER", "1_30", "31_60", "61_90", "MAS_90"]
EstadoQuery = Literal["PENDIENTE", "PARCIAL", "VENCIDA", "PAGADA", "ANULADA"]
PaginaQuery = Annotated[int, Query(ge=1)]
TamanioQuery = Annotated[int, Query(ge=1, le=TAMANIO_PAGINA_MAXIMO)]


def get_filtros(
    condiciones: Annotated[list[CondicionFiltro], Depends(parametro_filtros)],
    search: Annotated[str | None, Query(max_length=200)] = None,
    sort: Annotated[str | None, Query(max_length=64)] = None,
    cliente_id: Annotated[int | None, Query(gt=0)] = None,
    cartera: CarteraQuery | None = None,
    estado: EstadoQuery | None = None,
    emision_desde: date | None = None,
    emision_hasta: date | None = None,
    vence_desde: date | None = None,
    vence_hasta: date | None = None,
    solo_vencidas: bool = False,
) -> FiltrosCuentas:
    return FiltrosCuentas(
        busqueda=normalizar_busqueda(search),
        orden=sort,
        cliente_id=cliente_id,
        cartera=cartera,
        estado=estado,
        emision_desde=emision_desde,
        emision_hasta=emision_hasta,
        vence_desde=vence_desde,
        vence_hasta=vence_hasta,
        solo_vencidas=solo_vencidas,
        condiciones=tuple(condiciones),
    )


@router.get("", response_model=ListadoCuentasSchema)
async def listar_cuentas(
    filtros: Annotated[FiltrosCuentas, Depends(get_filtros)],
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ListarCuentasPorCobrar, Depends(get_listar_use_case)],
    page: PaginaQuery = 1,
    size: TamanioQuery = TAMANIO_PAGINA_DEFECTO,
) -> ListadoCuentasSchema:
    listado = await use_case.execute(tenant, filtros, page, size)
    return ListadoCuentasSchema.desde(listado)


@router.get("/exportar")
async def exportar_cuentas(
    filtros: Annotated[FiltrosCuentas, Depends(get_filtros)],
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ExportarCuentasPorCobrar, Depends(get_exportar_use_case)],
    formato: Literal["xlsx", "pdf"] = "xlsx",
) -> Response:
    datos = await use_case.execute(tenant, filtros)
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


@router.get("/auditoria", response_model=AuditoriaListadoSchema)
async def listar_auditoria(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ListarAuditoriaCuentasPorCobrar, Depends(get_auditoria_use_case)],
    page: PaginaQuery = 1,
    size: TamanioQuery = TAMANIO_PAGINA_DEFECTO,
    search: Annotated[str | None, Query(max_length=200)] = None,
) -> AuditoriaListadoSchema:
    pagina = await use_case.execute(tenant, page, size, search)
    return AuditoriaListadoSchema.desde(pagina)


@router.get("/anteriores/vista-previa", response_model=VistaPreviaAnterioresSchema)
async def vista_previa_anteriores(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[VistaPreviaCuentasAnteriores, Depends(get_vista_previa_anteriores)],
    cliente_id: Annotated[int | None, Query(gt=0)] = None,
) -> VistaPreviaAnterioresSchema:
    return VistaPreviaAnterioresSchema.desde(await use_case.execute(tenant, cliente_id))


@router.post("/anteriores", response_model=ResultadoAnterioresSchema)
async def generar_anteriores(
    cuerpo: GenerarAnterioresSchema,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[GenerarCuentasAnteriores, Depends(get_generar_anteriores)],
) -> ResultadoAnterioresSchema:
    return ResultadoAnterioresSchema.desde(await use_case.execute(tenant, cuerpo.cliente_id))


@router.get("/documentos/{tipo_documento}/{documento_id}", response_model=DocumentoSchema)
async def obtener_documento(
    tipo_documento: TipoDocumentoPath,
    documento_id: Annotated[int, Path(gt=0)],
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerDocumentoCuentasPorCobrar, Depends(get_documento_use_case)],
) -> DocumentoSchema:
    return DocumentoSchema.desde(await use_case.execute(tenant, tipo_documento, documento_id))


@router.get("/documentos/{tipo_documento}/{documento_id}/cambios", response_model=CambiosListadoSchema)
async def listar_cambios_documento(
    tipo_documento: TipoDocumentoPath,
    documento_id: Annotated[int, Path(gt=0)],
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ListarCambiosDocumento, Depends(get_cambios_use_case)],
    page: PaginaQuery = 1,
    size: TamanioQuery = TAMANIO_PAGINA_DEFECTO,
) -> CambiosListadoSchema:
    pagina = await use_case.execute(tenant, tipo_documento, documento_id, page, size)
    return CambiosListadoSchema.desde(pagina)


@router.put("/documentos/{tipo_documento}/{documento_id}/cronograma", response_model=DocumentoSchema)
async def editar_cronograma(
    tipo_documento: TipoDocumentoPath,
    documento_id: Annotated[int, Path(gt=0)],
    cuerpo: CambioCronogramaSchema,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[EditarCronogramaDocumento, Depends(get_cronograma_use_case)],
    detalle: Annotated[ObtenerDocumentoCuentasPorCobrar, Depends(get_documento_use_case)],
) -> DocumentoSchema:
    await use_case.execute(tenant, tipo_documento, documento_id, cuerpo.a_dominio())
    return DocumentoSchema.desde(await detalle.execute(tenant, tipo_documento, documento_id))
