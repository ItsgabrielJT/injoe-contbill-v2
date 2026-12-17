from datetime import date
from decimal import Decimal

import pytest

from app.shared.domain.cuotas import (
    CronogramaInvalido,
    CuotaBajoLoPagado,
    CuotaEditable,
    CuotaPagadaBloqueada,
    MontoNoCuadra,
    cascada_fecha,
    cascada_monto,
    validar_cronograma,
)

D = Decimal


def _cuotas(montos, fechas, bloqueadas=(), pagados=None):
    pagados = pagados or [D("0")] * len(montos)
    return [
        CuotaEditable(
            id=indice + 1,
            numero=indice + 1,
            fecha_vencimiento=fechas[indice],
            monto=D(montos[indice]),
            pagado=pagados[indice],
            bloqueada=(indice + 1) in bloqueadas,
        )
        for indice in range(len(montos))
    ]


def _montos(cuotas):
    return [c.monto for c in cuotas]


def test_cascada_monto_reparte_el_restante_y_la_ultima_absorbe_centavos():
    cuotas = _cuotas(["0.25", "0.25", "0.25", "0.25"], [date(2026, 1, 1)] * 4)
    resultado = cascada_monto(cuotas, 1, D("0.05"), D("1.00"))
    assert _montos(resultado) == [D("0.05"), D("0.32"), D("0.32"), D("0.31")]
    assert sum(_montos(resultado)) == D("1.00")


def test_cascada_monto_no_toca_cuotas_bloqueadas_posteriores():
    cuotas = _cuotas(["0.25", "0.25", "0.25", "0.25"], [date(2026, 1, 1)] * 4, bloqueadas={2})
    resultado = cascada_monto(cuotas, 1, D("0.05"), D("1.00"))
    assert _montos(resultado) == [D("0.05"), D("0.25"), D("0.35"), D("0.35")]


def test_cascada_monto_rechaza_restante_negativo():
    cuotas = _cuotas(["50", "50"], [date(2026, 1, 1)] * 2)
    with pytest.raises(CronogramaInvalido):
        cascada_monto(cuotas, 1, D("120"), D("100"))


def test_cascada_fecha_mensual_arrastra_desde_la_nueva_fecha():
    cuotas = _cuotas(["10", "10", "10"], [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)])
    resultado = cascada_fecha(cuotas, 1, date(2026, 2, 15), "MENSUAL")
    assert [c.fecha_vencimiento for c in resultado] == [date(2026, 2, 15), date(2026, 3, 15), date(2026, 4, 15)]


def test_cascada_fecha_semanal_suma_siete_dias_y_respeta_bloqueadas():
    cuotas = _cuotas(["10", "10", "10"], [date(2026, 1, 5), date(2026, 1, 12), date(2026, 1, 19)], bloqueadas={2})
    resultado = cascada_fecha(cuotas, 1, date(2026, 2, 1), "SEMANAL")
    assert [c.fecha_vencimiento for c in resultado] == [date(2026, 2, 1), date(2026, 1, 12), date(2026, 2, 15)]


def test_validar_cronograma_acepta_un_cambio_que_cuadra():
    original = _cuotas(["50", "50"], [date(2026, 1, 1), date(2026, 2, 1)])
    pedidas = [(1, date(2026, 1, 3), D("60")), (2, date(2026, 2, 1), D("40"))]
    validadas = validar_cronograma(original, pedidas, D("100"))
    assert _montos(validadas) == [D("60"), D("40")]


def test_validar_cronograma_no_permite_cambiar_el_numero_de_cuotas():
    original = _cuotas(["50", "50"], [date(2026, 1, 1), date(2026, 2, 1)])
    with pytest.raises(CronogramaInvalido):
        validar_cronograma(original, [(1, date(2026, 1, 1), D("100"))], D("100"))


def test_validar_cronograma_bloquea_cuota_pagada():
    original = _cuotas(["50", "50"], [date(2026, 1, 1), date(2026, 2, 1)], bloqueadas={1}, pagados=[D("50"), D("0")])
    with pytest.raises(CuotaPagadaBloqueada):
        validar_cronograma(original, [(1, date(2026, 1, 1), D("40")), (2, date(2026, 2, 1), D("60"))], D("100"))


def test_validar_cronograma_no_baja_del_monto_pagado():
    original = _cuotas(["50", "50"], [date(2026, 1, 1), date(2026, 2, 1)], pagados=[D("30"), D("0")])
    with pytest.raises(CuotaBajoLoPagado):
        validar_cronograma(original, [(1, date(2026, 1, 1), D("20")), (2, date(2026, 2, 1), D("80"))], D("100"))


def test_validar_cronograma_exige_que_la_suma_sea_el_total():
    original = _cuotas(["50", "50"], [date(2026, 1, 1), date(2026, 2, 1)])
    with pytest.raises(MontoNoCuadra):
        validar_cronograma(original, [(1, date(2026, 1, 1), D("50")), (2, date(2026, 2, 1), D("40"))], D("100"))
