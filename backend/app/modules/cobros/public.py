"""API pública del módulo cobros para cuentas por cobrar y facturación (solo lectura).

Reglas:
- Funciones async que reciben una AsyncSession y un tenant (empresa_id, punto_emision_id, usuario_id).
- Filtran siempre por empresa. Nunca hacen commit.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cobros.application.views import CobroDeCuota
from app.modules.cobros.infrastructure.persistence.repositories import SqlAlchemyCobrosRepositorio
from app.modules.cuentas_por_cobrar import public as cxc


async def cobros_de_cuotas(session: AsyncSession, tenant, cuota_ids: Sequence[int]) -> list[CobroDeCuota]:
    """Cobros (PROCESADO y ANULADO) que afectan a las cuotas dadas, con el número de cuota CxC."""
    ids = list(dict.fromkeys(cuota_ids))
    if not ids:
        return []
    filas = await SqlAlchemyCobrosRepositorio(session).cobros_de_cuotas(tenant, ids)
    if not filas:
        return []
    cuotas = {c.id: c for c in await cxc.consultar_cuotas(session, tenant, ids)}
    return [
        CobroDeCuota(
            cuota_id=f["cuota_id"],
            cobro_id=f["cobro_id"],
            numero=f["numero"],
            numero_cuota=cuotas[f["cuota_id"]].numero_cuota if f["cuota_id"] in cuotas else 0,
            fecha=f["fecha"],
            monto=f["monto"],
            estado=f["estado"],
        )
        for f in filas
    ]


async def tiene_cobros_vigentes(session: AsyncSession, tenant, cuota_ids: Sequence[int]) -> bool:
    """True si alguna de las cuotas tiene un cobro PROCESADO (no anulado ni eliminado)."""
    return await SqlAlchemyCobrosRepositorio(session).tiene_cobros_vigentes(tenant, list(dict.fromkeys(cuota_ids)))


__all__ = ["CobroDeCuota", "cobros_de_cuotas", "tiene_cobros_vigentes"]
