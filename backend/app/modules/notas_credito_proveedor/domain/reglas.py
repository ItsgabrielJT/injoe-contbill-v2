"""Reglas puras de notas de crédito de proveedor (sin BD ni FastAPI).

Totales con la misma regla de compras (HALF_UP a centavos, sin retenciones). Además:
- tipos válidos: VALORADA (rebaja de valor) y DEVOLUCION (devuelve mercadería).
- reparto del total sobre las cuotas CxP de la compra: por vencimiento, sin exceder el saldo de cada cuota.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from app.modules.notas_credito_proveedor.domain.exceptions import (
    NcAutorizacionInvalida,
    NcLineasInvalidas,
    NcNumeroInvalido,
    NcTipoInvalido,
    NcTotalExcedeSaldo,
)
from app.shared.domain.dinero import CERO, redondear

TIPO_VALORADA = "VALORADA"
TIPO_DEVOLUCION = "DEVOLUCION"
TIPOS_VALIDOS = (TIPO_VALORADA, TIPO_DEVOLUCION)

MAX_LINEAS = 200
LONGITUDES_AUTORIZACION = (10, 37, 49)

IMPUESTO_QUINCE = "15"
IMPUESTO_CINCO = "5"
IMPUESTO_CERO = "0"
IMPUESTO_NO_OBJETO = "no_objeto"
IMPUESTO_EXENTO = "exento_iva"
IMPUESTOS_VALIDOS = (IMPUESTO_QUINCE, IMPUESTO_CINCO, IMPUESTO_CERO, IMPUESTO_NO_OBJETO, IMPUESTO_EXENTO)

_TASAS = {IMPUESTO_QUINCE: Decimal("0.15"), IMPUESTO_CINCO: Decimal("0.05")}
_PATRON_NUMERO = re.compile(r"^\d{1,3}-\d{1,3}-\d{1,9}$")


def normalizar_numero(valor: str) -> str:
    """Devuelve EEE-PPP-SSSSSSSSS. Acepta '1-2-45' o 15 dígitos seguidos; rellena con ceros."""
    limpio = (valor or "").strip()
    if _PATRON_NUMERO.match(limpio):
        estab, punto, secuencia = limpio.split("-")
    elif re.fullmatch(r"\d{15}", limpio):
        estab, punto, secuencia = limpio[:3], limpio[3:6], limpio[6:]
    else:
        raise NcNumeroInvalido()
    return f"{int(estab):03d}-{int(punto):03d}-{int(secuencia):09d}"


def validar_tipo(valor: str) -> str:
    if valor not in TIPOS_VALIDOS:
        raise NcTipoInvalido()
    return valor


def validar_autorizacion(valor: str | None) -> str:
    """Autorización SRI: solo dígitos, de 10, 37 o 49 caracteres."""
    limpio = (valor or "").strip()
    if not limpio.isdigit() or len(limpio) not in LONGITUDES_AUTORIZACION:
        raise NcAutorizacionInvalida()
    return limpio


@dataclass(frozen=True)
class EntradaLinea:
    cantidad: Decimal
    precio_unitario: Decimal
    descuento_porcentaje: Decimal
    tipo_impuesto: str


@dataclass(frozen=True)
class LineaCalculada:
    subtotal: Decimal
    iva: Decimal
    total: Decimal
    descuento: Decimal


def calcular_linea(entrada: EntradaLinea) -> LineaCalculada:
    if entrada.tipo_impuesto not in IMPUESTOS_VALIDOS:
        raise NcLineasInvalidas("TIPO DE IMPUESTO NO VÁLIDO")
    bruto = redondear(entrada.cantidad * entrada.precio_unitario)
    descuento = redondear(bruto * entrada.descuento_porcentaje / Decimal("100"))
    subtotal = redondear(bruto - descuento)
    tasa = _TASAS.get(entrada.tipo_impuesto, CERO)
    iva = redondear(subtotal * tasa) if tasa > 0 else redondear(CERO)
    return LineaCalculada(subtotal=subtotal, iva=iva, total=redondear(subtotal + iva), descuento=descuento)


@dataclass
class Totales:
    subtotal_15: Decimal = CERO
    subtotal_5: Decimal = CERO
    subtotal_0: Decimal = CERO
    subtotal_objeto: Decimal = CERO
    subtotal_exento: Decimal = CERO
    iva_15: Decimal = CERO
    iva_5: Decimal = CERO
    descuento: Decimal = CERO
    total: Decimal = CERO
    lineas: list[LineaCalculada] = field(default_factory=list)

    @property
    def subtotal(self) -> Decimal:
        return redondear(
            self.subtotal_15 + self.subtotal_5 + self.subtotal_0 + self.subtotal_objeto + self.subtotal_exento
        )

    @property
    def imponible(self) -> Decimal:
        return redondear(self.subtotal_15 + self.subtotal_5)

    @property
    def imponible_0(self) -> Decimal:
        return redondear(self.subtotal_0)

    @property
    def iva(self) -> Decimal:
        return redondear(self.iva_15 + self.iva_5)


def calcular_totales(entradas: list[EntradaLinea]) -> Totales:
    if not entradas:
        raise NcLineasInvalidas("LA NOTA DE CRÉDITO DEBE TENER AL MENOS UNA LÍNEA")
    if len(entradas) > MAX_LINEAS:
        raise NcLineasInvalidas(f"LA NOTA DE CRÉDITO NO PUEDE TENER MÁS DE {MAX_LINEAS} LÍNEAS")
    totales = Totales()
    for entrada in entradas:
        linea = calcular_linea(entrada)
        totales.lineas.append(linea)
        totales.descuento = redondear(totales.descuento + linea.descuento)
        if entrada.tipo_impuesto == IMPUESTO_QUINCE:
            totales.subtotal_15 = redondear(totales.subtotal_15 + linea.subtotal)
            totales.iva_15 = redondear(totales.iva_15 + linea.iva)
        elif entrada.tipo_impuesto == IMPUESTO_CINCO:
            totales.subtotal_5 = redondear(totales.subtotal_5 + linea.subtotal)
            totales.iva_5 = redondear(totales.iva_5 + linea.iva)
        elif entrada.tipo_impuesto == IMPUESTO_NO_OBJETO:
            totales.subtotal_objeto = redondear(totales.subtotal_objeto + linea.subtotal)
        elif entrada.tipo_impuesto == IMPUESTO_EXENTO:
            totales.subtotal_exento = redondear(totales.subtotal_exento + linea.subtotal)
        else:
            totales.subtotal_0 = redondear(totales.subtotal_0 + linea.subtotal)
    totales.total = redondear(totales.subtotal + totales.iva)
    return totales


@dataclass(frozen=True)
class CuotaDisponible:
    """Cuota CxP de la compra con su saldo actual (ya bloqueada por quien llama)."""

    id: int
    fecha_vencimiento: date
    saldo: Decimal


def repartir_total(total: Decimal, cuotas: list[CuotaDisponible]) -> list[tuple[int, Decimal]]:
    """Reparte el total en orden de vencimiento (y número de cuota) sin exceder el saldo de cada cuota.

    Rechaza un total mayor que la suma de saldos. Devuelve [(cuota_id, monto)] solo con montos > 0.
    """
    if total <= 0:
        raise NcLineasInvalidas("EL TOTAL DE LA NOTA DE CRÉDITO DEBE SER MAYOR QUE CERO")
    disponibles = sorted((c for c in cuotas if c.saldo > 0), key=lambda c: (c.fecha_vencimiento, c.id))
    if sum((c.saldo for c in disponibles), CERO) < total:
        raise NcTotalExcedeSaldo()
    restante = total
    reparto: list[tuple[int, Decimal]] = []
    for cuota in disponibles:
        if restante <= 0:
            break
        monto = min(cuota.saldo, restante)
        reparto.append((cuota.id, redondear(monto)))
        restante = redondear(restante - monto)
    return reparto
