"""Composición de cobros: tenant del JWT, repositorio, adaptador de CxC y casos de uso."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.acceso.presentation.api.dependencies import get_payload_autenticado
from app.modules.cobros.application.dto import ContextoTenant
from app.modules.cobros.application.use_cases.cobros import (
    AnularCobroUseCase,
    CrearCobroUseCase,
    CuotasPendientesUseCase,
    ExportarCobrosUseCase,
    ListarAuditoriaCobrosUseCase,
    ListarCobrosUseCase,
    ObtenerCobroUseCase,
)
from app.modules.cobros.infrastructure.cuentas_por_cobrar_adapter import AdaptadorCuentasPorCobrar
from app.modules.cobros.infrastructure.persistence.repositories import SqlAlchemyCobrosRepositorio
from app.shared.domain.exceptions import SesionSinContexto
from app.shared.infrastructure.reloj import ahora as ahora_ecuador
from app.shared.infrastructure.reloj import hoy as hoy_ecuador


class RelojEcuador:
    def hoy(self) -> date:
        return hoy_ecuador()

    def ahora(self) -> datetime:
        return ahora_ecuador()


def get_tenant(payload: Annotated[dict, Depends(get_payload_autenticado)]) -> ContextoTenant:
    empresa_id = payload.get("empresa_id")
    punto_emision_id = payload.get("punto_emision_id")
    usuario_id = payload.get("sub")
    if empresa_id is None or punto_emision_id is None or usuario_id is None:
        raise SesionSinContexto()
    return ContextoTenant(
        empresa_id=int(empresa_id), punto_emision_id=int(punto_emision_id), usuario_id=int(usuario_id)
    )


async def get_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> SqlAlchemyCobrosRepositorio:
    return SqlAlchemyCobrosRepositorio(session)


async def get_cxc(session: Annotated[AsyncSession, Depends(get_db_session)]) -> AdaptadorCuentasPorCobrar:
    return AdaptadorCuentasPorCobrar(session)


async def get_crear(
    repo: Annotated[SqlAlchemyCobrosRepositorio, Depends(get_repo)],
    cxc: Annotated[AdaptadorCuentasPorCobrar, Depends(get_cxc)],
) -> CrearCobroUseCase:
    return CrearCobroUseCase(repo, cxc, RelojEcuador())


async def get_anular(
    repo: Annotated[SqlAlchemyCobrosRepositorio, Depends(get_repo)],
    cxc: Annotated[AdaptadorCuentasPorCobrar, Depends(get_cxc)],
) -> AnularCobroUseCase:
    return AnularCobroUseCase(repo, cxc, RelojEcuador())


async def get_listar(
    repo: Annotated[SqlAlchemyCobrosRepositorio, Depends(get_repo)],
    cxc: Annotated[AdaptadorCuentasPorCobrar, Depends(get_cxc)],
) -> ListarCobrosUseCase:
    return ListarCobrosUseCase(repo, cxc)


async def get_exportar(
    repo: Annotated[SqlAlchemyCobrosRepositorio, Depends(get_repo)],
    cxc: Annotated[AdaptadorCuentasPorCobrar, Depends(get_cxc)],
) -> ExportarCobrosUseCase:
    return ExportarCobrosUseCase(repo, cxc)


async def get_obtener(
    repo: Annotated[SqlAlchemyCobrosRepositorio, Depends(get_repo)],
    cxc: Annotated[AdaptadorCuentasPorCobrar, Depends(get_cxc)],
) -> ObtenerCobroUseCase:
    return ObtenerCobroUseCase(repo, cxc)


async def get_auditoria(repo: Annotated[SqlAlchemyCobrosRepositorio, Depends(get_repo)]) -> ListarAuditoriaCobrosUseCase:
    return ListarAuditoriaCobrosUseCase(repo)


async def get_pendientes(cxc: Annotated[AdaptadorCuentasPorCobrar, Depends(get_cxc)]) -> CuotasPendientesUseCase:
    return CuotasPendientesUseCase(cxc)
