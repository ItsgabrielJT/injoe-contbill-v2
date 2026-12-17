import math
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import BaseModel

from app.modules.catalogos.application.dto import ContextoTenant, ListarCatalogoQuery
from app.modules.catalogos.application.use_cases.catalogos import (
    ActualizarCatalogoUseCase,
    CambiarEstadoCatalogoUseCase,
    CrearCatalogoUseCase,
    EliminarCatalogoUseCase,
    ExportarCatalogoUseCase,
    ListarAuditoriaCatalogoUseCase,
    ListarCatalogoUseCase,
    ListarSustentosUseCase,
    ObtenerCatalogoUseCase,
    ObtenerSustentoUseCase,
)
from app.modules.catalogos.domain.entities import Catalogo, RegistroCatalogo, SustentoTributario
from app.modules.catalogos.presentation.api.dependencies import (
    get_actualizar_use_case,
    get_cambiar_estado_use_case,
    get_crear_use_case,
    get_eliminar_use_case,
    get_exportar_use_case,
    get_listar_auditoria_use_case,
    get_listar_sustentos_use_case,
    get_listar_use_case,
    get_obtener_sustento_use_case,
    get_obtener_use_case,
    get_tenant,
)
from app.modules.catalogos.presentation.api.consultas import condiciones_desde_query
from app.modules.catalogos.presentation.api.exportacion import MEDIA_TYPES, FormatoExportacion, generar_exportacion
from app.modules.catalogos.presentation.api.schemas import (
    BancoActualizar,
    BancoCrear,
    CuentaBancariaActualizar,
    CuentaBancariaCrear,
    FormaPagoActualizar,
    FormaPagoCrear,
    GrupoProveedorActualizar,
    GrupoProveedorCrear,
    TipoCreditoActualizar,
    TipoCreditoCrear,
    TipoRetencionActualizar,
    TipoRetencionCrear,
    registro_a_dict,
    sustento_a_dict,
)


def _listado(registros: list[RegistroCatalogo], total: int, page: int, size: int, mensaje: str) -> dict[str, Any]:
    return {
        "data": [registro_a_dict(registro) for registro in registros],
        "total": total,
        "page": page,
        "size": size,
        "pages": math.ceil(total / size) if size else 1,
        "message": mensaje,
    }


def _detalle(registro: RegistroCatalogo, mensaje: str) -> dict[str, Any]:
    return {"data": registro_a_dict(registro), "message": mensaje}


def crear_router_catalogo(
    catalogo: Catalogo,
    prefijo: str,
    etiqueta: str,
    nombre: str,
    esquema_crear: type[BaseModel],
    esquema_actualizar: type[BaseModel],
) -> APIRouter:
    router = APIRouter(prefix=prefijo, tags=[etiqueta])

    @router.get("/", response_model=None)
    async def listar(
        tenant: Annotated[ContextoTenant, Depends(get_tenant)],
        use_case: Annotated[ListarCatalogoUseCase, Depends(get_listar_use_case)],
        page: int = Query(1, ge=1),
        size: int = Query(10, ge=1, le=200),
        search: str | None = Query(None),
        activo: bool | None = Query(None),
        sort: str | None = Query(None),
        filters: str | None = Query(None),
    ) -> dict[str, Any]:
        query = ListarCatalogoQuery(
            page=page, size=size, search=search, activo=activo, orden=sort, condiciones=condiciones_desde_query(filters)
        )
        registros, total = await use_case.execute(catalogo, query, tenant)
        return _listado(registros, total, page, size, f"{nombre} obtenidos")

    @router.get("/auditoria", response_model=None)
    async def listar_auditoria(
        tenant: Annotated[ContextoTenant, Depends(get_tenant)],
        use_case: Annotated[ListarAuditoriaCatalogoUseCase, Depends(get_listar_auditoria_use_case)],
        page: int = Query(1, ge=1),
        size: int = Query(10, ge=1, le=200),
        search: str | None = Query(None),
        activo: bool | None = Query(None),
        sort: str | None = Query(None),
        filters: str | None = Query(None),
    ) -> dict[str, Any]:
        query = ListarCatalogoQuery(
            page=page, size=size, search=search, activo=activo, orden=sort, condiciones=condiciones_desde_query(filters)
        )
        registros, total = await use_case.execute(catalogo, query, tenant)
        return _listado(registros, total, page, size, f"Auditoría de {nombre.lower()}")

    @router.get("/exportar", response_model=None)
    async def exportar(
        tenant: Annotated[ContextoTenant, Depends(get_tenant)],
        use_case: Annotated[ExportarCatalogoUseCase, Depends(get_exportar_use_case)],
        formato: FormatoExportacion = Query(...),
        search: str | None = Query(None),
        activo: bool | None = Query(None),
        sort: str | None = Query(None),
        filters: str | None = Query(None),
    ) -> Response:
        query = ListarCatalogoQuery(
            search=search, activo=activo, orden=sort, condiciones=condiciones_desde_query(filters)
        )
        datos = await use_case.execute(catalogo, query, tenant)
        contenido = generar_exportacion(catalogo, formato, datos, query)
        return Response(
            content=contenido,
            media_type=MEDIA_TYPES[formato],
            headers={"Content-Disposition": f'attachment; filename="{prefijo.strip("/")}.{formato}"'},
        )

    @router.get("/{registro_id}", response_model=None)
    async def obtener(
        registro_id: int,
        tenant: Annotated[ContextoTenant, Depends(get_tenant)],
        use_case: Annotated[ObtenerCatalogoUseCase, Depends(get_obtener_use_case)],
    ) -> dict[str, Any]:
        registro = await use_case.execute(catalogo, registro_id, tenant)
        return _detalle(registro, f"{nombre} obtenido")

    @router.post("/", response_model=None, status_code=status.HTTP_201_CREATED)
    async def crear(
        request: esquema_crear,
        tenant: Annotated[ContextoTenant, Depends(get_tenant)],
        use_case: Annotated[CrearCatalogoUseCase, Depends(get_crear_use_case)],
    ) -> dict[str, Any]:
        registro = await use_case.execute(catalogo, request.model_dump(), tenant)
        return _detalle(registro, f"{nombre} creado")

    @router.put("/{registro_id}", response_model=None)
    async def actualizar(
        registro_id: int,
        request: esquema_actualizar,
        tenant: Annotated[ContextoTenant, Depends(get_tenant)],
        use_case: Annotated[ActualizarCatalogoUseCase, Depends(get_actualizar_use_case)],
    ) -> dict[str, Any]:
        registro = await use_case.execute(catalogo, registro_id, request.model_dump(), tenant)
        return _detalle(registro, f"{nombre} actualizado")

    @router.delete("/{registro_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def eliminar(
        registro_id: int,
        tenant: Annotated[ContextoTenant, Depends(get_tenant)],
        use_case: Annotated[EliminarCatalogoUseCase, Depends(get_eliminar_use_case)],
    ) -> Response:
        await use_case.execute(catalogo, registro_id, tenant)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @router.patch("/{registro_id}/activar", response_model=None)
    async def activar(
        registro_id: int,
        tenant: Annotated[ContextoTenant, Depends(get_tenant)],
        use_case: Annotated[CambiarEstadoCatalogoUseCase, Depends(get_cambiar_estado_use_case)],
    ) -> dict[str, Any]:
        registro = await use_case.execute(catalogo, registro_id, True, tenant)
        return _detalle(registro, f"{nombre} activado")

    @router.patch("/{registro_id}/desactivar", response_model=None)
    async def desactivar(
        registro_id: int,
        tenant: Annotated[ContextoTenant, Depends(get_tenant)],
        use_case: Annotated[CambiarEstadoCatalogoUseCase, Depends(get_cambiar_estado_use_case)],
    ) -> dict[str, Any]:
        registro = await use_case.execute(catalogo, registro_id, False, tenant)
        return _detalle(registro, f"{nombre} desactivado")

    return router


tipos_credito_router = crear_router_catalogo(
    Catalogo.TIPOS_CREDITO, "/tipos-credito", "catálogos", "Tipo de crédito", TipoCreditoCrear, TipoCreditoActualizar
)
grupos_proveedor_router = crear_router_catalogo(
    Catalogo.GRUPOS_PROVEEDOR, "/grupos-proveedor", "catálogos", "Grupo de proveedor", GrupoProveedorCrear, GrupoProveedorActualizar
)
bancos_router = crear_router_catalogo(Catalogo.BANCOS, "/bancos", "catálogos", "Banco", BancoCrear, BancoActualizar)
cuentas_bancarias_router = crear_router_catalogo(
    Catalogo.CUENTAS_BANCARIAS, "/cuentas-bancarias", "catálogos", "Cuenta bancaria", CuentaBancariaCrear, CuentaBancariaActualizar
)
tipos_retencion_router = crear_router_catalogo(
    Catalogo.TIPOS_RETENCION, "/tipos-retencion", "catálogos", "Tipo de retención", TipoRetencionCrear, TipoRetencionActualizar
)

formas_pago_catalogo_router = crear_router_catalogo(
    Catalogo.FORMAS_PAGO, "/catalogos/formas-pago", "catálogos", "Forma de pago", FormaPagoCrear, FormaPagoActualizar
)

sustentos_router = APIRouter(prefix="/sustentos-tributarios", tags=["catálogos"])


@sustentos_router.get("/", response_model=None)
async def listar_sustentos(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ListarSustentosUseCase, Depends(get_listar_sustentos_use_case)],
    page: int = Query(1, ge=1),
    size: int = Query(10, ge=1, le=200),
    search: str | None = Query(None),
    activo: bool | None = Query(None),
) -> dict[str, Any]:
    del tenant
    query = ListarCatalogoQuery(page=page, size=size, search=search, activo=activo)
    sustentos, total = await use_case.execute(query)
    return {
        "data": [sustento_a_dict(item) for item in sustentos],
        "total": total,
        "page": page,
        "size": size,
        "pages": math.ceil(total / size) if size else 1,
        "message": "Sustentos tributarios obtenidos",
    }


@sustentos_router.get("/{sustento_id}", response_model=None)
async def obtener_sustento(
    sustento_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    use_case: Annotated[ObtenerSustentoUseCase, Depends(get_obtener_sustento_use_case)],
) -> dict[str, Any]:
    del tenant
    sustento: SustentoTributario = await use_case.execute(sustento_id)
    return {"data": sustento_a_dict(sustento), "message": "Sustento tributario obtenido"}
