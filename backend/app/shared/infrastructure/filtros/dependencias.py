"""Adaptadores FastAPI del filtro avanzado: los errores de filtro salen como HTTP 400."""

from __future__ import annotations

from collections.abc import Sequence

from fastapi import HTTPException, Query
from sqlalchemy.sql.elements import ColumnElement

from app.shared.infrastructure.filtros.constructor import construir_condiciones
from app.shared.infrastructure.filtros.errores import ErrorFiltroAvanzado
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro, analizar_filtros
from app.shared.infrastructure.filtros.lista_blanca import ListaBlanca

CODIGO_ERROR_FILTRO = 400


def parametro_filtros(filtros: str | None = Query(None, alias="filters")) -> list[CondicionFiltro]:
    """Query `filters` (JSON) convertido en condiciones validadas estructuralmente."""
    try:
        return analizar_filtros(filtros)
    except ErrorFiltroAvanzado as exc:
        raise HTTPException(status_code=CODIGO_ERROR_FILTRO, detail=str(exc)) from exc


def aplicar_filtros(condiciones: Sequence[CondicionFiltro], lista: ListaBlanca) -> list[ColumnElement]:
    """Valida contra la lista blanca y devuelve expresiones SQL; los errores de filtro salen como HTTP 400."""
    try:
        return construir_condiciones(condiciones, lista)
    except ErrorFiltroAvanzado as exc:
        raise HTTPException(status_code=CODIGO_ERROR_FILTRO, detail=str(exc)) from exc
