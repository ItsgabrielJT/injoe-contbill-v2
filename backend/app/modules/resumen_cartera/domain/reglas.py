"""Reglas puras del resumen de cartera: tramos de antigüedad, etiquetas y validación de fechas (sin BD ni FastAPI)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.modules.resumen_cartera.domain.exceptions import FechasInvalidas
from app.shared.domain.dinero import CERO

TIPO_PROVEEDOR = "PROVEEDOR"
TIPO_CLIENTE = "CLIENTE"

TRAMO_POR_VENCER = "POR_VENCER"
TRAMO_1_30 = "1_30"
TRAMO_31_60 = "31_60"
TRAMO_61_90 = "61_90"
TRAMO_MAS_90 = "MAS_90"
TRAMOS = (TRAMO_POR_VENCER, TRAMO_1_30, TRAMO_31_60, TRAMO_61_90, TRAMO_MAS_90)

ETIQUETA_DOCUMENTO = {
    "COM": "COMPRA",
    "NVC": "NOTA DE VENTA EN COMPRA",
    "FAC": "FACTURA",
}


def dias_vencidos(saldo: Decimal, fecha_vencimiento: date, corte: date) -> int | None:
    """Días desde el vencimiento a la fecha de corte; None si no tiene saldo o aún no vence (vence hoy = por vencer)."""
    if saldo > CERO and fecha_vencimiento < corte:
        return (corte - fecha_vencimiento).days
    return None


def tramo_antiguedad(dias: int | None) -> str:
    """0 días o sin vencer = POR VENCER; 1-30; 31-60; 61-90; más de 90."""
    if dias is None or dias <= 0:
        return TRAMO_POR_VENCER
    if dias <= 30:
        return TRAMO_1_30
    if dias <= 60:
        return TRAMO_31_60
    if dias <= 90:
        return TRAMO_61_90
    return TRAMO_MAS_90


def validar_rango(desde: date | None, hasta: date | None) -> None:
    if desde is not None and hasta is not None and desde > hasta:
        raise FechasInvalidas()
