from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import PlainTextResponse

from app.modules.facturacion.application.dto import ContextoTenant
from app.modules.facturacion.application.use_cases.gestionar_facturas import (
    CancelarFacturaUseCase,
    EliminarFacturaUseCase,
    EnviarSriUseCase,
    EstadisticasFacturaUseCase,
    ExportarFacturasUseCase,
    GuardarFacturaUseCase,
    ListarFacturasUseCase,
    ObtenerDetalleFacturaUseCase,
    ObtenerFacturaUseCase,
    ReintentarAutomaticosUseCase,
    VistaPreviaCronogramaUseCase,
)
from app.modules.facturacion.domain.entities import EstadoFactura
from app.modules.facturacion.infrastructure.persistence.repositories import SqlAlchemyFacturaRepository
from app.modules.facturacion.presentation.api.dependencies import (
    get_cancelar,
    get_detalle,
    get_eliminar,
    get_enviar,
    get_estadisticas,
    get_exportar,
    get_factura_repo,
    get_guardar,
    get_listar,
    get_obtener,
    get_reintentar_automaticos,
    get_tenant,
    get_vista_previa_cronograma,
)
from app.modules.facturacion.presentation.api.schemas import (
    CancelarFacturaRequest,
    CronogramaDataResponse,
    CronogramaFacturaResponse,
    EstadisticasDataResponse,
    EstadisticasFacturaResponse,
    FacturaCreateRequest,
    FacturaDataResponse,
    FacturaDetalleDataResponse,
    FacturaDetalleResponse,
    FacturaListResponse,
    FacturaResponse,
    FacturaTotalesResponse,
    FormaPagoResponse,
    FormaPagoSriResponse,
    listar_facturas_query,
)
from app.modules.facturacion.presentation.api.exportacion import COLUMNAS_FACTURAS, resumen_filtros

from app.shared.application.exportacion import LIMITE_FILAS_EXPORTACION
from app.shared.infrastructure.exportacion.respuesta import FormatoExportacionListado, respuesta_listado
from app.shared.infrastructure.filtros.dependencias import parametro_filtros
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro

facturas_router = APIRouter(prefix="/facturas", tags=["facturación"])
formas_pago_router = APIRouter(prefix="/formas-pago", tags=["facturación"])
formas_pago_sri_router = APIRouter(prefix="/formas-pago-sri", tags=["facturación"])


@facturas_router.get("/", response_model=FacturaListResponse)
async def listar_facturas(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ListarFacturasUseCase, Depends(get_listar)],
    condiciones: Annotated[list[CondicionFiltro], Depends(parametro_filtros)],
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=1000),
    search: str | None = Query(None),
    estado: EstadoFactura | None = Query(None),
    cliente_id: int | None = Query(None),
    fecha_desde: date | None = Query(None),
    fecha_hasta: date | None = Query(None),
    sort: str | None = Query(None, max_length=64),
) -> FacturaListResponse:
    query = listar_facturas_query(
        page, size, search, estado, cliente_id, fecha_desde, fecha_hasta, condiciones, sort
    )
    facturas, total = await use_case.execute(query, tenant)
    totales = await use_case.totales(query, tenant)
    pages = (total + size - 1) // size if size else 1
    return FacturaListResponse(
        data=[FacturaResponse.from_domain(factura) for factura in facturas],
        total=total,
        page=page,
        size=size,
        pages=pages,
        totales=FacturaTotalesResponse.from_domain(totales),
    )


@facturas_router.get("/estadisticas", response_model=EstadisticasDataResponse)
async def estadisticas_facturas(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[EstadisticasFacturaUseCase, Depends(get_estadisticas)],
    fecha_desde: date | None = Query(None),
    fecha_hasta: date | None = Query(None),
    cliente_id: int | None = Query(None),
) -> EstadisticasDataResponse:
    query = listar_facturas_query(1, 1, None, None, cliente_id, fecha_desde, fecha_hasta)
    data = await use_case.execute(query, tenant)
    return EstadisticasDataResponse(data=EstadisticasFacturaResponse.from_domain(data))


@facturas_router.post("/cronograma-vista-previa", response_model=CronogramaDataResponse)
async def cronograma_vista_previa(
    request: FacturaCreateRequest,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[VistaPreviaCronogramaUseCase, Depends(get_vista_previa_cronograma)],
) -> CronogramaDataResponse:
    cronograma = await use_case.execute(request.to_command(), tenant)
    return CronogramaDataResponse(
        data=CronogramaFacturaResponse.from_domain(cronograma), message="Cronograma de cuotas"
    )


@facturas_router.get("/exportar", response_model=None)
async def exportar_facturas(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ExportarFacturasUseCase, Depends(get_exportar)],
    condiciones: Annotated[list[CondicionFiltro], Depends(parametro_filtros)],
    formato: FormatoExportacionListado = Query("xlsx", alias="format"),
    columns: str | None = Query(None, max_length=500),
    search: str | None = Query(None),
    estado: EstadoFactura | None = Query(None),
    cliente_id: int | None = Query(None),
    fecha_desde: date | None = Query(None),
    fecha_hasta: date | None = Query(None),
    sort: str | None = Query(None, max_length=64),
) -> Response:
    query = listar_facturas_query(
        1, LIMITE_FILAS_EXPORTACION, search, estado, cliente_id, fecha_desde, fecha_hasta, condiciones, sort
    )
    datos = await use_case.execute(query, tenant, tenant.usuario_id)
    return respuesta_listado(
        titulo="FACTURAS",
        nombre_archivo="facturas",
        formato=formato,
        datos=datos,
        disponibles=COLUMNAS_FACTURAS,
        columnas=columns,
        filtros=resumen_filtros(search, estado, cliente_id, fecha_desde, fecha_hasta, condiciones),
    )


@facturas_router.get("/{factura_id}", response_model=FacturaDetalleDataResponse)
async def obtener_factura(
    factura_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerDetalleFacturaUseCase, Depends(get_detalle)],
) -> FacturaDetalleDataResponse:
    factura, detalle = await use_case.execute(factura_id, tenant)
    return FacturaDetalleDataResponse(
        data=FacturaDetalleResponse.from_detalle(factura, detalle), message="Factura obtenida"
    )


@facturas_router.post("/", response_model=FacturaDataResponse, status_code=status.HTTP_201_CREATED)
async def crear_factura(
    request: FacturaCreateRequest,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[GuardarFacturaUseCase, Depends(get_guardar)],
) -> FacturaDataResponse:
    factura = await use_case.execute(request.to_command(), tenant)
    return FacturaDataResponse(data=FacturaResponse.from_domain(factura), message="Factura creada")


@facturas_router.put("/{factura_id}", response_model=FacturaDataResponse)
async def actualizar_factura(
    factura_id: int,
    request: FacturaCreateRequest,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[GuardarFacturaUseCase, Depends(get_guardar)],
) -> FacturaDataResponse:
    factura = await use_case.execute(request.to_command(factura_id), tenant)
    return FacturaDataResponse(data=FacturaResponse.from_domain(factura), message="Factura actualizada")


@facturas_router.delete("/{factura_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_factura(
    factura_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[EliminarFacturaUseCase, Depends(get_eliminar)],
) -> Response:
    await use_case.execute(factura_id, tenant)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@facturas_router.post("/{factura_id}/cancelar", response_model=FacturaDataResponse)
async def cancelar_factura(
    factura_id: int,
    request: CancelarFacturaRequest,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[CancelarFacturaUseCase, Depends(get_cancelar)],
) -> FacturaDataResponse:
    factura = await use_case.execute(factura_id, tenant, request.motivo)
    return FacturaDataResponse(data=FacturaResponse.from_domain(factura), message="Factura cancelada")


@facturas_router.post("/{factura_id}/reintentar-automaticos", response_model=FacturaDataResponse)
async def reintentar_automaticos(
    factura_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ReintentarAutomaticosUseCase, Depends(get_reintentar_automaticos)],
) -> FacturaDataResponse:
    factura = await use_case.execute(factura_id, tenant)
    return FacturaDataResponse(data=FacturaResponse.from_domain(factura), message="Pasos automáticos reintentados")


@facturas_router.post("/{factura_id}/enviar-sri", response_model=FacturaDataResponse)
async def enviar_sri(
    factura_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[EnviarSriUseCase, Depends(get_enviar)],
) -> FacturaDataResponse:
    factura = await use_case.execute(factura_id, tenant)
    return FacturaDataResponse(data=FacturaResponse.from_domain(factura), message="Envío al SRI procesado")


@facturas_router.get("/{factura_id}/xml")
async def descargar_xml(
    factura_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerFacturaUseCase, Depends(get_obtener)],
) -> PlainTextResponse:
    factura = await use_case.execute(factura_id, tenant)
    return PlainTextResponse(factura.xml_content or "", media_type="application/xml")


@formas_pago_router.get("/")
async def listar_formas_pago(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    repo: Annotated[SqlAlchemyFacturaRepository, Depends(get_factura_repo)],
) -> dict:
    formas = await repo.listar_formas_pago(tenant.empresa_id, tenant.punto_emision_id)
    return {"data": [FormaPagoResponse.from_domain(forma) for forma in formas], "message": "Formas de pago"}


@formas_pago_sri_router.get("/")
async def listar_formas_pago_sri(
    _: Annotated[ContextoTenant, Depends(get_tenant)],
    repo: Annotated[SqlAlchemyFacturaRepository, Depends(get_factura_repo)],
) -> dict:
    formas = await repo.listar_formas_pago_sri()
    return {"data": [FormaPagoSriResponse.from_domain(forma) for forma in formas], "message": "Formas de pago SRI"}
