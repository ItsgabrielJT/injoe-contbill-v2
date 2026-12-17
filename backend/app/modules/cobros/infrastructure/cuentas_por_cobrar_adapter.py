"""Adaptador de cuentas por cobrar para cobros: usa solo cuentas_por_cobrar.public (nunca sus tablas)."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cobros.application.dto import ContextoTenant
from app.modules.cuentas_por_cobrar import public as cxc


class AdaptadorCuentasPorCobrar:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def bloquear(self, tenant: ContextoTenant, ids: list[int]) -> list:
        return await cxc.bloquear_cuotas(self._s, tenant, ids)

    async def consultar(self, tenant: ContextoTenant, ids: list[int]) -> list:
        return await cxc.consultar_cuotas(self._s, tenant, ids)

    async def abonar(self, tenant: ContextoTenant, asignaciones: list[tuple[int, Decimal]]) -> None:
        await cxc.abonar(self._s, tenant, asignaciones)

    async def devolver(self, tenant: ContextoTenant, asignaciones: list[tuple[int, Decimal]]) -> None:
        await cxc.devolver_abono(self._s, tenant, asignaciones)

    async def pendientes(self, tenant: ContextoTenant, cliente_id: int) -> list:
        return await cxc.cuotas_pendientes_cliente(self._s, tenant, cliente_id)
