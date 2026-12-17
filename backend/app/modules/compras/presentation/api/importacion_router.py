"""Endpoints de importación XML/RIDE y homologación de códigos de proveedor (se incluyen en el router de compras)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.datastructures import UploadFile

from app.core.database import get_db_session
from app.modules.compras.application.dto import ContextoTenant
from app.modules.compras.domain.exceptions import ArchivoExcedeLimite, ArchivoNoSoportado
from app.modules.compras.application.use_cases.compras import ObtenerCompraUseCase
from app.modules.compras.application.use_cases.importacion import (
    ConfirmarImportacionUseCase,
    EliminarHomologacionUseCase,
    ListarHomologacionesUseCase,
    PrevisualizarImportacionUseCase,
    ProveedorNuevoDatos,
)
from app.modules.compras.domain.importacion import LIMITE_ARCHIVO_BYTES, DatosComprobante, leer_ride, leer_xml, tipo_archivo
from app.modules.compras.infrastructure.persistence.importacion_repository import (
    ImportacionRepository,
    RepositorioCompraAtomico,
)
from app.modules.compras.presentation.api.dependencies import get_obtener, get_tenant, get_reloj
from app.modules.compras.presentation.api.importacion_schemas import (
    ConfirmarImportacionIn,
    HomologacionOut,
    VistaPreviaImportacionOut,
)
from app.modules.compras.presentation.api.schemas import DetalleCompraOut

router = APIRouter()


async def _crear_proveedor(session: AsyncSession, tenant: ContextoTenant, datos: ProveedorNuevoDatos) -> int:
    """Alta de proveedor con la API pública de proveedores: solo flush, se confirma con la compra."""
    from app.modules.proveedores import public as proveedores
    from app.modules.proveedores.application.dto import ContextoTenant as ContextoProveedores
    from app.modules.proveedores.application.dto import CrearProveedorCommand
    from app.modules.proveedores.domain.entities import TipoPersona

    proveedor = await proveedores.crear_proveedor(
        session,
        ContextoProveedores(empresa_id=tenant.empresa_id, punto_emision_id=tenant.punto_emision_id),
        CrearProveedorCommand(
            identificacion=datos.identificacion,
            nombres=datos.nombres,
            tipo_persona=TipoPersona(datos.tipo_persona),
            razon_social=datos.razon_social,
            direccion=datos.direccion,
            telefono=datos.telefono,
            correo=datos.correo,
        ),
    )
    return proveedor.id


MARGEN_MULTIPART_BYTES = 64 * 1024  # cabeceras y límites del formulario además del archivo


@router.post("/importar/previsualizar", response_model=VistaPreviaImportacionOut)
async def previsualizar_importacion(
    request: Request,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> VistaPreviaImportacionOut:
    # Se rechaza por cabecera antes de leer el cuerpo; el formulario se lee a mano para que esto ocurra primero.
    declarado = request.headers.get("content-length")
    if declarado is not None and declarado.isdigit() and int(declarado) > LIMITE_ARCHIVO_BYTES + MARGEN_MULTIPART_BYTES:
        raise ArchivoExcedeLimite()
    formulario = await request.form()
    archivo = formulario.get("archivo")
    if not isinstance(archivo, UploadFile):
        raise ArchivoNoSoportado()
    data = await archivo.read(LIMITE_ARCHIVO_BYTES + 1)
    formato = tipo_archivo(archivo.filename, data)
    datos: DatosComprobante = leer_xml(data) if formato == "XML" else leer_ride(data)
    repo = ImportacionRepository(session)
    resultado = await PrevisualizarImportacionUseCase(repo, repo.compras).execute(datos, tenant)
    return VistaPreviaImportacionOut.model_validate(resultado)


@router.post("/importar/confirmar", response_model=DetalleCompraOut, status_code=status.HTTP_201_CREATED)
async def confirmar_importacion(
    body: ConfirmarImportacionIn,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    obtener: Annotated[ObtenerCompraUseCase, Depends(get_obtener)],
) -> DetalleCompraOut:
    uc = ConfirmarImportacionUseCase(
        ImportacionRepository(session),
        RepositorioCompraAtomico(session),
        get_reloj(),
        session,
        lambda t, datos: _crear_proveedor(session, t, datos),
    )
    compra_id = await uc.execute(body.a_datos(), tenant)
    return DetalleCompraOut.de(await obtener.execute(compra_id, tenant))


@router.get("/homologaciones", response_model=list[HomologacionOut])
async def listar_homologaciones(
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
    proveedor_id: int | None = Query(None),
) -> list[HomologacionOut]:
    filas = await ListarHomologacionesUseCase(ImportacionRepository(session)).execute(tenant, proveedor_id)
    return [HomologacionOut(**fila) for fila in filas]


@router.delete("/homologaciones/{homologacion_id}", status_code=status.HTTP_204_NO_CONTENT)
async def eliminar_homologacion(
    homologacion_id: int,
    tenant: Annotated[ContextoTenant, Depends(get_tenant)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> Response:
    await EliminarHomologacionUseCase(ImportacionRepository(session), session).execute(tenant, homologacion_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
