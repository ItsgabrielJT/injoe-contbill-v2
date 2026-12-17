"""API pública del módulo notas de venta en compras para otros módulos (cuentas por pagar, pagos, reportes).

Reglas:
- Solo lectura. Nunca expone modelos SQLAlchemy ni repositorios.
- Siempre filtra por empresa_id y punto_emision_id del tenant recibido.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notas_venta_compra.application.dto import ContextoTenant
from app.modules.notas_venta_compra.infrastructure.persistence.repositories import SqlAlchemyNotaRepository


@dataclass(frozen=True)
class NotaRef:
    id: int
    numero_nota: str
    proveedor_id: int
    estado: str
    fecha_emision: date
    total: Decimal


async def obtener_nota_ref(session: AsyncSession, tenant: ContextoTenant, nota_id: int) -> NotaRef | None:
    """Nota vigente del tenant (cualquier estado, incluida ANULADA) o None si no existe."""
    registro = await SqlAlchemyNotaRepository(session).obtener(nota_id, tenant)
    if registro is None:
        return None
    return NotaRef(
        id=registro.id,
        numero_nota=registro.numero_nota,
        proveedor_id=registro.proveedor_id,
        estado=registro.estado,
        fecha_emision=registro.fecha_emision,
        total=registro.total,
    )


async def numeros_notas(session: AsyncSession, tenant: ContextoTenant, ids: Sequence[int]) -> dict[int, str]:
    """{nota_id: numero_nota} para las notas pedidas del tenant. Ids ajenos o inexistentes no aparecen."""
    resultado: dict[int, str] = {}
    repo = SqlAlchemyNotaRepository(session)
    for nota_id in dict.fromkeys(ids):
        registro = await repo.obtener(nota_id, tenant)
        if registro is not None:
            resultado[nota_id] = registro.numero_nota
    return resultado


__all__ = ["NotaRef", "numeros_notas", "obtener_nota_ref"]
