from decimal import Decimal

import pytest

from app.shared.domain.dinero import a_decimal, formatear, redondear


def test_redondeo_half_up_en_ambos_signos():
    assert redondear(Decimal("0.125")) == Decimal("0.13")
    assert redondear(Decimal("-0.125")) == Decimal("-0.13")


def test_formato_miles_y_dos_decimales():
    assert formatear(1234.5) == "1,234.50"
    assert formatear(Decimal("1234567.891")) == "1,234,567.89"


def test_formato_con_simbolo_y_negativos():
    assert formatear(Decimal("-1234.5"), "$") == "-$1,234.50"
    assert formatear(0, "$") == "$0.00"


def test_none_cuenta_como_cero_y_booleano_se_rechaza():
    assert a_decimal(None) == Decimal("0")
    with pytest.raises(TypeError):
        a_decimal(True)


def test_texto_no_numerico_se_rechaza():
    with pytest.raises(ValueError):
        a_decimal("abc")
