"""Paginación, búsqueda y orden de listados (funciones y tipos puros)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generic, TypeVar

MIN_LONGITUD_BUSQUEDA = 3
MAX_TOKENS_BUSQUEDA = 5
TAMANIO_PAGINA_DEFECTO = 25
TAMANIO_PAGINA_MAXIMO = 100

T = TypeVar("T")


def normalizar_busqueda(valor: str | None) -> str | None:
    """Recorta espacios y conserva como máximo MAX_TOKENS_BUSQUEDA palabras. None si queda vacío o muy corto."""
    if valor is None:
        return None
    limpio = valor.strip()
    if len(limpio) < MIN_LONGITUD_BUSQUEDA:
        return None
    return " ".join(limpio.split()[:MAX_TOKENS_BUSQUEDA])


@dataclass(frozen=True)
class SolicitudPagina:
    pagina: int = 1
    tamanio: int = TAMANIO_PAGINA_DEFECTO

    @classmethod
    def de(cls, pagina: int, tamanio: int) -> SolicitudPagina:
        return cls(pagina=max(1, pagina), tamanio=min(max(1, tamanio), TAMANIO_PAGINA_MAXIMO))

    @property
    def desplazamiento(self) -> int:
        return (self.pagina - 1) * self.tamanio


@dataclass(frozen=True)
class Pagina(Generic[T]):
    elementos: list[T]
    total: int
    pagina: int
    tamanio: int

    @property
    def paginas(self) -> int:
        if self.total <= 0 or self.tamanio <= 0:
            return 0
        return -(-self.total // self.tamanio)


@dataclass(frozen=True)
class Orden:
    campo: str
    descendente: bool = False


def parsear_orden(valor: str | None, permitidos: set[str], por_defecto: str) -> Orden:
    """'campo' ascendente, '-campo' descendente. Campos fuera de la lista blanca usan el valor por defecto."""
    if not valor:
        return Orden(campo=por_defecto, descendente=False)
    descendente = valor.startswith("-")
    nombre = valor[1:] if descendente else valor
    if nombre not in permitidos:
        return Orden(campo=por_defecto, descendente=False)
    return Orden(campo=nombre, descendente=descendente)
