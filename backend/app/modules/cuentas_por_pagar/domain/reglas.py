"""Reglas puras de cuentas por pagar: estados, cartera, días vencidos, retención y abonos (sin BD ni FastAPI)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.modules.cuentas_por_pagar.domain.exceptions import AbonoInvalido, DevolucionInvalida, TipoDocumentoInvalido
from app.shared.domain.dinero import CERO, redondear
from app.shared.domain.reparto import estado_cuota

COMPRA = "COM"
NOTA_VENTA_COMPRA = "NVC"
TIPOS_DOCUMENTO = (COMPRA, NOTA_VENTA_COMPRA)

ESTADO_PENDIENTE = "PENDIENTE"
ESTADO_PARCIAL = "PARCIAL"
ESTADO_VENCIDA = "VENCIDA"
ESTADO_PAGADA = "PAGADA"
ESTADO_ANULADA = "ANULADA"
ESTADOS_ALMACENADOS = (ESTADO_PENDIENTE, ESTADO_PARCIAL, ESTADO_PAGADA, ESTADO_ANULADA)
ESTADOS_VISIBLES = (ESTADO_PENDIENTE, ESTADO_PARCIAL, ESTADO_VENCIDA, ESTADO_PAGADA, ESTADO_ANULADA)

CARTERA_POR_VENCER = "POR_VENCER"
CARTERA_1_30 = "1_30"
CARTERA_31_60 = "31_60"
CARTERA_61_90 = "61_90"
CARTERA_MAS_90 = "MAS_90"
CARTERAS = (CARTERA_POR_VENCER, CARTERA_1_30, CARTERA_31_60, CARTERA_61_90, CARTERA_MAS_90)

def validar_tipo_documento(tipo: str) -> str:
    if tipo not in TIPOS_DOCUMENTO:
        raise TipoDocumentoInvalido()
    return tipo


def monto_pagable(monto: object, retencion: object) -> Decimal:
    """Parte de la cuota que el proveedor cobra: monto menos retención. Es el tope del saldo."""
    return redondear(monto) - redondear(retencion)


def pagado_cuota(monto: object, retencion: object, saldo: object) -> Decimal:
    """Lo pagado de la cuota sin contar la retención: monto - retención - saldo."""
    return monto_pagable(monto, retencion) - redondear(saldo)


def estado_de_cuota(monto: object, retencion: object, saldo: object) -> str:
    """Estado guardado con la retención descontada: PAGADA si el saldo es 0 (p. ej. retención == monto)."""
    return estado_cuota(monto_pagable(monto, retencion), saldo)


def dias_vencidos(saldo: Decimal, fecha_vencimiento: date, hoy: date) -> int | None:
    """Días desde el vencimiento solo si la cuota tiene saldo y ya venció; None en otro caso."""
    if saldo > CERO and fecha_vencimiento < hoy:
        return (hoy - fecha_vencimiento).days
    return None


def tramo_cartera(dias: int | None) -> str:
    if dias is None or dias <= 0:
        return CARTERA_POR_VENCER
    if dias <= 30:
        return CARTERA_1_30
    if dias <= 60:
        return CARTERA_31_60
    if dias <= 90:
        return CARTERA_61_90
    return CARTERA_MAS_90


def estado_visible(estado_almacenado: str, saldo: Decimal, dias: int | None) -> str:
    """ANULADA si se anuló; PAGADA si no hay saldo; VENCIDA si tiene saldo y ya venció; si no, el estado guardado."""
    if estado_almacenado == ESTADO_ANULADA:
        return ESTADO_ANULADA
    if saldo <= CERO:
        return ESTADO_PAGADA
    if dias is not None:
        return ESTADO_VENCIDA
    if estado_almacenado == ESTADO_PARCIAL:
        return ESTADO_PARCIAL
    return ESTADO_PENDIENTE


def estado_cartera_documento(anulado: bool, saldo: Decimal, pagado: Decimal, pendiente: Decimal) -> str:
    if anulado:
        return ESTADO_ANULADA
    if saldo <= CERO:
        return ESTADO_PAGADA
    if pendiente > CERO:
        return ESTADO_VENCIDA
    if pagado > CERO:
        return ESTADO_PARCIAL
    return ESTADO_PENDIENTE


def tipo_identificacion(identificacion: str | None) -> str:
    valor = identificacion or ""
    if len(valor) == 13 and valor.isdigit():
        return "RUC"
    if len(valor) == 10 and valor.isdigit():
        return "CÉDULA"
    return "PASAPORTE"


def aplicar_abono(
    monto: Decimal, saldo: Decimal, estado: str, abono: object, *, retencion: object
) -> tuple[Decimal, str]:
    """Nuevo saldo y estado tras un abono. Rechaza abono <= 0, abono mayor al saldo y cuota anulada.
    El saldo nunca supera monto - retención."""
    if estado == ESTADO_ANULADA:
        raise AbonoInvalido("LA CUOTA ESTÁ ANULADA")
    valor = redondear(abono)
    if valor <= CERO:
        raise AbonoInvalido("EL ABONO DEBE SER MAYOR QUE CERO")
    saldo_actual = redondear(saldo)
    if valor > saldo_actual:
        raise AbonoInvalido(f"EL ABONO ({valor}) SUPERA EL SALDO DE LA CUOTA ({saldo_actual})")
    nuevo_saldo = saldo_actual - valor
    return nuevo_saldo, estado_de_cuota(monto, retencion, nuevo_saldo)


def devolver_abono(
    monto: Decimal, saldo: Decimal, estado: str, devolucion: object, *, retencion: object
) -> tuple[Decimal, str]:
    """Nuevo saldo y estado tras devolver un abono. Rechaza devolver más de lo abonado y cuota anulada."""
    if estado == ESTADO_ANULADA:
        raise DevolucionInvalida("LA CUOTA ESTÁ ANULADA")
    valor = redondear(devolucion)
    if valor <= CERO:
        raise DevolucionInvalida("LA DEVOLUCIÓN DEBE SER MAYOR QUE CERO")
    nuevo_saldo = redondear(saldo) + valor
    if nuevo_saldo > monto_pagable(monto, retencion):
        raise DevolucionInvalida("LA DEVOLUCIÓN SUPERA LO ABONADO A LA CUOTA")
    return nuevo_saldo, estado_de_cuota(monto, retencion, nuevo_saldo)
