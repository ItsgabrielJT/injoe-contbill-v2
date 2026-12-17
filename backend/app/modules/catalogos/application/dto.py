from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ContextoTenant:
    empresa_id: int
    punto_emision_id: int
    usuario_id: int


@dataclass(frozen=True)
class FiltroCondicion:
    """Condición del filtro avanzado ya validada en forma (campo, operador, valor). Sin SQL."""

    campo: str
    op: str
    valor: Any = None


@dataclass(frozen=True)
class ListarCatalogoQuery:
    page: int = 1
    size: int = 10
    search: str | None = None
    activo: bool | None = None
    orden: str | None = None  # 'campo' o '-campo'; campos fuera de la lista blanca usan el orden por defecto
    condiciones: tuple[FiltroCondicion, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class DatosExportacion:
    registros: list[Any]
    empresa: str
    ruc: str | None
    usuario: str | None
    logo: bytes | None = None
