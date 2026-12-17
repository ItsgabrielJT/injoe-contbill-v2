"""Adaptador de pagos para notas de venta en compras: PAGOS APLICADOS de las cuotas, vía pagos.public."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notas_venta_compra.application.dto import ContextoTenant
from app.modules.notas_venta_compra.application.ports.repositorios import PagoAplicadoNota
from app.modules.pagos import public as pagos


class AdaptadorPagos:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def de_cuotas(self, tenant: ContextoTenant, cuota_ids: list[int]) -> list[PagoAplicadoNota]:
        filas = await pagos.pagos_de_cuotas(self.session, tenant, cuota_ids)
        return [
            PagoAplicadoNota(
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
