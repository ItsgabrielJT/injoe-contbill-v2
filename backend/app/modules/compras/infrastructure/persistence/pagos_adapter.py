"""Adaptador de pagos para compras: PAGOS APLICADOS de las cuotas de la compra, vía pagos.public."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.compras.application.dto import ContextoTenant
from app.modules.compras.application.ports.repositorios import PagoAplicadoCompra
from app.modules.pagos import public as pagos


class AdaptadorPagos:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def de_cuotas(self, tenant: ContextoTenant, cuota_ids: list[int]) -> list[PagoAplicadoCompra]:
        filas = await pagos.pagos_de_cuotas(self.session, tenant, cuota_ids)
        return [
            PagoAplicadoCompra(
                cuota_id=f.cuota_id,
                pago_id=f.pago_id,
                referencia=f"PAGO {f.numero:09d}",
                numero=f.numero,
                numero_cuota=f.numero_cuota,
                fecha=f.fecha,
                monto=f.monto,
                estado=f.estado,
            )
            for f in filas
        ]
