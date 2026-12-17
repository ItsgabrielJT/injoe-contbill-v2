"""Tipos de entrada del resumen de cartera (sin HTTP ni SQL)."""

from __future__ import annotations

from dataclasses import dataclass

from app.shared.infrastructure.filtros.esquemas import CondicionFiltro


@dataclass(frozen=True)
class ContextoTenant:
    empresa_id: int
    punto_emision_id: int
    usuario_id: int


@dataclass(frozen=True)
class FiltrosResumen:
    busqueda: str | None = None
    orden: str | None = None
    solo_con_saldo: bool = True
    condiciones: tuple[CondicionFiltro, ...] = ()
