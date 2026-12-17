"""Cobros aplicados a cuotas: lee de cobros.public (COBROS APLICADOS del detalle de factura y bloqueo de anulación).

Solo lectura: nunca toca las tablas de cobros. El import de cobros.public va dentro de cada método porque
cobros importa cuentas_por_cobrar.public; así no hay ciclo al cargar los módulos.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cuentas_por_cobrar.application.dto import ContextoTenant
from app.modules.cuentas_por_cobrar.application.views import CobroAplicado


class CobrosDeCuotas:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def de_cuotas(self, tenant: ContextoTenant, cuota_ids: Sequence[int]) -> list[CobroAplicado]:
        from app.modules.cobros import public as cobros

        filas = await cobros.cobros_de_cuotas(self._s, tenant, list(cuota_ids))
        return [
            CobroAplicado(
                cuota_id=f.cuota_id,
                referencia=f"COBRO {f.numero:09d}",
                fecha=f.fecha,
                monto=f.monto,
                estado=f.estado,
                cobro_id=f.cobro_id,
                numero=f.numero,
                numero_cuota=f.numero_cuota,
            )
            for f in filas
        ]

    async def tiene_cobros_vigentes(self, tenant: ContextoTenant, cuota_ids: Sequence[int]) -> bool:
        from app.modules.cobros import public as cobros

        return await cobros.tiene_cobros_vigentes(self._s, tenant, list(cuota_ids))
