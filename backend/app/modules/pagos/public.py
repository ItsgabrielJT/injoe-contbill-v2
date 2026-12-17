"""API pública del módulo pagos para cuentas por pagar y compras (solo lectura).

Reglas:
- Funciones async que reciben una AsyncSession y un tenant (empresa_id, punto_emision_id, usuario_id).
- Filtran siempre por empresa y punto. Nunca hacen commit.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cuentas_por_pagar import public as cxp
from app.modules.pagos.infrastructure.persistence.repositories import SqlAlchemyPagosRepositorio


@dataclass(frozen=True)
class PagoDeCuota:
    cuota_id: int
    pago_id: int
    numero: int
    numero_cuota: int
    fecha: date
    monto: Decimal
    estado: str


async def pagos_de_cuotas(session: AsyncSession, tenant, cuota_ids: Sequence[int]) -> list[PagoDeCuota]:
    """Pagos (PROCESADO y ANULADO) que afectan a las cuotas dadas, con el número de cuota CxP."""
    ids = list(dict.fromkeys(cuota_ids))
    if not ids:
        return []
    filas = await SqlAlchemyPagosRepositorio(session).pagos_de_cuotas(tenant, ids)
    if not filas:
        return []
    cuotas = {c.id: c for c in await cxp.consultar_cuotas(session, tenant, ids)}
    return [
        PagoDeCuota(
            cuota_id=f["cuota_id"],
            pago_id=f["pago_id"],
            numero=f["numero"],
            numero_cuota=cuotas[f["cuota_id"]].numero_cuota if f["cuota_id"] in cuotas else 0,
            fecha=f["fecha"],
            monto=f["monto"],
            estado=f["estado"],
        )
        for f in filas
    ]


__all__ = ["PagoDeCuota", "pagos_de_cuotas"]
