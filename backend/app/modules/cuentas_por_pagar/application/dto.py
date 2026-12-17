"""Entradas de los casos de uso de cuentas por pagar (sin HTTP)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class ContextoTenant:
    """Identidad del JWT. Cualquier objeto con estos tres atributos sirve (p. ej. el de compras)."""

    empresa_id: int
    punto_emision_id: int
    usuario_id: int


@dataclass(frozen=True)
class FiltrosCuentas:
    busqueda: str | None = None
    orden: str | None = None
    proveedor_id: int | None = None
    tipo_documento: str | None = None
    cartera: str | None = None
    estado: str | None = None
    emision_desde: date | None = None
    emision_hasta: date | None = None
    vence_desde: date | None = None
    vence_hasta: date | None = None
    solo_vencidas: bool = False
    # Condiciones del filtro avanzado ya validadas en forma (CondicionFiltro de shared); se validan contra la lista blanca
    condiciones: tuple[Any, ...] = field(default=())


@dataclass(frozen=True)
class CambioCronograma:
    """Edición de una cuota con cascada: monto y/o fecha nuevos. Al menos uno debe venir informado."""

    cuota_id: int
    monto: Decimal | None = None
    fecha_vencimiento: date | None = None
