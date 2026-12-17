"""API pública del módulo notas de crédito de proveedor para cuentas por pagar y compras (solo lectura).

Reglas:
- Funciones async que reciben una AsyncSession y un tenant (empresa_id, punto_emision_id, usuario_id).
- Filtran siempre por empresa y punto. Nunca hacen commit.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notas_credito_proveedor.application.dto import ContextoTenant
from app.modules.notas_credito_proveedor.infrastructure.persistence.models import (
    NotaCreditoAplicacionModel,
    NotaCreditoItemModel,
    NotaCreditoProveedorModel,
)

ESTADO_ANULADA = "ANULADA"
ESTADO_PROCESADA = "PROCESADA"


@dataclass(frozen=True)
class AplicacionNc:
    """Aplicación vigente de una nota de crédito sobre una cuota CxP (aparece en PAGOS APLICADOS)."""

    cuota_id: int
    nota_id: int
    numero: str
    fecha: date
    monto: Decimal
    tipo: str  # VALORADA | DEVOLUCION


async def aplicaciones_de_cuotas(
    session: AsyncSession, tenant: ContextoTenant, cuota_ids: Sequence[int]
) -> list[AplicacionNc]:
    """Aplicaciones no canceladas de notas de crédito PROCESADAS que afectan a las cuotas dadas."""
    ids = list(dict.fromkeys(cuota_ids))
    if not ids:
        return []
    filas = await session.execute(
        select(
            NotaCreditoAplicacionModel.cuenta_por_pagar_id,
            NotaCreditoAplicacionModel.nota_credito_id,
            NotaCreditoProveedorModel.numero,
            func.date(NotaCreditoAplicacionModel.aplicado_en),
            NotaCreditoAplicacionModel.monto,
            NotaCreditoProveedorModel.tipo,
        )
        .join(NotaCreditoProveedorModel, NotaCreditoProveedorModel.id == NotaCreditoAplicacionModel.nota_credito_id)
        .where(
            NotaCreditoAplicacionModel.cuenta_por_pagar_id.in_(ids),
            NotaCreditoAplicacionModel.cancelado_en.is_(None),
            NotaCreditoProveedorModel.empresa_id == tenant.empresa_id,
            NotaCreditoProveedorModel.punto_emision_id == tenant.punto_emision_id,
            NotaCreditoProveedorModel.estado == ESTADO_PROCESADA,
            NotaCreditoProveedorModel.eliminado_en.is_(None),
        )
        .order_by(NotaCreditoAplicacionModel.aplicado_en, NotaCreditoAplicacionModel.id)
    )
    return [
        AplicacionNc(cuota_id=f[0], nota_id=f[1], numero=f[2], fecha=f[3], monto=f[4], tipo=f[5])
        for f in filas.all()
    ]


async def notas_vigentes_de_compra(session: AsyncSession, tenant: ContextoTenant, compra_id: int) -> list[str]:
    """Números de las notas de crédito PROCESADAS (vigentes) de la compra. Lista vacía si no hay."""
    filas = await session.execute(
        select(NotaCreditoProveedorModel.numero).where(
            NotaCreditoProveedorModel.compra_id == compra_id,
            NotaCreditoProveedorModel.empresa_id == tenant.empresa_id,
            NotaCreditoProveedorModel.punto_emision_id == tenant.punto_emision_id,
            NotaCreditoProveedorModel.estado != ESTADO_ANULADA,
            NotaCreditoProveedorModel.eliminado_en.is_(None),
        )
    )
    return [f[0] for f in filas.all()]


async def cantidades_devueltas(
    session: AsyncSession, tenant: ContextoTenant, compra_item_ids: Sequence[int]
) -> dict[int, Decimal]:
    """Suma de cantidades de las NC PROCESADAS (vigentes) por ítem de compra. Ítems sin NC no aparecen."""
    ids = list(dict.fromkeys(compra_item_ids))
    if not ids:
        return {}
    filas = await session.execute(
        select(NotaCreditoItemModel.compra_item_id, func.sum(NotaCreditoItemModel.cantidad))
        .join(NotaCreditoProveedorModel, NotaCreditoProveedorModel.id == NotaCreditoItemModel.nota_credito_id)
        .where(
            NotaCreditoItemModel.compra_item_id.in_(ids),
            NotaCreditoProveedorModel.empresa_id == tenant.empresa_id,
            NotaCreditoProveedorModel.punto_emision_id == tenant.punto_emision_id,
            NotaCreditoProveedorModel.estado == ESTADO_PROCESADA,
            NotaCreditoProveedorModel.eliminado_en.is_(None),
        )
        .group_by(NotaCreditoItemModel.compra_item_id)
    )
    return {f[0]: Decimal(f[1]) for f in filas.all()}


__all__ = ["AplicacionNc", "aplicaciones_de_cuotas", "cantidades_devueltas", "notas_vigentes_de_compra"]
