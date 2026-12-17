"""Composición de cuentas por cobrar: tenant del JWT, repositorio, unidad de trabajo y casos de uso."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.acceso.presentation.api.dependencies import get_payload_autenticado
from app.modules.cuentas_por_cobrar.application.dto import ContextoTenant
from app.modules.cuentas_por_cobrar.application.use_cases.anteriores import (
    GenerarCuentasAnteriores,
    VistaPreviaCuentasAnteriores,
)
from app.modules.cuentas_por_cobrar.application.use_cases.consultas import (
    ExportarCuentasPorCobrar,
    ListarAuditoriaCuentasPorCobrar,
    ListarCambiosDocumento,
    ListarCuentasPorCobrar,
    ObtenerDocumentoCuentasPorCobrar,
)
from app.modules.cuentas_por_cobrar.application.use_cases.cronograma import EditarCronogramaDocumento
from app.modules.cuentas_por_cobrar.infrastructure.cobros_aplicados import CobrosDeCuotas
from app.modules.cuentas_por_cobrar.infrastructure.persistence.repositories import (
    SqlAlchemyCuentasPorCobrarRepositorio,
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
) -> SqlAlchemyCuentasPorCobrarRepositorio:
    return SqlAlchemyCuentasPorCobrarRepositorio(session)


async def get_unidad_de_trabajo(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> SqlAlchemyUnidadDeTrabajo:
    return SqlAlchemyUnidadDeTrabajo(session)


async def get_cobros_aplicados(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> CobrosDeCuotas:
    return CobrosDeCuotas(session)


async def get_listar_use_case(
    repo: Annotated[SqlAlchemyCuentasPorCobrarRepositorio, Depends(get_repositorio)],
) -> ListarCuentasPorCobrar:
    return ListarCuentasPorCobrar(repo, hoy)


async def get_exportar_use_case(
    repo: Annotated[SqlAlchemyCuentasPorCobrarRepositorio, Depends(get_repositorio)],
) -> ExportarCuentasPorCobrar:
    return ExportarCuentasPorCobrar(repo, hoy)


async def get_auditoria_use_case(
    repo: Annotated[SqlAlchemyCuentasPorCobrarRepositorio, Depends(get_repositorio)],
) -> ListarAuditoriaCuentasPorCobrar:
    return ListarAuditoriaCuentasPorCobrar(repo)


async def get_documento_use_case(
    repo: Annotated[SqlAlchemyCuentasPorCobrarRepositorio, Depends(get_repositorio)],
    cobros: Annotated[CobrosDeCuotas, Depends(get_cobros_aplicados)],
) -> ObtenerDocumentoCuentasPorCobrar:
    return ObtenerDocumentoCuentasPorCobrar(repo, cobros, hoy)


async def get_cambios_use_case(
    repo: Annotated[SqlAlchemyCuentasPorCobrarRepositorio, Depends(get_repositorio)],
) -> ListarCambiosDocumento:
    return ListarCambiosDocumento(repo)


async def get_cronograma_use_case(
    repo: Annotated[SqlAlchemyCuentasPorCobrarRepositorio, Depends(get_repositorio)],
    uow: Annotated[SqlAlchemyUnidadDeTrabajo, Depends(get_unidad_de_trabajo)],
) -> EditarCronogramaDocumento:
    return EditarCronogramaDocumento(repo, uow, ahora)


async def get_vista_previa_anteriores(
    repo: Annotated[SqlAlchemyCuentasPorCobrarRepositorio, Depends(get_repositorio)],
) -> VistaPreviaCuentasAnteriores:
    return VistaPreviaCuentasAnteriores(repo)


async def get_generar_anteriores(
    repo: Annotated[SqlAlchemyCuentasPorCobrarRepositorio, Depends(get_repositorio)],
    uow: Annotated[SqlAlchemyUnidadDeTrabajo, Depends(get_unidad_de_trabajo)],
) -> GenerarCuentasAnteriores:
    return GenerarCuentasAnteriores(repo, uow, ahora)
