"""Composición de pagos: tenant del JWT, repositorio, adaptador de CxP y casos de uso."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.acceso.presentation.api.dependencies import get_payload_autenticado
from app.modules.pagos.application.dto import ContextoTenant
from app.modules.pagos.application.use_cases.pagos import (
    AnularPagoUseCase,
    CrearPagoUseCase,
    CuotasPendientesUseCase,
    ExportarPagosUseCase,
    ListarAuditoriaPagosUseCase,
    ListarPagosUseCase,
    ObtenerPagoUseCase,
)
from app.modules.pagos.infrastructure.cuentas_por_pagar_adapter import AdaptadorCuentasPorPagar
from app.modules.pagos.infrastructure.persistence.repositories import SqlAlchemyPagosRepositorio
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


async def get_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> SqlAlchemyPagosRepositorio:
    return SqlAlchemyPagosRepositorio(session)


async def get_cxp(session: Annotated[AsyncSession, Depends(get_db_session)]) -> AdaptadorCuentasPorPagar:
    return AdaptadorCuentasPorPagar(session)


async def get_crear(
    repo: Annotated[SqlAlchemyPagosRepositorio, Depends(get_repo)],
    cxp: Annotated[AdaptadorCuentasPorPagar, Depends(get_cxp)],
) -> CrearPagoUseCase:
    return CrearPagoUseCase(repo, cxp, RelojEcuador())


async def get_anular(
    repo: Annotated[SqlAlchemyPagosRepositorio, Depends(get_repo)],
    cxp: Annotated[AdaptadorCuentasPorPagar, Depends(get_cxp)],
) -> AnularPagoUseCase:
    return AnularPagoUseCase(repo, cxp, RelojEcuador())


async def get_listar(
    repo: Annotated[SqlAlchemyPagosRepositorio, Depends(get_repo)],
    cxp: Annotated[AdaptadorCuentasPorPagar, Depends(get_cxp)],
) -> ListarPagosUseCase:
    return ListarPagosUseCase(repo, cxp)


async def get_exportar(
    repo: Annotated[SqlAlchemyPagosRepositorio, Depends(get_repo)],
    cxp: Annotated[AdaptadorCuentasPorPagar, Depends(get_cxp)],
) -> ExportarPagosUseCase:
    return ExportarPagosUseCase(repo, cxp)


async def get_obtener(
    repo: Annotated[SqlAlchemyPagosRepositorio, Depends(get_repo)],
    cxp: Annotated[AdaptadorCuentasPorPagar, Depends(get_cxp)],
) -> ObtenerPagoUseCase:
    return ObtenerPagoUseCase(repo, cxp)


async def get_auditoria(repo: Annotated[SqlAlchemyPagosRepositorio, Depends(get_repo)]) -> ListarAuditoriaPagosUseCase:
    return ListarAuditoriaPagosUseCase(repo)


async def get_pendientes(cxp: Annotated[AdaptadorCuentasPorPagar, Depends(get_cxp)]) -> CuotasPendientesUseCase:
    return CuotasPendientesUseCase(cxp)
