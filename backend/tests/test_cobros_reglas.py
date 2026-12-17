"""Reglas puras de cobros a clientes: cuenta bancaria, documento, fecha y anulación (espejo de pagos).

Incluye las reglas de cobro sobre cuotas CxC (abono y devolución sin retención).
"""

from datetime import date
from decimal import Decimal

import pytest

from app.modules.cobros.domain import reglas
from app.modules.cuentas_por_cobrar.domain import reglas as reglas_cxc
from app.modules.cuentas_por_cobrar.domain.exceptions import AbonoInvalido, DevolucionInvalida


def test_cuenta_bancaria_solo_para_formas_bancarias():
    for codigo in ("TRA001", "DEP001", "DBA001", "TDE001"):
        assert reglas.requiere_cuenta_bancaria(codigo)
    assert not reglas.requiere_cuenta_bancaria("EFE001")
    assert not reglas.requiere_cuenta_bancaria("CHE001")


def test_documento_obligatorio_salvo_efectivo():
    assert not reglas.requiere_numero_documento("EFE001")
    assert reglas.requiere_numero_documento("TRA001")
    assert reglas.requiere_numero_documento("CHE001")


def test_documento_efectivo_autogenerado_con_id():
    documento = reglas.documento_efectivo(7)
    assert documento.startswith("EFE-7-")
    assert documento == documento.upper()


def test_texto_en_mayusculas_y_vacio_es_none():
    assert reglas.texto("  abono enero ") == "ABONO ENERO"
    assert reglas.texto("   ") is None
    assert reglas.texto(None) is None


def test_fecha_no_futura():
    hoy = date(2026, 12, 16)
    assert reglas.fecha_permitida(date(2026, 12, 16), hoy)
    assert reglas.fecha_permitida(date(2026, 1, 1), hoy)
    assert not reglas.fecha_permitida(date(2026, 12, 17), hoy)


def test_solo_se_anula_un_cobro_procesado():
    assert reglas.puede_anular("PROCESADO")
    assert not reglas.puede_anular("ANULADO")
    assert not reglas.puede_anular(None)


def test_numero_con_nueve_digitos():
    assert reglas.numero_texto(12) == "000000012"


def test_abono_sobre_cuota_cxc_pasa_a_parcial_y_luego_pagada():
    saldo, estado = reglas_cxc.aplicar_abono(Decimal("100.00"), Decimal("100.00"), "PENDIENTE", Decimal("40.00"))
    assert (saldo, estado) == (Decimal("60.00"), "PARCIAL")
    saldo, estado = reglas_cxc.aplicar_abono(Decimal("100.00"), saldo, estado, Decimal("60.00"))
    assert (saldo, estado) == (Decimal("0.00"), "PAGADA")


def test_abono_mayor_al_saldo_y_cuota_anulada_se_rechazan():
    with pytest.raises(AbonoInvalido):
        reglas_cxc.aplicar_abono(Decimal("100.00"), Decimal("30.00"), "PARCIAL", Decimal("31.00"))
    with pytest.raises(AbonoInvalido):
        reglas_cxc.aplicar_abono(Decimal("100.00"), Decimal("0.00"), "ANULADA", Decimal("1.00"))


def test_devolucion_recupera_saldo_y_no_supera_lo_cobrado():
    saldo, estado = reglas_cxc.devolver_abono(Decimal("100.00"), Decimal("60.00"), "PARCIAL", Decimal("40.00"))
    assert (saldo, estado) == (Decimal("100.00"), "PENDIENTE")
    with pytest.raises(DevolucionInvalida):
        reglas_cxc.devolver_abono(Decimal("100.00"), Decimal("100.00"), "PENDIENTE", Decimal("1.00"))
