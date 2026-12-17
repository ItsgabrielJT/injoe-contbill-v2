"""Dinero: Decimal con redondeo HALF_UP a centavos y formato 1,234.56 (funciones puras)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENTAVO = Decimal("0.01")
CERO = Decimal("0")


def a_decimal(valor: object) -> Decimal:
    """Convierte a Decimal. None cuenta como cero. Booleanos y textos no numéricos se rechazan."""
    if valor is None:
        return CERO
    if isinstance(valor, Decimal):
        return valor
    if isinstance(valor, bool):
        raise TypeError("Un booleano no es un monto")
    if isinstance(valor, int):
        return Decimal(valor)
    if isinstance(valor, float):
        return Decimal(str(valor))
    if isinstance(valor, str):
        try:
            return Decimal(valor.strip())
        except InvalidOperation as exc:
            raise ValueError(f"Monto no numérico: {valor!r}") from exc
    raise TypeError(f"Tipo no soportado para monto: {type(valor).__name__}")


def redondear(valor: object) -> Decimal:
    """Redondea a 2 decimales con HALF_UP (0.125 -> 0.13, -0.125 -> -0.13)."""
    return a_decimal(valor).quantize(CENTAVO, rounding=ROUND_HALF_UP)


def formatear(valor: object, simbolo: str = "") -> str:
    """Formato de pantalla y documentos: miles con coma y dos decimales. Ej.: 1,234.56 o $1,234.56 con símbolo."""
    cantidad = redondear(valor)
    signo = "-" if cantidad < 0 else ""
    return f"{signo}{simbolo}{abs(cantidad):,.2f}"
