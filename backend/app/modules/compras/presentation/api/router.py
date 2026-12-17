from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.modules.compras.application.dto import ContextoTenant
from app.modules.compras.application.ports.repositorios import FiltrosCompras
from app.modules.compras.application.use_cases.compras import (
    ActualizarBorradorCompraUseCase,
    ActualizarDetallesCompraUseCase,
    AnularCompraUseCase,
    CatalogoItemsUseCase,
    CrearBorradorCompraUseCase,
    DefaultsProveedorCompraUseCase,
    EliminarBorradorCompraUseCase,
    ExportarComprasUseCase,
    IngresarStockCompraUseCase,
    ListarAuditoriaUseCase,
    ListarComprasUseCase,
    ObtenerCompraUseCase,
    ProcesarCompraUseCase,
    VistaPreviaCompraUseCase,
)
from app.modules.compras.infrastructure.documentos import exportar_listado, pdf_compra, pdf_retencion
from app.modules.compras.presentation.api.importacion_router import router as importacion_router
from app.modules.compras.infrastructure.persistence.repositories import SqlAlchemyCompraRepository
from app.modules.compras.presentation.api.dependencies import (
    get_actualizar,
    get_anular,
    get_auditoria,
    get_catalogo_items,
    get_crear,
    get_defaults,
    get_detalles,
    get_eliminar,
    get_exportar,
    get_ingresar,
    get_listar,
    get_obtener,
    get_procesar,
    get_repo,
    get_tenant,
    get_vista_previa,
)
from app.modules.compras.presentation.api.schemas import (
    AnularIn,
    CatalogoItemOut,
    CompraIn,
    DefaultsProveedorOut,
    DetalleCompraOut,
    DetallesIn,
    FilaAuditoriaOut,
    IngresarStockIn,
    ListaAuditoriaOut,
    ListaComprasOut,
    ProcesarIn,
    TotalesListadoOut,
    VistaPreviaIn,
    VistaPreviaOut,
    FilaCompraOut,
)
from app.shared.application.paginacion import TAMANIO_PAGINA_MAXIMO, normalizar_busqueda, parsear_orden
from app.shared.infrastructure.filtros.dependencias import parametro_filtros
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro

router = APIRouter(prefix="/compras", tags=["compras"])
# Antes de las rutas /{compra_id} para que /importar/* y /homologaciones no las capture el parámetro.
router.include_router(importacion_router)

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
    proveedor_id: int | None,
    tipo_credito_id: int | None,
    emision_desde: date | None,
    emision_hasta: date | None,
) -> FiltrosCompras:
    return FiltrosCompras(
        pagina=page,
        tamanio=size,
        busqueda=normalizar_busqueda(search),
        estado=estado,
        proveedor_id=proveedor_id,
        tipo_credito_id=tipo_credito_id,
        emision_desde=emision_desde,
        emision_hasta=emision_hasta,
        condiciones=tuple(condiciones),
        orden=_orden(sort),
    )


async def _detalle(use_case: ObtenerCompraUseCase, compra_id: int, tenant: ContextoTenant) -> DetalleCompraOut:
    return DetalleCompraOut.de(await use_case.execute(compra_id, tenant))


# Rutas fijas antes de /{compra_id} para que no las capture el parámetro.


@router.get("/", response_model=ListaComprasOut)
async def listar_compras(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ListarComprasUseCase, Depends(get_listar)],
    condiciones: Annotated[list[CondicionFiltro], Depends(parametro_filtros)],
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=TAMANIO_PAGINA_MAXIMO),
    search: str | None = Query(None),
    sort: str | None = Query(None),
    estado: str | None = Query(None, pattern="^(BORRADOR|PROCESADA|ANULADA)$"),
    proveedor_id: int | None = Query(None),
    tipo_credito_id: int | None = Query(None),
    emision_desde: date | None = Query(None),
    emision_hasta: date | None = Query(None),
) -> ListaComprasOut:
    filtros = _filtros(condiciones, page, size, search, sort, estado, proveedor_id, tipo_credito_id,
                       emision_desde, emision_hasta)
    elementos, total, totales = await use_case.execute(filtros, tenant)
    paginas = (total + size - 1) // size if total else 0
    return ListaComprasOut(
        data=[FilaCompraOut.de(e) for e in elementos],
        total=total,
        page=page,
        size=size,
        pages=paginas,
        totales=TotalesListadoOut.de(totales),
    )


@router.get("/exportar")
async def exportar_compras(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ExportarComprasUseCase, Depends(get_exportar)],
    condiciones: Annotated[list[CondicionFiltro], Depends(parametro_filtros)],
    formato: Literal["xlsx", "pdf"] = Query(...),
    search: str | None = Query(None),
    estado: str | None = Query(None, pattern="^(BORRADOR|PROCESADA|ANULADA)$"),
    proveedor_id: int | None = Query(None),
    tipo_credito_id: int | None = Query(None),
    emision_desde: date | None = Query(None),
    emision_hasta: date | None = Query(None),
) -> Response:
    filtros = _filtros(condiciones, 1, EXPORTAR_MAXIMO, search, None, estado, proveedor_id, tipo_credito_id,
                       emision_desde, emision_hasta)
    filas, totales, empresa, usuario = await use_case.execute(filtros, tenant)
    resumen = []
    if estado:
        resumen.append(f"ESTADO: {estado}")
    if emision_desde or emision_hasta:
        resumen.append(f"EMISIÓN: {emision_desde or ''} A {emision_hasta or ''}")
    contenido = exportar_listado(formato, filas, totales, empresa, usuario, " · ".join(resumen) or None)
    tipo = "xlsx" if formato == "xlsx" else "pdf"
    medio = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if formato == "xlsx" else "application/pdf"
    )
    return Response(
        content=contenido,
        media_type=medio,
        headers={"Content-Disposition": f'attachment; filename="compras.{tipo}"'},
    )


@router.get("/auditoria", response_model=ListaAuditoriaOut)
async def auditoria_compras(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ListarAuditoriaUseCase, Depends(get_auditoria)],
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=TAMANIO_PAGINA_MAXIMO),
    search: str | None = Query(None),
) -> ListaAuditoriaOut:
    filtros = FiltrosCompras(pagina=page, tamanio=size, busqueda=normalizar_busqueda(search))
    filas, total = await use_case.execute(filtros, tenant)
    pages = (total + size - 1) // size if total else 0
    return ListaAuditoriaOut(
        data=[FilaAuditoriaOut(**f) for f in filas], total=total, page=page, size=size, pages=pages
    )


@router.get("/catalogos/items", response_model=list[CatalogoItemOut])
async def catalogo_items(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[CatalogoItemsUseCase, Depends(get_catalogo_items)],
    search: str | None = Query(None),
    proveedor_id: int | None = Query(None),
) -> list[CatalogoItemOut]:
    filas = await use_case.execute(tenant, normalizar_busqueda(search), proveedor_id)
    return [
        CatalogoItemOut(**{**f, "precio_compra": str(f["precio_compra"]) if f["precio_compra"] is not None else None})
        for f in filas
    ]


@router.get("/catalogos/defaults", response_model=DefaultsProveedorOut)
async def catalogo_defaults(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[DefaultsProveedorCompraUseCase, Depends(get_defaults)],
    proveedor_id: int = Query(...),
) -> DefaultsProveedorOut:
    return DefaultsProveedorOut.de(await use_case.execute(tenant, proveedor_id))


@router.post("/vista-previa", response_model=VistaPreviaOut)
async def vista_previa(
    body: VistaPreviaIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[VistaPreviaCompraUseCase, Depends(get_vista_previa)],
) -> VistaPreviaOut:
    return VistaPreviaOut.de(await use_case.execute(body.a_entrada(), tenant))


@router.post("/", response_model=DetalleCompraOut, status_code=status.HTTP_201_CREATED)
async def crear_compra(
    body: CompraIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[CrearBorradorCompraUseCase, Depends(get_crear)],
    obtener: Annotated[ObtenerCompraUseCase, Depends(get_obtener)],
) -> DetalleCompraOut:
    creada = await use_case.execute(body.a_entrada(), tenant)
    return await _detalle(obtener, creada.id, tenant)


@router.get("/{compra_id}", response_model=DetalleCompraOut)
async def obtener_compra(
    compra_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerCompraUseCase, Depends(get_obtener)],
) -> DetalleCompraOut:
    return await _detalle(use_case, compra_id, tenant)


@router.put("/{compra_id}", response_model=DetalleCompraOut)
async def actualizar_compra(
    compra_id: int,
    body: CompraIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ActualizarBorradorCompraUseCase, Depends(get_actualizar)],
    obtener: Annotated[ObtenerCompraUseCase, Depends(get_obtener)],
) -> DetalleCompraOut:
    await use_case.execute(compra_id, body.a_entrada(), tenant)
    return await _detalle(obtener, compra_id, tenant)


@router.delete("/{compra_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_compra(
    compra_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[EliminarBorradorCompraUseCase, Depends(get_eliminar)],
) -> Response:
    await use_case.execute(compra_id, tenant)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/{compra_id}/detalles", response_model=DetalleCompraOut)
async def actualizar_detalles(
    compra_id: int,
    body: DetallesIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ActualizarDetallesCompraUseCase, Depends(get_detalles)],
    obtener: Annotated[ObtenerCompraUseCase, Depends(get_obtener)],
) -> DetalleCompraOut:
    await use_case.execute(compra_id, body.a_entrada(), tenant)
    return await _detalle(obtener, compra_id, tenant)


@router.post("/{compra_id}/procesar", response_model=DetalleCompraOut)
async def procesar_compra(
    compra_id: int,
    body: ProcesarIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ProcesarCompraUseCase, Depends(get_procesar)],
    obtener: Annotated[ObtenerCompraUseCase, Depends(get_obtener)],
) -> DetalleCompraOut:
    await use_case.execute(compra_id, body.a_entrada(), tenant)
    return await _detalle(obtener, compra_id, tenant)


@router.post("/{compra_id}/ingresar-stock", response_model=DetalleCompraOut)
async def ingresar_stock(
    compra_id: int,
    body: IngresarStockIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[IngresarStockCompraUseCase, Depends(get_ingresar)],
    obtener: Annotated[ObtenerCompraUseCase, Depends(get_obtener)],
) -> DetalleCompraOut:
    await use_case.execute(compra_id, [(l.item_id, l.bodega_id) for l in body.lineas], tenant)
    return await _detalle(obtener, compra_id, tenant)


@router.post("/{compra_id}/anular", response_model=DetalleCompraOut)
async def anular_compra(
    compra_id: int,
    body: AnularIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[AnularCompraUseCase, Depends(get_anular)],
    obtener: Annotated[ObtenerCompraUseCase, Depends(get_obtener)],
) -> DetalleCompraOut:
    await use_case.execute(compra_id, body.motivo, tenant)
    return await _detalle(obtener, compra_id, tenant)


@router.get("/{compra_id}/pdf")
async def pdf_de_compra(
    compra_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerCompraUseCase, Depends(get_obtener)],
    repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)],
) -> Response:
    detalle = await use_case.execute(compra_id, tenant)
    empresa = await repo.datos_empresa(tenant)
    return Response(
        content=pdf_compra(detalle, empresa),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="compra-{compra_id}.pdf"'},
    )


@router.get("/{compra_id}/retencion/pdf")
async def pdf_de_retencion(
    compra_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerCompraUseCase, Depends(get_obtener)],
    repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)],
) -> Response:
    detalle = await use_case.execute(compra_id, tenant)
    if not detalle.registro.retenciones:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="LA COMPRA NO TIENE RETENCIONES")
    empresa = await repo.datos_empresa(tenant)
    return Response(
        content=pdf_retencion(detalle, empresa),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="retencion-{compra_id}.pdf"'},
    )
