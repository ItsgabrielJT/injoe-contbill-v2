"""Normalización de valores de listado: texto en MAYÚSCULAS, fechas dd/mm/yyyy y fecha-hora de Guayaquil."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from app.shared.infrastructure.reloj import ZONA_ECUADOR

PREFIJOS_FORMULA = ("=", "+", "-", "@", "\t", "\r", "\n")


def formato_fecha_hora(valor: datetime) -> str:
    """dd/mm/yyyy HH:MM en hora de Guayaquil. Un datetime sin zona se asume ya en hora de Guayaquil."""
    if valor.tzinfo is not None:
        valor = valor.astimezone(ZONA_ECUADOR)
    return valor.strftime("%d/%m/%Y %H:%M")


def valor_celda(valor: object) -> object:
    """Valor listo para escribir: None vacío, listas unidas, fechas dd/mm/yyyy, texto en MAYÚSCULAS.
    Decimal, int y float se conservan como número."""
    if valor is None:
        return ""
    if isinstance(valor, bool):
        return "SÍ" if valor else "NO"
    if isinstance(valor, (list, tuple, set)):
        return ", ".join("" if item is None else str(item).upper() for item in valor)
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    if isinstance(valor, (Decimal, int, float)):
        return valor
    return str(valor).upper()


def neutralizar_formula(valor: object) -> object:
    """Un texto que empiece con =, +, -, @ o tabulación se escribe con apóstrofe delante (no se ejecuta como fórmula)."""
    if isinstance(valor, str) and valor.startswith(PREFIJOS_FORMULA):
        return "'" + valor
    return valor
