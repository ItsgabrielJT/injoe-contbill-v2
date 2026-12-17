"""Reglas puras de comprobantes recibidos: estado derivado, receptor, tipo de comprobante, IVA, clave y descuentos."""

from __future__ import annotations

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.modules.inventario.domain.entities import TipoImpuesto

ESTADO_PENDIENTE = "PENDIENTE"
ESTADO_PROCESADO = "PROCESADO"
ESTADO_HOMOLOGADO = "HOMOLOGADO"
ESTADO_REGISTRADO = "REGISTRADO"

TIPO_FACTURA = "FACTURA"
PATRON_CLAVE = re.compile(r"\d{49}")
_DOS = Decimal("0.01")
_CIEN = Decimal("100")

# codigoPorcentaje del SRI (IVA, código 2) → tipo de IVA de injoe. Sin equivalente: 2, 3, 8 y 10.
TIPO_IVA_POR_CODIGO: dict[str, TipoImpuesto] = {
    "0": TipoImpuesto.CERO,
    "4": TipoImpuesto.QUINCE,
    "5": TipoImpuesto.CINCO,
    "6": TipoImpuesto.NO_OBJETO,
    "7": TipoImpuesto.EXENTO_IVA,
}

# Tarifa numérica del ítem (columna TARIFA IVA). Para tarifas sin equivalente se muestra la tarifa del SRI.
TARIFA_POR_CODIGO: dict[str, Decimal] = {
    "0": Decimal("0"),
    "2": Decimal("12"),
    "3": Decimal("14"),
    "4": Decimal("15"),
    "5": Decimal("5"),
    "6": Decimal("0"),
    "7": Decimal("0"),
    "8": Decimal("8"),
    "10": Decimal("13"),
}


def derivar_estado(total_items: int, homologados: int) -> str:
    """0 homologados → PENDIENTE; algunos → PROCESADO; todos → HOMOLOGADO."""
    if homologados <= 0 or total_items <= 0:
        return ESTADO_PENDIENTE
    if homologados >= total_items:
        return ESTADO_HOMOLOGADO
    return ESTADO_PROCESADO


def esta_homologado(producto_id: int | None, servicio_id: int | None) -> bool:
    return producto_id is not None or servicio_id is not None


def es_factura(raw: str | None) -> bool:
    return (raw or "").strip().upper() == TIPO_FACTURA


def receptor_corresponde(ruc_empresa: str, receptor: str | None) -> bool:
    """El receptor debe ser el RUC de la empresa o su cédula base (10 primeros dígitos del RUC)."""
    if not receptor or not ruc_empresa:
        return False
    receptor = receptor.strip()
    ruc = ruc_empresa.strip()
    return receptor == ruc or receptor == ruc[:10]


def tipo_identificacion(identificacion: str) -> str:
    """Tipo por longitud: 13 → RUC, 10 → CEDULA, resto → PASAPORTE."""
    largo = len(identificacion.strip())
    if largo == 13:
        return "RUC"
    if largo == 10:
        return "CEDULA"
    return "PASAPORTE"


def tarifa_iva(codigo_porcentaje: str | None) -> Decimal:
    return TARIFA_POR_CODIGO.get((codigo_porcentaje or "").strip(), Decimal("0"))


def tipo_iva_por_tarifa(tarifa: Decimal) -> TipoImpuesto:
    """Fallback para datos sin codigoPorcentaje: 15 → 15 %, 5 → 5 %, otro → 0."""
    if tarifa == Decimal("15"):
        return TipoImpuesto.QUINCE
    if tarifa == Decimal("5"):
        return TipoImpuesto.CINCO
    return TipoImpuesto.CERO


def tipo_iva_del_item(codigo_porcentaje: str | None, tarifa: Decimal) -> TipoImpuesto | None:
    """Tipo de IVA de compras del ítem. None si el código del SRI no tiene equivalente en injoe."""
    if not codigo_porcentaje:
        return tipo_iva_por_tarifa(tarifa)
    return TIPO_IVA_POR_CODIGO.get(codigo_porcentaje.strip())


def _digito_verificador_mod11(base: str) -> int:
    """Dígito verificador del SRI (módulo 11, factores 2..7 de derecha a izquierda)."""
    total = 0
    for indice, digito in enumerate(reversed(base)):
        total += int(digito) * (2 + indice % 6)
    resultado = 11 - total % 11
    if resultado == 11:
        return 0
    if resultado == 10:
        return 1
    return resultado


def clave_corresponde_documento(
    clave: str,
    *,
    fecha_emision: date,
    ruc: str,
    establecimiento: str,
    punto_emision: str,
    secuencial: str,
    clave_del_xml: str | None,
) -> bool:
    """Valida la clave de acceso contra los datos del XML subido.

    49 dígitos, fecha ddmmaaaa = fechaEmision, tipo 01 (factura), RUC emisor, estab+ptoEmi, secuencial y DV módulo 11.
    Si el XML trae claveAcceso, debe coincidir con la clave usada.
    """
    if not PATRON_CLAVE.fullmatch(clave):
        return False
    if clave_del_xml is not None and clave_del_xml != clave:
        return False
    if clave[0:8] != fecha_emision.strftime("%d%m%Y"):
        return False
    if clave[8:10] != "01":
        return False
    if clave[10:23] != ruc:
        return False
    if clave[24:27] != establecimiento.zfill(3) or clave[27:30] != punto_emision.zfill(3):
        return False
    if clave[30:39] != secuencial.zfill(9):
        return False
    return int(clave[48]) == _digito_verificador_mod11(clave[:48])


def descuento_porcentaje(descuento: Decimal, cantidad: Decimal, precio_unitario: Decimal) -> Decimal:
    """Descuento en porcentaje sobre (cantidad × precio), 2 decimales, HALF_UP, acotado a [0, 100]."""
    bruto = cantidad * precio_unitario
    if bruto <= 0 or descuento <= 0:
        return Decimal("0")
    valor = (descuento / bruto * _CIEN).quantize(_DOS, rounding=ROUND_HALF_UP)
    return min(max(valor, Decimal("0")), _CIEN)


def precio_sin_impuesto(cantidad: Decimal, precio_unitario: Decimal, descuento: Decimal) -> Decimal:
    return (cantidad * precio_unitario - descuento).quantize(_DOS, rounding=ROUND_HALF_UP)
