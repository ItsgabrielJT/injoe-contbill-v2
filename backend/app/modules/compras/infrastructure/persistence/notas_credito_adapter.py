"""Adaptador de notas de crédito para compras: consulta las NC vigentes vía notas_credito_proveedor.public."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.compras.application.dto import ContextoTenant


class AdaptadorNotasCredito:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def vigentes(self, tenant: ContextoTenant, compra_id: int) -> list[str]:
        from app.modules.notas_credito_proveedor import public as notas_credito  # import diferido

        return await notas_credito.notas_vigentes_de_compra(self.session, tenant, compra_id)

    async def cantidades_devueltas(self, tenant: ContextoTenant, compra_item_ids: list[int]) -> dict[int, Decimal]:
        from app.modules.notas_credito_proveedor import public as notas_credito  # import diferido

        return await notas_credito.cantidades_devueltas(self.session, tenant, compra_item_ids)
