"""Reglas puras de notas de crédito de proveedor: número, tipo, autorización y reparto sobre cuotas (sin BD)."""

from datetime import date
from decimal import Decimal

import pytest

from app.modules.notas_credito_proveedor.domain import reglas
from app.modules.notas_credito_proveedor.domain.exceptions import (
    NcLineasInvalidas,
    NcNumeroInvalido,
    NcTipoInvalido,
    NcTotalExcedeSaldo,
)


def test_normalizar_numero_y_tipo_valido():
    assert reglas.normalizar_numero("1-2-45") == "001-002-000000045"
    assert reglas.validar_tipo("VALORADA") == "VALORADA"
    assert reglas.validar_tipo("DEVOLUCION") == "DEVOLUCION"


def test_numero_y_tipo_invalidos():
    with pytest.raises(NcNumeroInvalido):
        reglas.normalizar_numero("X")
    with pytest.raises(NcTipoInvalido):
        reglas.validar_tipo("OTRA")


def test_reparto_sigue_el_orden_de_vencimiento_sin_exceder_saldos():
    cuotas = [
        reglas.CuotaDisponible(id=1, fecha_vencimiento=date(2026, 1, 15), saldo=Decimal("30.00")),
        reglas.CuotaDisponible(id=2, fecha_vencimiento=date(2026, 1, 1), saldo=Decimal("40.00")),
        reglas.CuotaDisponible(id=3, fecha_vencimiento=date(2026, 2, 1), saldo=Decimal("0")),
    ]
    reparto = reglas.repartir_total(Decimal("50.00"), cuotas)
    assert reparto == [(2, Decimal("40.00")), (1, Decimal("10.00"))]
    assert sum((m for _, m in reparto), Decimal("0")) == Decimal("50.00")


def test_reparto_rechaza_total_mayor_que_saldo():
    cuotas = [reglas.CuotaDisponible(id=1, fecha_vencimiento=date(2026, 1, 1), saldo=Decimal("10.00"))]
    with pytest.raises(NcTotalExcedeSaldo):
        reglas.repartir_total(Decimal("10.01"), cuotas)


def test_reparto_rechaza_total_no_positivo():
    with pytest.raises(NcLineasInvalidas):
        reglas.repartir_total(Decimal("0"), [])


def test_totales_de_la_nota_con_iva_15():
    totales = reglas.calcular_totales([reglas.EntradaLinea(Decimal("1"), Decimal("10"), Decimal("0"), "15")])
    assert totales.subtotal == Decimal("10.00")
    assert totales.iva == Decimal("1.50")
    assert totales.total == Decimal("11.50")
