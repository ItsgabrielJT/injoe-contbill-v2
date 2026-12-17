"""Adaptador de CxP para notas de crédito: cuotas tipo COM de la compra y aplicación de saldo vía cuentas_por_pagar.public."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notas_credito_proveedor.application.dto import ContextoTenant
from app.modules.notas_credito_proveedor.application.ports.repositorios import CuotaNc

TIPO_DOCUMENTO_COMPRA = "COM"


class AdaptadorCuentasPorPagar:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    @staticmethod
    def _public():
        from app.modules.cuentas_por_pagar import public  # import diferido

        return public

    async def listar(self, tenant: ContextoTenant, compra_id: int) -> list[CuotaNc]:
        cuotas = await self._public().listar_cuotas(self.session, tenant, TIPO_DOCUMENTO_COMPRA, compra_id)
        return [
            CuotaNc(
                id=c.id,
                numero_cuota=c.numero_cuota,
                fecha_vencimiento=c.fecha_vencimiento,
                monto=c.monto,
                saldo=c.saldo,
                estado=c.estado,
            )
            for c in cuotas
        ]

    async def bloquear(self, tenant: ContextoTenant, cuota_ids: list[int]) -> list[CuotaNc]:
        if not cuota_ids:
            return []
        cuotas = await self._public().bloquear_cuotas(self.session, tenant, cuota_ids)
        return [
            CuotaNc(
                id=c.id,
                numero_cuota=c.numero_cuota,
                fecha_vencimiento=c.fecha_vencimiento,
                monto=c.monto,
                saldo=c.saldo,
                estado=c.estado,
            )
            for c in cuotas
        ]

    async def abonar(self, tenant: ContextoTenant, asignaciones: list[tuple[int, Decimal]]) -> None:
        if asignaciones:
            await self._public().abonar(self.session, tenant, asignaciones)

    async def devolver(self, tenant: ContextoTenant, asignaciones: list[tuple[int, Decimal]]) -> None:
        if asignaciones:
            await self._public().devolver_abono(self.session, tenant, asignaciones)
