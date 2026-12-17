"""Entradas de los casos de uso de cobros a clientes (ya validadas por el schema HTTP)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any


@dataclass(frozen=True)
class ContextoTenant:
    """Identidad del JWT. Cualquier objeto con estos tres atributos sirve."""

    empresa_id: int
    punto_emision_id: int
    usuario_id: int


@dataclass(frozen=True)
class FormaEntrada:
    forma_pago_id: int
    monto: Decimal
    cuenta_bancaria_id: int | None = None
    numero_documento: str | None = None


@dataclass(frozen=True)
class CobroEntrada:
    cliente_id: int
    fecha: date
    descripcion: str | None
    cuotas_ids: tuple[int, ...]
    total: Decimal
    formas: tuple[FormaEntrada, ...]


@dataclass(frozen=True)
class FiltrosCobros:
    pagina: int = 1
    tamanio: int = 25
    busqueda: str | None = None
    estado: str | None = None
    cliente_id: int | None = None
    forma_pago_id: int | None = None
    cuenta_bancaria_id: int | None = None
    fecha_desde: date | None = None
    fecha_hasta: date | None = None
    condiciones: tuple[Any, ...] = field(default=())  # CondicionFiltro validadas (filtro avanzado)
    orden: str = "-fecha"
