"""Consultas de lectura de comprobantes recibidos: listado, detalle, eventos, emisores sin registrar y jobs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.comprobantes_recibidos.domain.exceptions import ComprobanteNoEncontrado, JobNoEncontrado
from app.modules.comprobantes_recibidos.domain.reglas import tipo_identificacion
from app.modules.comprobantes_recibidos.infrastructure.persistence.models import (
    ComprobanteRecibidoImportJobLineaModel,
    ComprobanteRecibidoImportJobModel,
)
from app.modules.comprobantes_recibidos.infrastructure.persistence.repositorio import (
    FilaListado,
    FiltrosListado,
    RepositorioComprobantes,
)
from app.modules.comprobantes_recibidos.infrastructure.persistence.repositorio_jobs import RepositorioJobs
from app.modules.compras.application.dto import ContextoTenant


@dataclass(frozen=True)
class DetalleComprobante:
    fila: FilaListado
    creado_por_nombre: str | None
    items: list[tuple]


async def listar(session: AsyncSession, tenant: ContextoTenant, filtros: FiltrosListado) -> tuple[list[FilaListado], int]:
    return await RepositorioComprobantes(session).listar(tenant.empresa_id, tenant.punto_emision_id, filtros)


async def detalle(session: AsyncSession, tenant: ContextoTenant, comprobante_id: int) -> DetalleComprobante:
    repo = RepositorioComprobantes(session)
    fila = await repo.detalle(tenant.empresa_id, tenant.punto_emision_id, comprobante_id)
    if fila is None:
        raise ComprobanteNoEncontrado()
    return DetalleComprobante(
        fila=fila,
        creado_por_nombre=await repo.nombre_usuario(fila.comprobante.creado_por),
        items=await repo.items_con_referencias(comprobante_id),
    )


async def eventos(
    session: AsyncSession, tenant: ContextoTenant, *, fecha_desde: date | None, fecha_hasta: date | None, page: int, size: int
) -> tuple[list[tuple[Any, str | None]], int]:
    return await RepositorioComprobantes(session).eventos(
        tenant.empresa_id, tenant.punto_emision_id, fecha_desde=fecha_desde, fecha_hasta=fecha_hasta, page=page, size=size
    )


async def emisores_no_registrados(session: AsyncSession, tenant: ContextoTenant) -> list[dict[str, Any]]:
    filas = await RepositorioComprobantes(session).emisores_no_registrados(tenant.empresa_id, tenant.punto_emision_id)
    return [
        {
            "identificacion": ruc,
            "tipo_identificacion": tipo_identificacion(ruc),
            "razon_social": razon,
            "direccion": direccion,
            "cantidad_comprobantes": cantidad,
        }
        for ruc, razon, direccion, cantidad in filas
    ]


async def job(session: AsyncSession, tenant: ContextoTenant, job_id: int) -> tuple[ComprobanteRecibidoImportJobModel, list[ComprobanteRecibidoImportJobLineaModel]]:
    jobs = RepositorioJobs(session)
    registro = await jobs.obtener(tenant.empresa_id, tenant.punto_emision_id, job_id)
    if registro is None:
        raise JobNoEncontrado()
    return registro, await jobs.lineas_error(registro.id)


async def jobs_activos(session: AsyncSession, tenant: ContextoTenant) -> list[ComprobanteRecibidoImportJobModel]:
    return await RepositorioJobs(session).activos_de_empresa(tenant.empresa_id, tenant.punto_emision_id)
