from decimal import Decimal

import pytest

from app.modules.compras.domain.exceptions import AutorizacionInvalida, LineasInvalidas, NumeroInvalido
from app.modules.compras.domain.reglas import (
    EntradaLinea,
    TipoRetencionValor,
    calcular_retenciones,
    calcular_totales,
    normalizar_numero,
    validar_autorizacion,
)


def D(valor: str) -> Decimal:
    return Decimal(valor)


def test_normaliza_numero_con_partes_y_con_quince_digitos():
    assert normalizar_numero("1-2-45") == "001-002-000000045"
    assert normalizar_numero("001-002-000000045") == "001-002-000000045"
    assert normalizar_numero("001002000000045") == "001-002-000000045"


@pytest.mark.parametrize("valor", ["", "1-2", "ABC-001-000000001", "1-2-3-4", "12345"])
def test_numero_invalido_se_rechaza(valor):
    with pytest.raises(NumeroInvalido):
        normalizar_numero(valor)


@pytest.mark.parametrize("valor", ["1234567890", "1" * 37, "2" * 49])
def test_autorizacion_valida_en_10_37_49_digitos(valor):
    assert validar_autorizacion(valor) == valor


@pytest.mark.parametrize("valor", [None, "", "123456789", "12345678901", "12345678901234a", "1" * 36])
def test_autorizacion_invalida(valor):
    with pytest.raises(AutorizacionInvalida):
        validar_autorizacion(valor)


def test_totales_por_tarifa_y_descuento():
    entradas = [
        EntradaLinea(D("2"), D("10.00"), D("0"), "15"),  # subtotal 20.00, iva 3.00
        EntradaLinea(D("1"), D("100.00"), D("10"), "5"),  # bruto 100, desc 10, subtotal 90, iva 4.50
        EntradaLinea(D("3"), D("5.00"), D("0"), "0"),  # subtotal 15.00, iva 0
        EntradaLinea(D("1"), D("7.00"), D("0"), "exento_iva"),
        EntradaLinea(D("1"), D("8.00"), D("0"), "no_objeto"),
    ]
    t = calcular_totales(entradas)
    assert t.subtotal_15 == D("20.00")
    assert t.subtotal_5 == D("90.00")
    assert t.subtotal_0 == D("15.00")
    assert t.subtotal_exento == D("7.00")
    assert t.subtotal_objeto == D("8.00")
    assert t.iva_15 == D("3.00")
    assert t.iva_5 == D("4.50")
    assert t.descuento == D("10.00")
    assert t.subtotal == D("140.00")
    assert t.imponible == D("110.00")
    assert t.imponible_0 == D("15.00")
    assert t.iva == D("7.50")
    assert t.total == D("147.50")


def test_redondeo_half_up_por_linea():
    t = calcular_totales([EntradaLinea(D("1"), D("0.10"), D("0"), "15")])
    assert t.lineas[0].iva == D("0.02")  # 0.015 -> 0.02 HALF_UP
    assert t.total == D("0.12")


def test_cantidad_y_precio_con_seis_decimales_cuadran_con_la_factura_sri():
    # 10.264 x 2.372174 = 24.348... -> 24.35; IVA 15% = 3.65; total 28.00
    t = calcular_totales([EntradaLinea(D("10.264"), D("2.372174"), D("0"), "15")])
    assert t.lineas[0].subtotal == D("24.35")
    assert t.subtotal == D("24.35")
    assert t.iva == D("3.65")
    assert t.total == D("28.00")


def test_sin_lineas_o_mas_de_200_se_rechaza():
    with pytest.raises(LineasInvalidas):
        calcular_totales([])
    with pytest.raises(LineasInvalidas):
        calcular_totales([EntradaLinea(D("1"), D("1"), D("0"), "0")] * 201)


def test_retencion_renta_sobre_subtotal_e_iva_sobre_iva():
    t = calcular_totales([EntradaLinea(D("1"), D("100.00"), D("0"), "15")])  # subtotal 100, iva 15
    retenciones = calcular_retenciones(
        t,
        [
            TipoRetencionValor(1, "RENTA", D("10.00")),
            TipoRetencionValor(2, "IVA", D("30.00")),
        ],
    )
    assert retenciones[0].base_imponible == D("100.00")
    assert retenciones[0].valor_retenido == D("10.00")
    assert retenciones[1].base_imponible == D("15.00")
    assert retenciones[1].valor_retenido == D("4.50")


def test_retencion_redondea_half_up_a_centavos():
    totales = calcular_totales([EntradaLinea(D("1"), D("50.50"), D("0"), "0")])
    retenciones = calcular_retenciones(totales, [TipoRetencionValor(1, "RENTA", D("1"))])
    assert retenciones[0].base_imponible == D("50.50")
    assert retenciones[0].valor_retenido == D("0.51")
