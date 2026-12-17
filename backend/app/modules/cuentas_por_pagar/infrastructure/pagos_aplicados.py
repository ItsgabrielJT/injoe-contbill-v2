"""Pagos aplicados a cuotas: lee de pagos.public (PAGOS APLICADOS del detalle de CxP)."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cuentas_por_pagar.application.dto import ContextoTenant
from app.modules.cuentas_por_pagar.application.views import PagoAplicado
from app.modules.cuentas_por_pagar import public as cxp_public
from app.modules.pagos import public as pagos


class PagosAplicadosPagos:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def de_cuotas(self, tenant: ContextoTenant, cuota_ids: Sequence[int]) -> list[PagoAplicado]:
        from app.modules.notas_credito_proveedor import public as notas_credito  # import diferido

        filas = await pagos.pagos_de_cuotas(self._s, tenant, list(cuota_ids))
        resultado = [
            PagoAplicado(
                cuota_id=f.cuota_id,
                referencia=f"PAGO {f.numero:09d}",
                fecha=f.fecha,
                monto=f.monto,
                estado=f.estado,
                pago_id=f.pago_id,
                numero=f.numero,
                numero_cuota=f.numero_cuota,
            )
            for f in filas
        ]
        # Aplicaciones de notas de crédito de proveedor: cuentan como abono y aparecen en el detalle.
        aplicaciones = await notas_credito.aplicaciones_de_cuotas(self._s, tenant, list(cuota_ids))
        if aplicaciones:
            numeros_cuota = {c.id: c.numero_cuota for c in await cxp_public.consultar_cuotas(self._s, tenant, list(cuota_ids))}
            resultado.extend(
                PagoAplicado(
                    cuota_id=a.cuota_id,
                    referencia=f"N/C {a.numero}",
                    fecha=a.fecha,
                    monto=a.monto,
                    estado="VIGENTE",
                    pago_id=a.nota_id,
                    numero=0,
                    numero_cuota=numeros_cuota.get(a.cuota_id, 0),
                    tipo="NOTA_CREDITO",
                )
                for a in aplicaciones
            )
        return resultado
