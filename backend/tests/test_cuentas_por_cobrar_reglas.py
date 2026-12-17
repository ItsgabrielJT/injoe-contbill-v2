"""Reglas puras de cuentas por cobrar y cronograma de la factura (sin base de datos)."""

from datetime import date
from decimal import Decimal

import pytest

from app.modules.cuentas_por_cobrar.domain import exceptions as errores
from app.modules.cuentas_por_cobrar.domain import reglas
from app.shared.domain.cuotas import MENSUAL, SEMANAL, construir_cronograma

HOY = date(2026, 3, 15)


def test_tipo_documento_solo_factura():
    assert reglas.validar_tipo_documento("FAC") == "FAC"
    with pytest.raises(errores.TipoDocumentoInvalido):
        reglas.validar_tipo_documento("COM")


def test_pagado_y_estado_sin_retencion():
    assert reglas.pagado_cuota(Decimal("100.00"), Decimal("100.00")) == Decimal("0.00")
    assert reglas.pagado_cuota(Decimal("100.00"), Decimal("40.00")) == Decimal("60.00")
    assert reglas.estado_de_cuota(Decimal("100.00"), Decimal("100.00")) == "PENDIENTE"
    assert reglas.estado_de_cuota(Decimal("100.00"), Decimal("40.00")) == "PARCIAL"
    assert reglas.estado_de_cuota(Decimal("100.00"), Decimal("0")) == "PAGADA"


def test_cartera_y_dias_vencidos():
    assert reglas.dias_vencidos(Decimal("10"), date(2026, 3, 1), HOY) == 14
    assert reglas.dias_vencidos(Decimal("0"), date(2026, 3, 1), HOY) is None
    assert reglas.dias_vencidos(Decimal("10"), date(2026, 3, 20), HOY) is None
    assert reglas.tramo_cartera(None) == reglas.CARTERA_POR_VENCER
    assert reglas.tramo_cartera(14) == reglas.CARTERA_1_30
    assert reglas.tramo_cartera(45) == reglas.CARTERA_31_60
    assert reglas.tramo_cartera(120) == reglas.CARTERA_MAS_90


def test_estado_visible_y_cartera_documento():
    assert reglas.estado_visible(reglas.ESTADO_ANULADA, Decimal("10"), None) == reglas.ESTADO_ANULADA
    assert reglas.estado_visible("PENDIENTE", Decimal("0"), None) == reglas.ESTADO_PAGADA
    assert reglas.estado_visible("PENDIENTE", Decimal("10"), 5) == reglas.ESTADO_VENCIDA
    assert reglas.estado_cartera_documento(True, Decimal("10"), Decimal("0"), Decimal("0")) == reglas.ESTADO_ANULADA
    assert reglas.estado_cartera_documento(False, Decimal("0"), Decimal("10"), Decimal("0")) == reglas.ESTADO_PAGADA


def test_tipo_identificacion():
    assert reglas.tipo_identificacion("1790012345001") == "RUC"
    assert reglas.tipo_identificacion("1712345678") == "CÉDULA"
    assert reglas.tipo_identificacion("ABC123") == "PASAPORTE"


def test_credito_tres_meses_da_tres_cuotas_que_suman_el_total():
    cronograma = construir_cronograma(Decimal("300.00"), 3, date(2026, 1, 31), MENSUAL)
    assert [c.monto for c in cronograma] == [Decimal("100.00")] * 3
    assert sum(c.monto for c in cronograma) == Decimal("300.00")
    # mensual conserva el día y ajusta a fin de mes
    assert [c.fecha_vencimiento for c in cronograma] == [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)]


def test_ultima_cuota_absorbe_centavos():
    cronograma = construir_cronograma(Decimal("100.00"), 3, date(2026, 1, 10), MENSUAL)
    assert [c.monto for c in cronograma] == [Decimal("33.33"), Decimal("33.33"), Decimal("33.34")]


def test_contado_es_una_cuota_en_la_fecha_base():
    cronograma = construir_cronograma(Decimal("80.00"), 1, date(2026, 1, 10), MENSUAL)
    assert len(cronograma) == 1
    assert cronograma[0].fecha_vencimiento == date(2026, 1, 10)
    assert cronograma[0].monto == Decimal("80.00")


def test_semanal_suma_siete_dias():
    cronograma = construir_cronograma(Decimal("90.00"), 3, date(2026, 1, 1), SEMANAL)
    assert [c.fecha_vencimiento for c in cronograma] == [date(2026, 1, 1), date(2026, 1, 8), date(2026, 1, 15)]
