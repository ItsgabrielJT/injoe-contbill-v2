from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.modules.notas_credito_proveedor.application.dto import ContextoTenant
from app.modules.notas_credito_proveedor.application.ports.repositorios import FiltrosNc
from app.modules.notas_credito_proveedor.application.use_cases.notas_credito import (
    ActualizarBorradorNcUseCase,
    AnularNcUseCase,
    CrearBorradorNcUseCase,
    EliminarBorradorNcUseCase,
    ExportarNcUseCase,
    ListarAuditoriaNcUseCase,
    ListarNcUseCase,
    ObtenerNcUseCase,
    ProcesarNcUseCase,
    ReasignarNcUseCase,
)
from app.modules.notas_credito_proveedor.infrastructure.documentos import exportar_listado, pdf_nota_credito
from app.modules.notas_credito_proveedor.infrastructure.persistence.repositories import SqlAlchemyNcRepository
from app.modules.notas_credito_proveedor.presentation.api.dependencies import (
    get_actualizar,
    get_anular,
    get_auditoria,
    get_crear,
    get_eliminar,
    get_exportar,
    get_listar,
    get_obtener,
    get_procesar,
    get_reasignar,
    get_repo,
    get_tenant,
)
from app.modules.notas_credito_proveedor.presentation.api.schemas import (
    AnularIn,
    DetalleNcOut,
    FilaAuditoriaOut,
    FilaNcOut,
    ListaAuditoriaOut,
    ListaNcOut,
    NotaCreditoIn,
    ReasignarIn,
    TotalesListadoOut,
)
from app.shared.application.paginacion import TAMANIO_PAGINA_MAXIMO, normalizar_busqueda, parsear_orden
from app.shared.infrastructure.filtros.dependencias import parametro_filtros
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro

router = APIRouter(prefix="/notas-credito-proveedor", tags=["notas-credito-proveedor"])

CAMPOS_ORDEN = {"fecha_emision", "numero", "total", "estado"}
EXPORTAR_MAXIMO = 100_000


def _orden(valor: str | None) -> str:
    orden = parsear_orden(valor, CAMPOS_ORDEN, "fecha_emision")
    return f"-{orden.campo}" if orden.descendente else orden.campo


def _filtros(
    condiciones: list[CondicionFiltro],
    page: int,
    size: int,
    search: str | None,
    sort: str | None,
    estado: str | None,
    tipo: str | None,
    proveedor_id: int | None,
    emision_desde: date | None,
    emision_hasta: date | None,
) -> FiltrosNc:
    return FiltrosNc(
        pagina=page,
        tamanio=size,
        busqueda=normalizar_busqueda(search),
        estado=estado,
        tipo=tipo,
        proveedor_id=proveedor_id,
        emision_desde=emision_desde,
        emision_hasta=emision_hasta,
        condiciones=tuple(condiciones),
        orden=_orden(sort),
    )


async def _detalle(use_case: ObtenerNcUseCase, nc_id: int, tenant: ContextoTenant) -> DetalleNcOut:
    return DetalleNcOut.de(await use_case.execute(nc_id, tenant))


# Rutas fijas antes de /{nc_id} para que no las capture el parámetro.


@router.get("/", response_model=ListaNcOut)
async def listar_notas_credito(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ListarNcUseCase, Depends(get_listar)],
    condiciones: Annotated[list[CondicionFiltro], Depends(parametro_filtros)],
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=TAMANIO_PAGINA_MAXIMO),
    search: str | None = Query(None),
    sort: str | None = Query(None),
    estado: str | None = Query(None, pattern="^(BORRADOR|PROCESADA|ANULADA)$"),
    tipo: str | None = Query(None, pattern="^(VALORADA|DEVOLUCION)$"),
    proveedor_id: int | None = Query(None),
    emision_desde: date | None = Query(None),
    emision_hasta: date | None = Query(None),
) -> ListaNcOut:
    filtros = _filtros(condiciones, page, size, search, sort, estado, tipo, proveedor_id, emision_desde, emision_hasta)
    elementos, total, totales = await use_case.execute(filtros, tenant)
    paginas = (total + size - 1) // size if total else 0
    return ListaNcOut(
        data=[FilaNcOut.de(e) for e in elementos],
        total=total,
        page=page,
        size=size,
        pages=paginas,
        totales=TotalesListadoOut.de(totales),
    )


@router.get("/exportar")
async def exportar_notas_credito(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ExportarNcUseCase, Depends(get_exportar)],
    condiciones: Annotated[list[CondicionFiltro], Depends(parametro_filtros)],
    formato: Literal["xlsx", "pdf"] = Query(...),
    search: str | None = Query(None),
    estado: str | None = Query(None, pattern="^(BORRADOR|PROCESADA|ANULADA)$"),
    tipo: str | None = Query(None, pattern="^(VALORADA|DEVOLUCION)$"),
    proveedor_id: int | None = Query(None),
    emision_desde: date | None = Query(None),
    emision_hasta: date | None = Query(None),
) -> Response:
    filtros = _filtros(condiciones, 1, EXPORTAR_MAXIMO, search, None, estado, tipo, proveedor_id,
                       emision_desde, emision_hasta)
    filas, totales, empresa, usuario = await use_case.execute(filtros, tenant)
    resumen = []
    if estado:
        resumen.append(f"ESTADO: {estado}")
    if tipo:
        resumen.append(f"TIPO: {tipo}")
    if emision_desde or emision_hasta:
        resumen.append(f"EMISIÓN: {emision_desde or ''} A {emision_hasta or ''}")
    contenido = exportar_listado(formato, filas, totales, empresa, usuario, " · ".join(resumen) or None)
    medio = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if formato == "xlsx" else "application/pdf"
    )
    return Response(
        content=contenido,
        media_type=medio,
        headers={"Content-Disposition": f'attachment; filename="notas-credito-proveedor.{formato}"'},
    )


@router.get("/auditoria", response_model=ListaAuditoriaOut)
async def auditoria_notas_credito(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ListarAuditoriaNcUseCase, Depends(get_auditoria)],
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=TAMANIO_PAGINA_MAXIMO),
    search: str | None = Query(None),
) -> ListaAuditoriaOut:
    filtros = FiltrosNc(pagina=page, tamanio=size, busqueda=normalizar_busqueda(search))
    filas, total = await use_case.execute(filtros, tenant)
    pages = (total + size - 1) // size if total else 0
    return ListaAuditoriaOut(
        data=[FilaAuditoriaOut(**f) for f in filas], total=total, page=page, size=size, pages=pages
    )


@router.post("/", response_model=DetalleNcOut, status_code=status.HTTP_201_CREATED)
async def crear_nota_credito(
    body: NotaCreditoIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[CrearBorradorNcUseCase, Depends(get_crear)],
    obtener: Annotated[ObtenerNcUseCase, Depends(get_obtener)],
) -> DetalleNcOut:
    creada = await use_case.execute(body.a_entrada(), tenant)
    return await _detalle(obtener, creada.id, tenant)


@router.get("/{nc_id}", response_model=DetalleNcOut)
async def obtener_nota_credito(
    nc_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerNcUseCase, Depends(get_obtener)],
) -> DetalleNcOut:
    return await _detalle(use_case, nc_id, tenant)


@router.put("/{nc_id}", response_model=DetalleNcOut)
async def actualizar_nota_credito(
    nc_id: int,
    body: NotaCreditoIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ActualizarBorradorNcUseCase, Depends(get_actualizar)],
    obtener: Annotated[ObtenerNcUseCase, Depends(get_obtener)],
) -> DetalleNcOut:
    await use_case.execute(nc_id, body.a_entrada(), tenant)
    return await _detalle(obtener, nc_id, tenant)


@router.delete("/{nc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_nota_credito(
    nc_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[EliminarBorradorNcUseCase, Depends(get_eliminar)],
) -> Response:
    await use_case.execute(nc_id, tenant)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{nc_id}/procesar", response_model=DetalleNcOut)
async def procesar_nota_credito(
    nc_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ProcesarNcUseCase, Depends(get_procesar)],
    obtener: Annotated[ObtenerNcUseCase, Depends(get_obtener)],
) -> DetalleNcOut:
    await use_case.execute(nc_id, tenant)
    return await _detalle(obtener, nc_id, tenant)


@router.post("/{nc_id}/reasignar", response_model=DetalleNcOut)
async def reasignar_nota_credito(
    nc_id: int,
    body: ReasignarIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ReasignarNcUseCase, Depends(get_reasignar)],
    obtener: Annotated[ObtenerNcUseCase, Depends(get_obtener)],
) -> DetalleNcOut:
    await use_case.execute(nc_id, body.a_entrada(), tenant)
    return await _detalle(obtener, nc_id, tenant)


@router.post("/{nc_id}/anular", response_model=DetalleNcOut)
async def anular_nota_credito(
    nc_id: int,
    body: AnularIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[AnularNcUseCase, Depends(get_anular)],
    obtener: Annotated[ObtenerNcUseCase, Depends(get_obtener)],
) -> DetalleNcOut:
    await use_case.execute(nc_id, body.motivo, tenant)
    return await _detalle(obtener, nc_id, tenant)


@router.get("/{nc_id}/pdf")
async def pdf_de_nota_credito(
    nc_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerNcUseCase, Depends(get_obtener)],
    repo: Annotated[SqlAlchemyNcRepository, Depends(get_repo)],
) -> Response:
    detalle = await use_case.execute(nc_id, tenant)
    empresa = await repo.datos_empresa(tenant)
    return Response(
        content=pdf_nota_credito(detalle, empresa),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="nota-credito-proveedor-{nc_id}.pdf"'},
    )
