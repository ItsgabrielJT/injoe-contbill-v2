"""Reglas puras de notas de venta en compras: número, autorización y totales (sin BD)."""

from decimal import Decimal

import pytest

from app.modules.notas_venta_compra.domain import reglas
from app.modules.notas_venta_compra.domain.exceptions import (
    NotaAutorizacionInvalida,
    NotaLineasInvalidas,
    NotaNumeroInvalido,
)


def test_normalizar_numero_acepta_formato_corto_y_largo():
    assert reglas.normalizar_numero("1-2-45") == "001-002-000000045"
    assert reglas.normalizar_numero("001002000000045") == "001-002-000000045"


def test_normalizar_numero_rechaza_formato_invalido():
    with pytest.raises(NotaNumeroInvalido):
        reglas.normalizar_numero("ABC")


@pytest.mark.parametrize("valor", ["1" * 10, "1" * 37, "1" * 49])
def test_autorizacion_de_10_37_o_49_digitos(valor):
    assert reglas.validar_autorizacion(valor) == valor


@pytest.mark.parametrize("valor", ["1" * 11, "A" * 10, "", None])
def test_autorizacion_invalida(valor):
    with pytest.raises(NotaAutorizacionInvalida):
        reglas.validar_autorizacion(valor)


def test_totales_por_tarifa_sin_retenciones():
    totales = reglas.calcular_totales(
        [
            reglas.EntradaLinea(Decimal("2"), Decimal("10"), Decimal("0"), "15"),
            reglas.EntradaLinea(Decimal("1"), Decimal("100"), Decimal("10"), "5"),
            reglas.EntradaLinea(Decimal("1"), Decimal("50"), Decimal("0"), "0"),
            reglas.EntradaLinea(Decimal("1"), Decimal("30"), Decimal("0"), "exento_iva"),
        ]
    )
    assert totales.subtotal_15 == Decimal("20.00")
    assert totales.iva_15 == Decimal("3.00")
    assert totales.subtotal_5 == Decimal("90.00")
    assert totales.iva_5 == Decimal("4.50")
    assert totales.imponible_0 == Decimal("50.00")
    assert totales.subtotal_exento == Decimal("30.00")
    assert totales.iva == Decimal("7.50")
    assert totales.total == Decimal("197.50")
    assert totales.descuento == Decimal("10.00")


def test_sin_lineas_o_tipo_invalido_falla():
    with pytest.raises(NotaLineasInvalidas):
        reglas.calcular_totales([])
    with pytest.raises(NotaLineasInvalidas):
        reglas.calcular_linea(reglas.EntradaLinea(Decimal("1"), Decimal("1"), Decimal("0"), "99"))


def test_etiqueta_tarifa_mixta_y_simple():
    assert reglas.etiqueta_tarifa(["15", "15"]) == "15%"
    assert reglas.etiqueta_tarifa(["15", "0"]) == "MIXTO"
    assert reglas.etiqueta_tarifa([]) == ""
