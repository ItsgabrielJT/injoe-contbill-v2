"""Contrato común de los listados exportables (xlsx/pdf) de los módulos de negocio."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.shared.domain.exceptions import ErrorDeDominio

LIMITE_FILAS_EXPORTACION = 10_000


class ExportacionDemasiadasFilas(ErrorDeDominio):
    def __init__(self, total: int, limite: int = LIMITE_FILAS_EXPORTACION) -> None:
        super().__init__(f"Demasiadas filas para exportar ({total}): el máximo es {limite}. Aplique filtros.")


class ColumnasInvalidas(ErrorDeDominio):
    def __init__(self, claves: list[str]) -> None:
        super().__init__(f"Columnas no válidas para exportar: {', '.join(claves) or '(vacío)'}")


@dataclass(frozen=True)
class DatosListadoExportacion:
    """Filas ya mapeadas a claves de columna, más los datos del encabezado (empresa, RUC, usuario)."""

    filas: list[dict[str, Any]]
    empresa: str
    ruc: str | None
    usuario: str | None
