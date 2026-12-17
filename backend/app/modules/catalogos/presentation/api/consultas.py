"""Parámetros de listado y exportación: filtro avanzado (JSON) y orden, validados en forma antes de llegar a la aplicación."""

from __future__ import annotations

from app.modules.catalogos.application.dto import FiltroCondicion
from app.modules.catalogos.domain.exceptions import DatosInvalidos
from app.shared.infrastructure.filtros.errores import ErrorFiltroAvanzado
from app.shared.infrastructure.filtros.esquemas import analizar_filtros


def condiciones_desde_query(raw: str | None) -> tuple[FiltroCondicion, ...]:
    """Parsea `filters` (JSON). Error estructural -> DatosInvalidos (HTTP 400)."""
    try:
        estructuradas = analizar_filtros(raw)
    except ErrorFiltroAvanzado as exc:
        raise DatosInvalidos(str(exc)) from exc
    return tuple(FiltroCondicion(campo=c.field, op=c.op, valor=c.value) for c in estructuradas)
