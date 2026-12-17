"""Lista blanca de campos filtrables. Cada módulo declara sus campos con su expresión SQL real."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from sqlalchemy.sql.elements import ColumnElement

from app.shared.infrastructure.filtros.esquemas import TipoFiltro


@dataclass(frozen=True)
class CampoFiltro:
    nombre: str
    expresion: ColumnElement
    tipo: TipoFiltro
    opciones: tuple[str, ...] = ()


ListaBlanca = Mapping[str, CampoFiltro]


def construir_lista_blanca(*campos: CampoFiltro) -> dict[str, CampoFiltro]:
    """Lista blanca indexada por nombre de campo."""
    return {campo.nombre: campo for campo in campos}
