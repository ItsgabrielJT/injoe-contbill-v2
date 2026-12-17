"""Reglas puras de cuentas por pagar: cartera, estados, abonos y tipos de documento (sin BD)."""

from datetime import date
from decimal import Decimal

import pytest

from app.modules.cuentas_por_pagar.domain import exceptions as errores
from app.modules.cuentas_por_pagar.domain import reglas
from app.shared.domain.retencion import repartir_retencion

HOY = date(2026, 12, 16)


@pytest.mark.parametrize(
    ("dias", "tramo"),
    [
        (None, "POR_VENCER"),
        (0, "POR_VENCER"),
        (1, "1_30"),
        (30, "1_30"),
        (31, "31_60"),
        (60, "31_60"),
        (61, "61_90"),
        (90, "61_90"),
        (91, "MAS_90"),
    ],
)
def test_tramos_de_cartera(dias, tramo):
    assert reglas.tramo_cartera(dias) == tramo


def test_dias_vencidos_solo_con_saldo_y_vencimiento_pasado():
    assert reglas.dias_vencidos(Decimal("0"), date(2026, 1, 1), HOY) is None
    assert reglas.dias_vencidos(Decimal("10"), date(2026, 12, 31), HOY) is None
    assert reglas.dias_vencidos(Decimal("10"), date(2026, 12, 15), HOY) == 1


def test_estado_visible_prioridades():
    assert reglas.estado_visible("ANULADA", Decimal("0"), None) == "ANULADA"
    assert reglas.estado_visible("PAGADA", Decimal("0"), None) == "PAGADA"
    assert reglas.estado_visible("PENDIENTE", Decimal("50"), 5) == "VENCIDA"
    assert reglas.estado_visible("PARCIAL", Decimal("50"), 5) == "VENCIDA"
    assert reglas.estado_visible("PARCIAL", Decimal("50"), None) == "PARCIAL"
    assert reglas.estado_visible("PENDIENTE", Decimal("100"), None) == "PENDIENTE"


def test_estado_cartera_documento():
    assert reglas.estado_cartera_documento(True, Decimal("0"), Decimal("0"), Decimal("0")) == "ANULADA"
    assert reglas.estado_cartera_documento(False, Decimal("0"), Decimal("300"), Decimal("0")) == "PAGADA"
    assert reglas.estado_cartera_documento(False, Decimal("300"), Decimal("0"), Decimal("100")) == "VENCIDA"
    assert reglas.estado_cartera_documento(False, Decimal("300"), Decimal("100"), Decimal("0")) == "PARCIAL"
    assert reglas.estado_cartera_documento(False, Decimal("300"), Decimal("0"), Decimal("0")) == "PENDIENTE"


def test_repartir_retencion_llena_la_cuota_1_y_luego_la_2():
    montos = [Decimal("383.33"), Decimal("383.33"), Decimal("383.34")]
    assert repartir_retencion(Decimal("20.00"), montos) == [Decimal("20.00"), Decimal("0.00"), Decimal("0.00")]
    assert repartir_retencion(Decimal("400.00"), montos) == [
        Decimal("383.33"),
        Decimal("16.67"),
        Decimal("0.00"),
    ]
    assert repartir_retencion(Decimal("0"), montos) == [Decimal("0.00")] * 3
    assert sum(repartir_retencion(Decimal("1150.00"), montos), Decimal("0")) == Decimal("1150.00")


def test_repartir_retencion_rechaza_negativa_y_mayor_al_total():
    with pytest.raises(errores.RetencionInvalida):
        repartir_retencion(Decimal("-1"), [Decimal("10")])
    with pytest.raises(errores.RetencionInvalida):
        repartir_retencion(Decimal("10.01"), [Decimal("5"), Decimal("5")])


def test_monto_pagable_pagado_y_estado_con_retencion():
    assert reglas.monto_pagable(Decimal("383.33"), Decimal("20")) == Decimal("363.33")
    assert reglas.pagado_cuota(Decimal("383.33"), Decimal("20"), Decimal("363.33")) == Decimal("0.00")
    assert reglas.pagado_cuota(Decimal("383.33"), Decimal("20"), Decimal("100")) == Decimal("263.33")
    assert reglas.estado_de_cuota(Decimal("100"), Decimal("100"), Decimal("0")) == "PAGADA"
    assert reglas.estado_de_cuota(Decimal("100"), Decimal("20"), Decimal("80")) == "PENDIENTE"
    assert reglas.estado_de_cuota(Decimal("100"), Decimal("20"), Decimal("50")) == "PARCIAL"


def test_tipo_identificacion():
    assert reglas.tipo_identificacion("1790012345001") == "RUC"
    assert reglas.tipo_identificacion("0912345678") == "CÉDULA"
    assert reglas.tipo_identificacion("AB123") == "PASAPORTE"
    assert reglas.tipo_identificacion(None) == "PASAPORTE"


def test_tipo_documento_invalido():
    assert reglas.validar_tipo_documento("COM") == "COM"
    with pytest.raises(errores.TipoDocumentoInvalido):
        reglas.validar_tipo_documento("XYZ")


def test_abono_parcial_y_total():
    assert reglas.aplicar_abono(Decimal("100"), Decimal("100"), "PENDIENTE", Decimal("40"), retencion=Decimal("0")) == (
        Decimal("60.00"),
        "PARCIAL",
    )
    assert reglas.aplicar_abono(Decimal("100"), Decimal("60"), "PARCIAL", Decimal("60"), retencion=Decimal("0")) == (
        Decimal("0.00"),
        "PAGADA",
    )


@pytest.mark.parametrize("abono", [Decimal("0"), Decimal("-5"), Decimal("100.01")])
def test_abono_fuera_de_limites_se_rechaza(abono):
    with pytest.raises(errores.AbonoInvalido):
        reglas.aplicar_abono(Decimal("100"), Decimal("100"), "PENDIENTE", abono, retencion=Decimal("0"))


def test_abono_sobre_cuota_anulada_se_rechaza():
    with pytest.raises(errores.AbonoInvalido):
        reglas.aplicar_abono(Decimal("100"), Decimal("0"), "ANULADA", Decimal("1"), retencion=Decimal("0"))


def test_devolucion_restaura_saldo_y_no_supera_lo_abonado():
    assert reglas.devolver_abono(Decimal("100"), Decimal("60"), "PARCIAL", Decimal("40"), retencion=Decimal("0")) == (
        Decimal("100.00"),
        "PENDIENTE",
    )
    with pytest.raises(errores.DevolucionInvalida):
        reglas.devolver_abono(Decimal("100"), Decimal("100"), "PENDIENTE", Decimal("0.01"), retencion=Decimal("0"))


def test_abono_y_devolucion_con_retencion_topan_en_monto_menos_retencion():
    # Cuota 100 con retención 20: el saldo máximo es 80.
    assert reglas.aplicar_abono(Decimal("100"), Decimal("80"), "PENDIENTE", Decimal("80"), retencion=Decimal("20")) == (
        Decimal("0.00"),
        "PAGADA",
    )
    assert reglas.aplicar_abono(Decimal("100"), Decimal("80"), "PENDIENTE", Decimal("40"), retencion=Decimal("20")) == (
        Decimal("40.00"),
        "PARCIAL",
    )
    with pytest.raises(errores.AbonoInvalido):
        reglas.aplicar_abono(Decimal("100"), Decimal("80"), "PENDIENTE", Decimal("80.01"), retencion=Decimal("20"))
    assert reglas.devolver_abono(Decimal("100"), Decimal("40"), "PARCIAL", Decimal("40"), retencion=Decimal("20")) == (
        Decimal("80.00"),
        "PENDIENTE",
    )
    with pytest.raises(errores.DevolucionInvalida):
        reglas.devolver_abono(Decimal("100"), Decimal("40"), "PARCIAL", Decimal("40.01"), retencion=Decimal("20"))
