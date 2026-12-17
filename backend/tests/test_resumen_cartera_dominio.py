"""Resumen de cartera: reglas puras (tramos de antigüedad, rango de fechas) y estado de cuenta (sin BD)."""

from datetime import date
from decimal import Decimal

import pytest

from app.modules.resumen_cartera.domain import estado as ec
from app.modules.resumen_cartera.domain import reglas
from app.modules.resumen_cartera.domain.exceptions import FechasInvalidas

CORTE = date(2026, 3, 1)


@pytest.mark.parametrize(
    ("dias", "tramo"),
    [
        (None, reglas.TRAMO_POR_VENCER),
        (0, reglas.TRAMO_POR_VENCER),
        (1, reglas.TRAMO_1_30),
        (30, reglas.TRAMO_1_30),
        (31, reglas.TRAMO_31_60),
        (60, reglas.TRAMO_31_60),
        (61, reglas.TRAMO_61_90),
        (90, reglas.TRAMO_61_90),
        (91, reglas.TRAMO_MAS_90),
    ],
)
def test_tramos_en_las_fronteras(dias, tramo):
    assert reglas.tramo_antiguedad(dias) == tramo


def test_dias_vencidos_solo_con_saldo_y_vencida():
    assert reglas.dias_vencidos(Decimal("10"), date(2026, 2, 1), CORTE) == 28
    assert reglas.dias_vencidos(Decimal("10"), CORTE, CORTE) is None  # vence hoy = por vencer
    assert reglas.dias_vencidos(Decimal("10"), date(2026, 3, 5), CORTE) is None  # aún no vence
    assert reglas.dias_vencidos(Decimal("0"), date(2026, 2, 1), CORTE) is None  # sin saldo


def test_rango_de_fechas_invalido():
    with pytest.raises(FechasInvalidas):
        reglas.validar_rango(date(2026, 3, 2), date(2026, 3, 1))
    reglas.validar_rango(None, date(2026, 3, 1))
    reglas.validar_rango(date(2026, 3, 1), date(2026, 3, 1))


def _cuota(id_, venc, monto, retencion="0", emision=date(2026, 1, 10), numero=1, documento=1, tipo="COM"):
    return ec.CuotaEC(
        id=id_,
        tipo_documento=tipo,
        documento_id=documento,
        numero_documento=f"001-001-{documento:09d}",
        numero_cuota=numero,
        fecha_emision=emision,
        fecha_vencimiento=venc,
        monto=Decimal(monto),
        retencion=Decimal(retencion),
    )


def test_saldo_corrido_y_saldo_inicial():
    cuotas = [
        _cuota(1, date(2026, 2, 10), "100.00", numero=1, documento=1),
        _cuota(2, date(2026, 3, 10), "200.00", numero=2, documento=1),
        _cuota(3, date(2026, 1, 20), "50.00", emision=date(2026, 1, 20), numero=1, documento=2),
    ]
    abonos = [
        ec.AbonoEC(cuota_id=1, tipo=ec.ABONO_PAGO, fecha=date(2026, 1, 25), numero="000000001", numero_cuota=1, monto=Decimal("30.00"), documento_id=101),
        ec.AbonoEC(cuota_id=1, tipo=ec.ABONO_NOTA_CREDITO, fecha=date(2026, 2, 5), numero="001-001-000000009", numero_cuota=1, monto=Decimal("20.00"), documento_id=55),
    ]
    # Documento 1 = cuotas 1 y 2 (emisión 10/01: cargo 300). Documento 2 = cuota 3 (emisión 20/01: cargo 50).
    # Pago 30 el 25/01. Nota de crédito 20 el 05/02.
    completo = ec.calcular_estado(cuotas, abonos, CORTE)
    assert [(m.tipo, m.cargo, m.abono, m.saldo) for m in completo.movimientos] == [
        (ec.MOV_DOCUMENTO, Decimal("300.00"), Decimal("0"), Decimal("300.00")),
        (ec.MOV_DOCUMENTO, Decimal("50.00"), Decimal("0"), Decimal("350.00")),
        (ec.MOV_PAGO, Decimal("0"), Decimal("30.00"), Decimal("320.00")),
        (ec.MOV_NOTA_CREDITO, Decimal("0"), Decimal("20.00"), Decimal("300.00")),
    ]
    assert completo.saldo_final == Decimal("300.00")

    # Desde febrero: saldo inicial = 300 + 50 - 30 = 320; solo entra la nota de crédito.
    estado = ec.calcular_estado(cuotas, abonos, CORTE, desde=date(2026, 2, 1))
    assert estado.saldo_inicial == Decimal("320.00")
    assert [(m.tipo, m.cargo, m.abono, m.saldo) for m in estado.movimientos] == [
        (ec.MOV_NOTA_CREDITO, Decimal("0"), Decimal("20.00"), Decimal("300.00")),
    ]
    assert estado.cargos == Decimal("0")
    assert estado.abonos == Decimal("20.00")
    assert estado.saldo_final == Decimal("300.00")
    assert estado.saldo_pendiente_cuotas == Decimal("300.00")


def test_retencion_es_abono_y_reduce_saldo_de_la_cuota():
    cuotas = [_cuota(1, date(2026, 2, 10), "100.00", retencion="20.00")]
    estado = ec.calcular_estado(cuotas, [], CORTE)
    tipos = [(m.tipo, m.cargo, m.abono) for m in estado.movimientos]
    assert tipos == [
        (ec.MOV_DOCUMENTO, Decimal("100.00"), Decimal("0")),
        (ec.MOV_RETENCION, Decimal("0"), Decimal("20.00")),
    ]
    assert estado.saldo_final == Decimal("80.00")
    assert estado.saldo_pendiente_cuotas == Decimal("80.00")
    assert estado.cuotas_pendientes[0].saldo == Decimal("80.00")


def test_corte_excluye_documentos_y_abonos_posteriores():
    cuotas = [
        _cuota(1, date(2026, 4, 10), "100.00", emision=date(2026, 3, 15)),  # emitida después del corte
        _cuota(2, date(2026, 2, 10), "40.00", emision=date(2026, 1, 10), documento=2),
    ]
    abonos = [
        ec.AbonoEC(cuota_id=2, tipo=ec.ABONO_COBRO, fecha=date(2026, 3, 2), numero="000000003", numero_cuota=1, monto=Decimal("15.00"), documento_id=77),
    ]
    estado = ec.calcular_estado(cuotas, abonos, CORTE)
    assert estado.cargos == Decimal("40.00")
    assert estado.abonos == Decimal("0")
    assert estado.saldo_final == Decimal("40.00")
    assert [p.id for p in estado.cuotas_pendientes] == [2]


def test_cuotas_pendientes_con_antiguedad_y_saldo_a_la_fecha_de_corte():
    cuotas = [
        _cuota(1, date(2026, 2, 1), "100.00", documento=1),  # 28 días vencida
        _cuota(2, date(2025, 12, 1), "100.00", documento=2),  # 90 días vencida
        _cuota(3, date(2026, 6, 1), "100.00", documento=3),  # por vencer
    ]
    abonos = [
        ec.AbonoEC(cuota_id=2, tipo=ec.ABONO_PAGO, fecha=date(2026, 2, 1), numero="000000002", numero_cuota=1, monto=Decimal("100.00"), documento_id=88),
    ]
    estado = ec.calcular_estado(cuotas, abonos, CORTE)
    pendientes = {p.id: (p.saldo, p.dias, p.cartera) for p in estado.cuotas_pendientes}
    assert pendientes == {
        1: (Decimal("100.00"), 28, reglas.TRAMO_1_30),
        3: (Decimal("100.00"), None, reglas.TRAMO_POR_VENCER),
    }
    assert estado.saldo_pendiente_cuotas == estado.saldo_final == Decimal("200.00")


def test_nota_de_credito_y_cobro_etiquetas():
    cuotas = [_cuota(1, date(2026, 2, 10), "100.00", tipo="FAC", documento=7)]
    abonos = [ec.AbonoEC(cuota_id=1, tipo=ec.ABONO_COBRO, fecha=date(2026, 2, 1), numero="000000004", numero_cuota=1, monto=Decimal("10.00"), documento_id=44)]
    estado = ec.calcular_estado(cuotas, abonos, CORTE)
    assert [m.comprobante for m in estado.movimientos] == [
        "FACTURA 001-001-000000007",
        "COBRO 000000004",
    ]
    assert [(m.documento_tipo, m.documento_id) for m in estado.movimientos] == [
        ("FACTURA", 7),
        ("COBRO", 44),
    ]


def test_cada_movimiento_lleva_tipo_e_id_de_origen():
    cuotas = [_cuota(1, date(2026, 2, 10), "100.00", retencion="20.00", documento=9, tipo="NVC")]
    abonos = [
        ec.AbonoEC(cuota_id=1, tipo=ec.ABONO_PAGO, fecha=date(2026, 1, 20), numero="000000005", numero_cuota=1, monto=Decimal("30.00"), documento_id=501),
        ec.AbonoEC(cuota_id=1, tipo=ec.ABONO_NOTA_CREDITO, fecha=date(2026, 1, 25), numero="001-001-000000003", numero_cuota=1, monto=Decimal("5.00"), documento_id=601),
    ]
    estado = ec.calcular_estado(cuotas, abonos, CORTE)
    assert [(m.documento_tipo, m.documento_id) for m in estado.movimientos] == [
        ("NOTA_VENTA_COMPRA", 9),  # cargo del documento (10/01)
        ("RETENCION", 9),  # misma fecha, después del cargo; enlaza con el documento de origen
        ("PAGO", 501),  # 20/01
        ("NOTA_CREDITO_PROVEEDOR", 601),  # 25/01
    ]
