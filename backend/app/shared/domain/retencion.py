"""Retención de compra: reparto del total retenido sobre las cuotas (función pura, sin BD ni FastAPI).

La usan cuentas por pagar (crear, recalcular y editar cuotas) y compras (vista previa). Es el único punto
donde se reparte la retención.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from app.shared.domain.dinero import CERO, redondear
from app.shared.domain.exceptions import ErrorDeDominio


class RetencionInvalida(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


def repartir_retencion(total_retencion: object, montos: Sequence[object]) -> list[Decimal]:
    """Reparte la retención total sobre las cuotas en orden (número/vencimiento): llena la cuota 1 hasta
    su monto, luego la 2, y así sucesivamente. Devuelve la retención de cada cuota, en el mismo orden."""
    total = redondear(total_retencion)
    if total < CERO:
        raise RetencionInvalida("LA RETENCIÓN NO PUEDE SER NEGATIVA")
    montos_cuotas = [redondear(monto) for monto in montos]
    if total > sum(montos_cuotas, CERO):
        raise RetencionInvalida("LA RETENCIÓN NO PUEDE SUPERAR EL TOTAL DE LA COMPRA")
    restante = total
    repartos: list[Decimal] = []
    for monto in montos_cuotas:
        asignado = min(monto, restante)
        repartos.append(redondear(asignado))
        restante -= asignado
    return repartos
