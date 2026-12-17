"""Descripción de trazabilidad de movimientos y documentos automáticos (reversos, salidas, cuotas, aplicaciones).

Ejemplo: REVERSO POR ANULACIÓN DE COMPRA 001-002-000000045 · 16/12/2026 · PROVEEDOR: ACME S.A. · USUARIO: ADMIN · MOTIVO: ...
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

SEPARADOR = " · "


@dataclass(frozen=True)
class OrigenDocumento:
    tipo: str
    id: int | None
    numero: str | None
    fecha: date | datetime | None
    tercero_nombre: str | None = None
    tercero_identificacion: str | None = None
    usuario_id: int | None = None  # referencia interna; no se imprime
    motivo: str | None = None
    etiqueta_tercero: str = "TERCERO"  # CLIENTE o PROVEEDOR según el documento
    usuario_nombre: str | None = None  # nombre visible del usuario; el id nunca se imprime


def _fecha_texto(fecha: date | datetime) -> str:
    return fecha.strftime("%d/%m/%Y")


def descripcion(origen: OrigenDocumento) -> str:
    """Texto en MAYÚSCULAS: tipo y número, fecha, tercero, usuario y motivo (los opcionales se omiten si faltan)."""
    cabecera = f"{origen.tipo} {origen.numero}" if origen.numero else origen.tipo
    partes = [cabecera]
    if origen.fecha is not None:
        partes.append(_fecha_texto(origen.fecha))
    if origen.tercero_nombre:
        partes.append(f"{origen.etiqueta_tercero}: {origen.tercero_nombre}")
    if origen.usuario_nombre and origen.usuario_nombre.strip():
        partes.append(f"USUARIO: {origen.usuario_nombre}")
    if origen.motivo:
        partes.append(f"MOTIVO: {origen.motivo}")
    return SEPARADOR.join(partes).upper()
