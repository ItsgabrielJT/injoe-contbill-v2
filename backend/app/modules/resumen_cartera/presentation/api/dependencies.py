"""Dependencias del resumen de cartera: tenant del JWT, sesión y filtros."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.acceso.presentation.api.dependencies import get_payload_autenticado
from app.modules.resumen_cartera.application.dto import ContextoTenant, FiltrosResumen
from app.shared.application.paginacion import normalizar_busqueda
from app.shared.domain.exceptions import SesionSinContexto
from app.shared.infrastructure.filtros.dependencias import parametro_filtros
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro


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


def get_filtros(
    condiciones: Annotated[list[CondicionFiltro], Depends(parametro_filtros)],
    search: Annotated[str | None, Query(max_length=200)] = None,
    sort: Annotated[str | None, Query(max_length=64)] = None,
    solo_con_saldo: bool = True,
) -> FiltrosResumen:
    return FiltrosResumen(
        busqueda=normalizar_busqueda(search),
        orden=sort,
        solo_con_saldo=solo_con_saldo,
        condiciones=tuple(condiciones),
    )


SesionDep = Annotated[AsyncSession, Depends(get_db_session)]
TenantDep = Annotated[ContextoTenant, Depends(get_tenant)]
FiltrosDep = Annotated[FiltrosResumen, Depends(get_filtros)]
