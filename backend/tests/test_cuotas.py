from datetime import date
from decimal import Decimal

import pytest

from app.shared.domain.cuotas import MENSUAL, SEMANAL, CronogramaInvalido, Cuota, construir_cronograma


def test_una_cuota_por_el_total_en_fecha_base():
    assert construir_cronograma(Decimal("80"), 1, date(2026, 3, 10), MENSUAL) == [
        Cuota(numero=1, fecha_vencimiento=date(2026, 3, 10), monto=Decimal("80.00")),
    ]
    assert len(construir_cronograma(Decimal("80"), 0, date(2026, 3, 10), SEMANAL)) == 1


def test_mensual_31_enero_ajusta_a_fin_de_mes_sin_perder_el_dia_original():
    cronograma = construir_cronograma(Decimal("500"), 5, date(2026, 1, 31), MENSUAL)
    assert [c.fecha_vencimiento for c in cronograma] == [
        date(2026, 1, 31),
        date(2026, 2, 28),
        date(2026, 3, 31),
        date(2026, 4, 30),
        date(2026, 5, 31),
    ]


def test_mensual_cruza_el_anio_y_respeta_bisiesto():
    cronograma = construir_cronograma(Decimal("300"), 3, date(2027, 12, 31), MENSUAL)
    assert [c.fecha_vencimiento for c in cronograma] == [date(2027, 12, 31), date(2028, 1, 31), date(2028, 2, 29)]


def test_semanal_suma_siete_dias():
    cronograma = construir_cronograma(Decimal("90"), 3, date(2026, 12, 16), SEMANAL)
    assert [c.fecha_vencimiento for c in cronograma] == [date(2026, 12, 16), date(2026, 12, 23), date(2026, 12, 30)]


def test_centavos_la_ultima_absorbe_el_redondeo():
    cronograma = construir_cronograma(Decimal("100.00"), 3, date(2026, 1, 1), MENSUAL)
    assert [c.monto for c in cronograma] == [Decimal("33.33"), Decimal("33.33"), Decimal("33.34")]


def test_redondeo_half_up_en_las_cuotas_regulares():
    cronograma = construir_cronograma(Decimal("0.05"), 2, date(2026, 1, 1), MENSUAL)
    assert [c.monto for c in cronograma] == [Decimal("0.03"), Decimal("0.02")]


@pytest.mark.parametrize("total,cuotas", [("1234.56", 12), ("0.99", 7), ("10000", 36), ("50", 2)])
def test_la_suma_de_cuotas_es_exactamente_el_total(total, cuotas):
    cronograma = construir_cronograma(Decimal(total), cuotas, date(2026, 1, 15), MENSUAL)
    assert len(cronograma) == cuotas
    assert sum(c.monto for c in cronograma) == Decimal(total)
    assert all(c.monto > 0 for c in cronograma)


def test_ninguna_cuota_puede_quedar_en_cero():
    with pytest.raises(CronogramaInvalido):
        construir_cronograma(Decimal("0.10"), 12, date(2026, 1, 1), MENSUAL)


def test_total_no_positivo_y_periodicidad_invalida_se_rechazan():
    with pytest.raises(CronogramaInvalido):
        construir_cronograma(Decimal("0"), 3, date(2026, 1, 1), MENSUAL)
    with pytest.raises(CronogramaInvalido):
        construir_cronograma(Decimal("10"), 3, date(2026, 1, 1), "ANUAL")
