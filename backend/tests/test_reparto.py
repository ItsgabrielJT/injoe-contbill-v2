from datetime import date
from decimal import Decimal

import pytest

from app.shared.domain.reparto import (
    ESTADO_PAGADA,
    ESTADO_PARCIAL,
    ESTADO_PENDIENTE,
    Asignacion,
    CuotaNoCubierta,
    PagoExcedeSaldo,
    PagoInvalido,
    SaldoCuota,
    SaldoInvalido,
    estado_cuota,
    repartir,
)

D = Decimal


def test_reparto_sigue_el_orden_por_vencimiento_y_luego_id():
    cuotas = [
        SaldoCuota(id=1, numero=1, fecha_vencimiento=date(2026, 1, 10), saldo=D("100")),
        SaldoCuota(id=2, numero=2, fecha_vencimiento=date(2026, 1, 5), saldo=D("50")),
    ]
    assert repartir(D("120"), cuotas) == [
        Asignacion(cuota_id=2, numero=2, aplicado=D("50")),
        Asignacion(cuota_id=1, numero=1, aplicado=D("70")),
    ]


def test_abono_parcial_aplica_solo_lo_pagado():
    cuotas = [SaldoCuota(id=1, numero=1, fecha_vencimiento=date(2026, 1, 1), saldo=D("100"))]
    assert repartir(D("30.5"), cuotas) == [Asignacion(cuota_id=1, numero=1, aplicado=D("30.50"))]


def test_pago_que_excede_el_saldo_se_rechaza():
    cuotas = [SaldoCuota(id=1, numero=1, fecha_vencimiento=date(2026, 1, 1), saldo=D("100"))]
    with pytest.raises(PagoExcedeSaldo):
        repartir(D("100.01"), cuotas)


def test_cuota_que_recibiria_cero_se_rechaza():
    cuotas = [
        SaldoCuota(id=1, numero=1, fecha_vencimiento=date(2026, 1, 1), saldo=D("100")),
        SaldoCuota(id=2, numero=2, fecha_vencimiento=date(2026, 2, 1), saldo=D("50")),
    ]
    with pytest.raises(CuotaNoCubierta):
        repartir(D("100"), cuotas)


def test_pago_cero_o_sin_cuotas_se_rechaza():
    cuotas = [SaldoCuota(id=1, numero=1, fecha_vencimiento=date(2026, 1, 1), saldo=D("10"))]
    with pytest.raises(PagoInvalido):
        repartir(D("0"), cuotas)
    with pytest.raises(PagoInvalido):
        repartir(D("5"), [])


@pytest.mark.parametrize(
    "monto,saldo,esperado",
    [
        ("100", "0", ESTADO_PAGADA),
        ("100", "100", ESTADO_PENDIENTE),
        ("100", "40", ESTADO_PARCIAL),
    ],
)
def test_estado_de_cuota(monto, saldo, esperado):
    assert estado_cuota(D(monto), D(saldo)) == esperado


def test_saldo_fuera_de_rango_se_rechaza():
    with pytest.raises(SaldoInvalido):
        estado_cuota(D("100"), D("150"))
