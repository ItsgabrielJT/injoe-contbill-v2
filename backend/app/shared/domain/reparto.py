"""Reparto de un pago entre cuotas y estado de cuota (funciones puras).

El total pagado se aplica en orden (fecha_vencimiento, id): cada cuota recibe min(saldo, restante).
Se rechaza un pago que excede el saldo de las cuotas seleccionadas y una cuota que recibiría 0.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.shared.domain.dinero import CERO, a_decimal, redondear
from app.shared.domain.exceptions import ErrorDeDominio

ESTADO_PENDIENTE = "PENDIENTE"
ESTADO_PARCIAL = "PARCIAL"
ESTADO_PAGADA = "PAGADA"


class PagoExcedeSaldo(ErrorDeDominio):
    def __init__(self, total_pago: Decimal, saldo_seleccionado: Decimal) -> None:
        super().__init__(f"El pago ({total_pago}) excede el saldo de las cuotas seleccionadas ({saldo_seleccionado})")
        self.total_pago = total_pago
        self.saldo_seleccionado = saldo_seleccionado


class CuotaNoCubierta(ErrorDeDominio):
    def __init__(self, numero: int) -> None:
        super().__init__(f"El pago no alcanza para aplicar la cuota {numero}")
        self.numero = numero


class PagoInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


class SaldoInvalido(ErrorDeDominio):
    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)


@dataclass(frozen=True)
class SaldoCuota:
    id: int
    numero: int
    fecha_vencimiento: date
    saldo: Decimal


@dataclass(frozen=True)
class Asignacion:
    cuota_id: int
    numero: int
    aplicado: Decimal


def repartir(total_pago: object, cuotas: Sequence[SaldoCuota]) -> list[Asignacion]:
    total = redondear(a_decimal(total_pago))
    if total <= CERO:
        raise PagoInvalido("El pago debe ser mayor que cero")
    if not cuotas:
        raise PagoInvalido("Debe seleccionar al menos una cuota")

    saldo_seleccionado = redondear(sum((cuota.saldo for cuota in cuotas), CERO))
    if total > saldo_seleccionado:
        raise PagoExcedeSaldo(total, saldo_seleccionado)

    restante = total
    asignaciones: list[Asignacion] = []
    for cuota in sorted(cuotas, key=lambda item: (item.fecha_vencimiento, item.id)):
        aplicado = redondear(min(cuota.saldo, restante)) if restante > CERO else CERO
        if aplicado <= CERO:
            raise CuotaNoCubierta(cuota.numero)
        asignaciones.append(Asignacion(cuota_id=cuota.id, numero=cuota.numero, aplicado=aplicado))
        restante -= aplicado
    return asignaciones


def estado_cuota(monto: object, saldo: object) -> str:
    """PAGADA si el saldo es 0; PENDIENTE si el saldo es el monto completo; PARCIAL en otro caso."""
    monto_cuota = redondear(a_decimal(monto))
    saldo_cuota = redondear(a_decimal(saldo))
    if saldo_cuota < CERO or saldo_cuota > monto_cuota:
        raise SaldoInvalido("El saldo debe estar entre 0 y el monto de la cuota")
    if saldo_cuota == CERO:
        return ESTADO_PAGADA
    if saldo_cuota == monto_cuota:
        return ESTADO_PENDIENTE
    return ESTADO_PARCIAL
