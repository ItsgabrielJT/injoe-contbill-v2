"""Reglas puras de cobros a clientes (sin BD ni FastAPI).

Espejo de pagos a proveedores: cuenta bancaria según la forma, número de documento obligatorio salvo efectivo
(que se autogenera), fecha no futura y anulación solo desde PROCESADO.
"""

from __future__ import annotations

import uuid
from datetime import date

ESTADO_PROCESADO = "PROCESADO"
ESTADO_ANULADO = "ANULADO"
ESTADOS = (ESTADO_PROCESADO, ESTADO_ANULADO)

CODIGO_EFECTIVO = "EFE001"
CODIGOS_CUENTA_BANCARIA = frozenset({"TRA001", "DEP001", "DBA001", "TDE001"})


def requiere_cuenta_bancaria(codigo: str | None) -> bool:
    return codigo in CODIGOS_CUENTA_BANCARIA


def requiere_numero_documento(codigo: str | None) -> bool:
    return codigo != CODIGO_EFECTIVO


def documento_efectivo(cobro_id: int) -> str:
    """Documento autogenerado para efectivo sin número: EFE-{id}-{uuid8}."""
    return f"EFE-{cobro_id}-{uuid.uuid4().hex[:8]}".upper()


def texto(valor: str | None) -> str | None:
    """Dato del usuario en MAYÚSCULAS, sin espacios sobrantes. None si queda vacío."""
    limpio = (valor or "").strip().upper()
    return limpio or None


def fecha_permitida(fecha: date, hoy: date) -> bool:
    return fecha <= hoy


def puede_anular(estado: str | None) -> bool:
    return estado == ESTADO_PROCESADO


def numero_texto(numero: int) -> str:
    return f"{numero:09d}"
