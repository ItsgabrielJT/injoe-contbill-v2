"""Reglas puras de compras: número, autorización, totales por tarifa y retenciones (sin BD ni FastAPI).

Redondeo HALF_UP a centavos, igual que facturación. Totales de cabecera:
- subtotal: suma de subtotales (15%, 5%, 0%, no objeto, exento).
- imponible: subtotales 15% + 5%. imponible_0: subtotal 0%.
- iva: IVA 15% + IVA 5%. total: subtotal + IVA + ICE + IRBPNR.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

from app.modules.compras.domain.exceptions import AutorizacionInvalida, LineasInvalidas, NumeroInvalido
from app.shared.domain.dinero import CERO, a_decimal, redondear

MAX_LINEAS = 200
LONGITUDES_AUTORIZACION = (10, 37, 49)

IMPUESTO_QUINCE = "15"
IMPUESTO_CINCO = "5"
IMPUESTO_CERO = "0"
IMPUESTO_NO_OBJETO = "no_objeto"
IMPUESTO_EXENTO = "exento_iva"
IMPUESTOS_VALIDOS = (IMPUESTO_QUINCE, IMPUESTO_CINCO, IMPUESTO_CERO, IMPUESTO_NO_OBJETO, IMPUESTO_EXENTO)

RETENCION_RENTA = "RENTA"
RETENCION_IVA = "IVA"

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
        raise NumeroInvalido()
    return f"{int(estab):03d}-{int(punto):03d}-{int(secuencia):09d}"


def validar_autorizacion(valor: str | None) -> str:
    """Autorización SRI: solo dígitos, de 10, 37 o 49 caracteres."""
    limpio = (valor or "").strip()
    if not limpio.isdigit() or len(limpio) not in LONGITUDES_AUTORIZACION:
        raise AutorizacionInvalida()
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
        raise LineasInvalidas("TIPO DE IMPUESTO NO VÁLIDO")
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
    ice: Decimal = CERO
    irbpnr: Decimal = CERO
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
        raise LineasInvalidas("LA COMPRA DEBE TENER AL MENOS UNA LÍNEA")
    if len(entradas) > MAX_LINEAS:
        raise LineasInvalidas(f"LA COMPRA NO PUEDE TENER MÁS DE {MAX_LINEAS} LÍNEAS")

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
    totales.total = redondear(
        totales.subtotal
        + totales.iva
        + totales.ice
        + totales.irbpnr
    )
    return totales


@dataclass(frozen=True)
class TipoRetencionValor:
    tipo_retencion_id: int
    tipo: str  # RENTA o IVA
    porcentaje: Decimal


@dataclass(frozen=True)
class RetencionCalculada:
    tipo_retencion_id: int
    tipo: str
    base_imponible: Decimal
    porcentaje: Decimal
    valor_retenido: Decimal


def calcular_retenciones(totales: Totales, tipos: list[TipoRetencionValor]) -> list[RetencionCalculada]:
    """RENTA: base = subtotal sin impuestos. IVA: base = IVA. Valor HALF_UP a centavos."""
    resultado: list[RetencionCalculada] = []
    for tipo in tipos:
        if tipo.tipo == RETENCION_RENTA:
            base = totales.subtotal
        elif tipo.tipo == RETENCION_IVA:
            base = totales.iva
        else:
            raise LineasInvalidas("TIPO DE RETENCIÓN NO VÁLIDO")
        porcentaje = a_decimal(tipo.porcentaje)
        valor = redondear(base * porcentaje / Decimal("100"))
        resultado.append(
            RetencionCalculada(
                tipo_retencion_id=tipo.tipo_retencion_id,
                tipo=tipo.tipo,
                base_imponible=base,
                porcentaje=porcentaje,
                valor_retenido=valor,
            )
        )
    return resultado


ETIQUETA_MIXTO = "MIXTO"
_ETIQUETAS_TARIFA = {
    IMPUESTO_QUINCE: "15%",
    IMPUESTO_CINCO: "5%",
    IMPUESTO_CERO: "0%",
    IMPUESTO_NO_OBJETO: "NO OBJETO",
    IMPUESTO_EXENTO: "EXENTO",
}


def etiqueta_tarifa(tipos: list[str]) -> str:
    """Columna % de la lista: la tarifa si todas las líneas comparten impuesto, MIXTO si no."""
    distintos = set(tipos)
    if len(distintos) == 1:
        return _ETIQUETAS_TARIFA.get(next(iter(distintos)), "")
    if not distintos:
        return ""
    return ETIQUETA_MIXTO
