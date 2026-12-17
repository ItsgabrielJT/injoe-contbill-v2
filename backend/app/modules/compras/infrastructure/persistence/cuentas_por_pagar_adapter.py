"""Adaptador de CxP para compras. Usa cuentas_por_pagar.public (lo construye otro agente).

El import es diferido para que compras cargue aunque el módulo de cuentas por pagar aún no exista.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.compras.application.dto import ContextoTenant
from app.modules.compras.application.ports.repositorios import CuotaCompra

TIPO_DOCUMENTO_COMPRA = "COM"


class AdaptadorCuentasPorPagar:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    @staticmethod
    def _public():
        from app.modules.cuentas_por_pagar import public  # import diferido

        return public

    async def crear_cuotas(
        self,
        tenant: ContextoTenant,
        *,
        proveedor_id: int,
        documento_id: int,
        total: Decimal,
        fecha_emision: date,
        fecha_base: date,
        cuotas: int,
        periodicidad: str,
        retencion: Decimal,
    ) -> None:
        await self._public().crear_cuotas(
            self.session,
            tenant,
            proveedor_id=proveedor_id,
            tipo_documento=TIPO_DOCUMENTO_COMPRA,
            documento_id=documento_id,
            total=total,
            fecha_emision=fecha_emision,
            fecha_base=fecha_base,
            cuotas=cuotas,
            periodicidad=periodicidad,
            retencion=retencion,
        )

    async def listar_cuotas(self, tenant: ContextoTenant, documento_id: int) -> list[CuotaCompra]:
        cuotas = await self._public().listar_cuotas(self.session, tenant, TIPO_DOCUMENTO_COMPRA, documento_id)
        return [
            CuotaCompra(
                id=c.id,
                numero_cuota=c.numero_cuota,
                fecha_emision=c.fecha_emision,
                fecha_vencimiento=c.fecha_vencimiento,
                monto=c.monto,
                retencion=c.retencion,
                pagado=c.pagado,
                saldo=c.saldo,
                estado=c.estado,
            )
            for c in cuotas
        ]

    async def tiene_abonos(self, tenant: ContextoTenant, documento_id: int) -> bool:
        return await self._public().tiene_abonos(self.session, tenant, TIPO_DOCUMENTO_COMPRA, documento_id)

    async def anular_cuotas(self, tenant: ContextoTenant, documento_id: int) -> None:
        await self._public().anular_cuotas(self.session, tenant, TIPO_DOCUMENTO_COMPRA, documento_id)

    async def recalcular_retencion(self, tenant: ContextoTenant, documento_id: int, retencion: Decimal) -> None:
        await self._public().recalcular_retencion(self.session, tenant, TIPO_DOCUMENTO_COMPRA, documento_id, retencion)
