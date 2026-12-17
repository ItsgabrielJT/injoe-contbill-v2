"""Adaptador de cuentas por pagar para pagos: usa solo cuentas_por_pagar.public (nunca sus tablas)."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cuentas_por_pagar import public as cxp
from app.modules.pagos.application.dto import ContextoTenant


class AdaptadorCuentasPorPagar:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def bloquear(self, tenant: ContextoTenant, ids: list[int]) -> list:
        return await cxp.bloquear_cuotas(self._s, tenant, ids)

    async def consultar(self, tenant: ContextoTenant, ids: list[int]) -> list:
        return await cxp.consultar_cuotas(self._s, tenant, ids)

    async def abonar(self, tenant: ContextoTenant, asignaciones: list[tuple[int, Decimal]]) -> None:
        await cxp.abonar(self._s, tenant, asignaciones)

    async def devolver(self, tenant: ContextoTenant, asignaciones: list[tuple[int, Decimal]]) -> None:
        await cxp.devolver_abono(self._s, tenant, asignaciones)

    async def pendientes(self, tenant: ContextoTenant, proveedor_id: int) -> list:
        return await cxp.cuotas_pendientes_proveedor(self._s, tenant, proveedor_id)
