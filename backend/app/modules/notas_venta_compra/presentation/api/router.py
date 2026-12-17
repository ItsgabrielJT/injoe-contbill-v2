from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status

from app.modules.notas_venta_compra.application.dto import ContextoTenant
from app.modules.notas_venta_compra.application.ports.repositorios import FiltrosNotas
from app.modules.notas_venta_compra.application.use_cases.notas import (
    ActualizarBorradorNotaUseCase,
    ActualizarDetallesNotaUseCase,
    AnularNotaUseCase,
    CatalogoItemsNotasUseCase,
    CrearBorradorNotaUseCase,
    EliminarBorradorNotaUseCase,
    ExportarNotasUseCase,
    IngresarStockNotaUseCase,
    ListarAuditoriaNotasUseCase,
    ListarNotasUseCase,
    ObtenerNotaUseCase,
    ProcesarNotaUseCase,
    VistaPreviaNotaUseCase,
)
from app.modules.notas_venta_compra.infrastructure.documentos import exportar_listado, pdf_nota
from app.modules.notas_venta_compra.infrastructure.persistence.repositories import SqlAlchemyNotaRepository
from app.modules.notas_venta_compra.presentation.api.dependencies import (
    get_actualizar,
    get_anular,
    get_auditoria,
    get_catalogo_items,
    get_crear,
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
from app.modules.notas_venta_compra.presentation.api.schemas import (
    AnularIn,
    CatalogoItemOut,
    DetallesIn,
    DetalleNotaOut,
    FilaAuditoriaOut,
    FilaNotaOut,
    IngresarStockIn,
    ListaAuditoriaOut,
    ListaNotasOut,
    NotaIn,
    ProcesarIn,
    TotalesListadoOut,
    VistaPreviaIn,
    VistaPreviaOut,
)
from app.shared.application.paginacion import TAMANIO_PAGINA_MAXIMO, normalizar_busqueda, parsear_orden
from app.shared.infrastructure.filtros.dependencias import parametro_filtros
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro

router = APIRouter(prefix="/notas-venta-compra", tags=["notas-venta-compra"])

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
    emision_desde: date | None,
    emision_hasta: date | None,
) -> FiltrosNotas:
    return FiltrosNotas(
        pagina=page,
        tamanio=size,
        busqueda=normalizar_busqueda(search),
        estado=estado,
        proveedor_id=proveedor_id,
        emision_desde=emision_desde,
        emision_hasta=emision_hasta,
        condiciones=tuple(condiciones),
        orden=_orden(sort),
    )


async def _detalle(use_case: ObtenerNotaUseCase, nota_id: int, tenant: ContextoTenant) -> DetalleNotaOut:
    return DetalleNotaOut.de(await use_case.execute(nota_id, tenant))


# Rutas fijas antes de /{nota_id} para que no las capture el parámetro.


@router.get("/", response_model=ListaNotasOut)
async def listar_notas(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ListarNotasUseCase, Depends(get_listar)],
    condiciones: Annotated[list[CondicionFiltro], Depends(parametro_filtros)],
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=TAMANIO_PAGINA_MAXIMO),
    search: str | None = Query(None),
    sort: str | None = Query(None),
    estado: str | None = Query(None, pattern="^(BORRADOR|PROCESADA|ANULADA)$"),
    proveedor_id: int | None = Query(None),
    emision_desde: date | None = Query(None),
    emision_hasta: date | None = Query(None),
) -> ListaNotasOut:
    filtros = _filtros(condiciones, page, size, search, sort, estado, proveedor_id, emision_desde, emision_hasta)
    elementos, total, totales = await use_case.execute(filtros, tenant)
    paginas = (total + size - 1) // size if total else 0
    return ListaNotasOut(
        data=[FilaNotaOut.de(e) for e in elementos],
        total=total,
        page=page,
        size=size,
        pages=paginas,
        totales=TotalesListadoOut.de(totales),
    )


@router.get("/exportar")
async def exportar_notas(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ExportarNotasUseCase, Depends(get_exportar)],
    condiciones: Annotated[list[CondicionFiltro], Depends(parametro_filtros)],
    formato: Literal["xlsx", "pdf"] = Query(...),
    search: str | None = Query(None),
    estado: str | None = Query(None, pattern="^(BORRADOR|PROCESADA|ANULADA)$"),
    proveedor_id: int | None = Query(None),
    emision_desde: date | None = Query(None),
    emision_hasta: date | None = Query(None),
) -> Response:
    filtros = _filtros(condiciones, 1, EXPORTAR_MAXIMO, search, None, estado, proveedor_id,
                       emision_desde, emision_hasta)
    filas, totales, empresa, usuario = await use_case.execute(filtros, tenant)
    resumen = []
    if estado:
        resumen.append(f"ESTADO: {estado}")
    if emision_desde or emision_hasta:
        resumen.append(f"EMISIÓN: {emision_desde or ''} A {emision_hasta or ''}")
    contenido = exportar_listado(formato, filas, totales, empresa, usuario, " · ".join(resumen) or None)
    medio = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" if formato == "xlsx" else "application/pdf"
    )
    return Response(
        content=contenido,
        media_type=medio,
        headers={"Content-Disposition": f'attachment; filename="notas-venta-compra.{formato}"'},
    )


@router.get("/auditoria", response_model=ListaAuditoriaOut)
async def auditoria_notas(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ListarAuditoriaNotasUseCase, Depends(get_auditoria)],
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=TAMANIO_PAGINA_MAXIMO),
    search: str | None = Query(None),
) -> ListaAuditoriaOut:
    filtros = FiltrosNotas(pagina=page, tamanio=size, busqueda=normalizar_busqueda(search))
    filas, total = await use_case.execute(filtros, tenant)
    pages = (total + size - 1) // size if total else 0
    return ListaAuditoriaOut(
        data=[FilaAuditoriaOut(**f) for f in filas], total=total, page=page, size=size, pages=pages
    )


@router.get("/catalogos/items", response_model=list[CatalogoItemOut])
async def catalogo_items(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[CatalogoItemsNotasUseCase, Depends(get_catalogo_items)],
    search: str | None = Query(None),
    proveedor_id: int | None = Query(None),
) -> list[CatalogoItemOut]:
    filas = await use_case.execute(tenant, normalizar_busqueda(search), proveedor_id)
    return [
        CatalogoItemOut(**{**f, "precio_compra": str(f["precio_compra"]) if f["precio_compra"] is not None else None})
        for f in filas
    ]


@router.post("/vista-previa", response_model=VistaPreviaOut)
async def vista_previa(
    body: VistaPreviaIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[VistaPreviaNotaUseCase, Depends(get_vista_previa)],
) -> VistaPreviaOut:
    return VistaPreviaOut.de(await use_case.execute(body.a_entrada(), tenant))


@router.post("/", response_model=DetalleNotaOut, status_code=status.HTTP_201_CREATED)
async def crear_nota(
    body: NotaIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[CrearBorradorNotaUseCase, Depends(get_crear)],
    obtener: Annotated[ObtenerNotaUseCase, Depends(get_obtener)],
) -> DetalleNotaOut:
    creada = await use_case.execute(body.a_entrada(), tenant)
    return await _detalle(obtener, creada.id, tenant)


@router.get("/{nota_id}", response_model=DetalleNotaOut)
async def obtener_nota(
    nota_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerNotaUseCase, Depends(get_obtener)],
) -> DetalleNotaOut:
    return await _detalle(use_case, nota_id, tenant)


@router.put("/{nota_id}", response_model=DetalleNotaOut)
async def actualizar_nota(
    nota_id: int,
    body: NotaIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ActualizarBorradorNotaUseCase, Depends(get_actualizar)],
    obtener: Annotated[ObtenerNotaUseCase, Depends(get_obtener)],
) -> DetalleNotaOut:
    await use_case.execute(nota_id, body.a_entrada(), tenant)
    return await _detalle(obtener, nota_id, tenant)


@router.delete("/{nota_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_nota(
    nota_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[EliminarBorradorNotaUseCase, Depends(get_eliminar)],
) -> Response:
    await use_case.execute(nota_id, tenant)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/{nota_id}/detalles", response_model=DetalleNotaOut)
async def actualizar_detalles(
    nota_id: int,
    body: DetallesIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ActualizarDetallesNotaUseCase, Depends(get_detalles)],
    obtener: Annotated[ObtenerNotaUseCase, Depends(get_obtener)],
) -> DetalleNotaOut:
    await use_case.execute(nota_id, body.a_entrada(), tenant)
    return await _detalle(obtener, nota_id, tenant)


@router.post("/{nota_id}/procesar", response_model=DetalleNotaOut)
async def procesar_nota(
    nota_id: int,
    body: ProcesarIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ProcesarNotaUseCase, Depends(get_procesar)],
    obtener: Annotated[ObtenerNotaUseCase, Depends(get_obtener)],
) -> DetalleNotaOut:
    await use_case.execute(nota_id, body.a_entrada(), tenant)
    return await _detalle(obtener, nota_id, tenant)


@router.post("/{nota_id}/ingresar-stock", response_model=DetalleNotaOut)
async def ingresar_stock(
    nota_id: int,
    body: IngresarStockIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[IngresarStockNotaUseCase, Depends(get_ingresar)],
    obtener: Annotated[ObtenerNotaUseCase, Depends(get_obtener)],
) -> DetalleNotaOut:
    await use_case.execute(nota_id, [(l.item_id, l.bodega_id) for l in body.lineas], tenant)
    return await _detalle(obtener, nota_id, tenant)


@router.post("/{nota_id}/anular", response_model=DetalleNotaOut)
async def anular_nota(
    nota_id: int,
    body: AnularIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[AnularNotaUseCase, Depends(get_anular)],
    obtener: Annotated[ObtenerNotaUseCase, Depends(get_obtener)],
) -> DetalleNotaOut:
    await use_case.execute(nota_id, body.motivo, tenant)
    return await _detalle(obtener, nota_id, tenant)


@router.get("/{nota_id}/pdf")
async def pdf_de_nota(
    nota_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerNotaUseCase, Depends(get_obtener)],
    repo: Annotated[SqlAlchemyNotaRepository, Depends(get_repo)],
) -> Response:
    detalle = await use_case.execute(nota_id, tenant)
    empresa = await repo.datos_empresa(tenant)
    return Response(
        content=pdf_nota(detalle, empresa),
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="nota-venta-compra-{nota_id}.pdf"'},
    )
