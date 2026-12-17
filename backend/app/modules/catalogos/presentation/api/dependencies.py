from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.acceso.presentation.api.dependencies import get_payload_autenticado
from app.modules.catalogos.application.dto import ContextoTenant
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
from app.modules.catalogos.infrastructure.persistence.repositories import SqlAlchemyCatalogoRepository
from app.shared.domain.exceptions import SesionSinContexto


def get_tenant(payload: Annotated[dict, Depends(get_payload_autenticado)]) -> ContextoTenant:
    empresa_id = payload.get("empresa_id")
    punto_emision_id = payload.get("punto_emision_id")
    usuario_id = payload.get("sub")
    if empresa_id is None or punto_emision_id is None or usuario_id is None:
        raise SesionSinContexto()
    return ContextoTenant(empresa_id=int(empresa_id), punto_emision_id=int(punto_emision_id), usuario_id=int(usuario_id))


async def get_catalogo_repository(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SqlAlchemyCatalogoRepository:
    return SqlAlchemyCatalogoRepository(session)


async def get_listar_use_case(
    repository: Annotated[SqlAlchemyCatalogoRepository, Depends(get_catalogo_repository)],
) -> ListarCatalogoUseCase:
    return ListarCatalogoUseCase(repository)


async def get_listar_auditoria_use_case(
    repository: Annotated[SqlAlchemyCatalogoRepository, Depends(get_catalogo_repository)],
) -> ListarAuditoriaCatalogoUseCase:
    return ListarAuditoriaCatalogoUseCase(repository)


async def get_obtener_use_case(
    repository: Annotated[SqlAlchemyCatalogoRepository, Depends(get_catalogo_repository)],
) -> ObtenerCatalogoUseCase:
    return ObtenerCatalogoUseCase(repository)


async def get_crear_use_case(
    repository: Annotated[SqlAlchemyCatalogoRepository, Depends(get_catalogo_repository)],
) -> CrearCatalogoUseCase:
    return CrearCatalogoUseCase(repository)


async def get_actualizar_use_case(
    repository: Annotated[SqlAlchemyCatalogoRepository, Depends(get_catalogo_repository)],
) -> ActualizarCatalogoUseCase:
    return ActualizarCatalogoUseCase(repository)


async def get_cambiar_estado_use_case(
    repository: Annotated[SqlAlchemyCatalogoRepository, Depends(get_catalogo_repository)],
) -> CambiarEstadoCatalogoUseCase:
    return CambiarEstadoCatalogoUseCase(repository)


async def get_eliminar_use_case(
    repository: Annotated[SqlAlchemyCatalogoRepository, Depends(get_catalogo_repository)],
) -> EliminarCatalogoUseCase:
    return EliminarCatalogoUseCase(repository)


async def get_exportar_use_case(
    repository: Annotated[SqlAlchemyCatalogoRepository, Depends(get_catalogo_repository)],
) -> ExportarCatalogoUseCase:
    return ExportarCatalogoUseCase(repository)


async def get_listar_sustentos_use_case(
    repository: Annotated[SqlAlchemyCatalogoRepository, Depends(get_catalogo_repository)],
) -> ListarSustentosUseCase:
    return ListarSustentosUseCase(repository)


async def get_obtener_sustento_use_case(
    repository: Annotated[SqlAlchemyCatalogoRepository, Depends(get_catalogo_repository)],
) -> ObtenerSustentoUseCase:
    return ObtenerSustentoUseCase(repository)
