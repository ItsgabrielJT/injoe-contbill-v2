"""Contrato JSON del filtro avanzado: tipos, operadores por tipo y validación estructural de cada condición."""

from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.shared.infrastructure.filtros.errores import ErrorFiltroAvanzado

TipoFiltro = Literal["text", "number", "date", "enum"]

OperadorFiltro = Literal[
    "contains",
    "not_contains",
    "eq",
    "ne",
    "starts_with",
    "ends_with",
    "gt",
    "gte",
    "lt",
    "lte",
    "between",
    "before",
    "after",
    "is",
    "is_not",
    "in",
    "empty",
    "not_empty",
]

OPERADORES_POR_TIPO: dict[TipoFiltro, frozenset[OperadorFiltro]] = {
    "text": frozenset({"contains", "not_contains", "eq", "starts_with", "ends_with", "empty", "not_empty"}),
    "number": frozenset({"eq", "ne", "gt", "gte", "lt", "lte", "between", "empty", "not_empty"}),
    "date": frozenset({"eq", "before", "after", "between", "empty", "not_empty"}),
    "enum": frozenset({"is", "is_not", "in", "empty", "not_empty"}),
}

MAX_CONDICIONES = 20
MAX_LONGITUD_CRUDA = 8000


class CondicionFiltro(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field: str = Field(min_length=1, max_length=64, pattern=r"^[a-z_][a-z0-9_]*$")
    op: OperadorFiltro
    value: Any = None


def analizar_filtros(raw: str | None) -> list[CondicionFiltro]:
    """Parsea el parámetro JSON `filters`. Cualquier error estructural se reporta como ErrorFiltroAvanzado."""
    if raw is None or raw == "":
        return []
    if len(raw) > MAX_LONGITUD_CRUDA:
        raise ErrorFiltroAvanzado(f"Filtro avanzado demasiado largo: máximo {MAX_LONGITUD_CRUDA} caracteres")
    try:
        datos = json.loads(raw)
    except (ValueError, RecursionError) as exc:  # JSONDecodeError es ValueError; enteros enormes también
        raise ErrorFiltroAvanzado("Filtro avanzado inválido: JSON no válido") from exc
    if not isinstance(datos, list):
        raise ErrorFiltroAvanzado("Filtro avanzado inválido: se esperaba una lista de condiciones")
    if len(datos) > MAX_CONDICIONES:
        raise ErrorFiltroAvanzado(f"Demasiadas condiciones de filtro: máximo {MAX_CONDICIONES}")
    try:
        return [CondicionFiltro.model_validate(item) for item in datos]
    except ValidationError as exc:
        raise ErrorFiltroAvanzado("Condición de filtro inválida: revise campo, operador y formato") from exc
