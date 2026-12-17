"""Composición de cuentas por pagar: tenant del JWT, repositorio, unidad de trabajo y casos de uso."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.acceso.presentation.api.dependencies import get_payload_autenticado
from app.modules.cuentas_por_pagar.application.dto import ContextoTenant
from app.modules.cuentas_por_pagar.application.use_cases.consultas import (
    ExportarCuentasPorPagar,
    ListarAuditoriaCuentasPorPagar,
    ListarCambiosDocumento,
    ListarCuentasPorPagar,
    ObtenerDocumentoCuentasPorPagar,
)
from app.modules.cuentas_por_pagar.application.use_cases.cronograma import EditarCronogramaDocumento
from app.modules.cuentas_por_pagar.infrastructure.pagos_aplicados import PagosAplicadosPagos
from app.modules.cuentas_por_pagar.infrastructure.persistence.repositories import (
    SqlAlchemyCuentasPorPagarRepositorio,
    SqlAlchemyUnidadDeTrabajo,
)
from app.shared.domain.exceptions import SesionSinContexto
from app.shared.infrastructure.reloj import ahora, hoy


def get_tenant(payload: Annotated[dict, Depends(get_payload_autenticado)]) -> ContextoTenant:
    empresa_id = payload.get("empresa_id")
    punto_emision_id = payload.get("punto_emision_id")
    usuario_id = payload.get("sub")
    if empresa_id is None or punto_emision_id is None or usuario_id is None:
        raise SesionSinContexto()
    return ContextoTenant(
        empresa_id=int(empresa_id),
        punto_emision_id=int(punto_emision_id),
        usuario_id=int(usuario_id),
    )


async def get_repositorio(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SqlAlchemyCuentasPorPagarRepositorio:
    return SqlAlchemyCuentasPorPagarRepositorio(session)


async def get_unidad_de_trabajo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SqlAlchemyUnidadDeTrabajo:
    return SqlAlchemyUnidadDeTrabajo(session)


def get_pagos_aplicados(session: Annotated[AsyncSession, Depends(get_db_session)]) -> PagosAplicadosPagos:
    return PagosAplicadosPagos(session)


async def get_listar_use_case(
    repo: Annotated[SqlAlchemyCuentasPorPagarRepositorio, Depends(get_repositorio)],
) -> ListarCuentasPorPagar:
    return ListarCuentasPorPagar(repo, hoy)


async def get_exportar_use_case(
    repo: Annotated[SqlAlchemyCuentasPorPagarRepositorio, Depends(get_repositorio)],
) -> ExportarCuentasPorPagar:
    return ExportarCuentasPorPagar(repo, hoy)


async def get_auditoria_use_case(
    repo: Annotated[SqlAlchemyCuentasPorPagarRepositorio, Depends(get_repositorio)],
) -> ListarAuditoriaCuentasPorPagar:
    return ListarAuditoriaCuentasPorPagar(repo)


async def get_documento_use_case(
    repo: Annotated[SqlAlchemyCuentasPorPagarRepositorio, Depends(get_repositorio)],
    pagos: Annotated[PagosAplicadosPagos, Depends(get_pagos_aplicados)],
) -> ObtenerDocumentoCuentasPorPagar:
    return ObtenerDocumentoCuentasPorPagar(repo, pagos, hoy)


async def get_cambios_use_case(
    repo: Annotated[SqlAlchemyCuentasPorPagarRepositorio, Depends(get_repositorio)],
) -> ListarCambiosDocumento:
    return ListarCambiosDocumento(repo)


async def get_cronograma_use_case(
    repo: Annotated[SqlAlchemyCuentasPorPagarRepositorio, Depends(get_repositorio)],
    uow: Annotated[SqlAlchemyUnidadDeTrabajo, Depends(get_unidad_de_trabajo)],
) -> EditarCronogramaDocumento:
    return EditarCronogramaDocumento(repo, uow, ahora)
