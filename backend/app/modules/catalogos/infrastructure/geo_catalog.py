"""Catálogo geográfico (DPA Ecuador) respaldado por JSON estático, cargado una sola vez.

Provincia (2 dígitos) → cantón (4 dígitos) → parroquia (6 dígitos). Sin tabla en base de datos.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA_PATH = Path(__file__).resolve().parent / "data" / "ecuador_dpa.json"


@dataclass(frozen=True)
class GeoProvincia:
    codigo: str
    nombre: str


@dataclass(frozen=True)
class GeoCanton:
    codigo: str
    nombre: str
    provincia_codigo: str


@dataclass(frozen=True)
class GeoParroquia:
    codigo: str
    nombre: str
    canton_codigo: str


@dataclass(frozen=True)
class _Indice:
    provincias: tuple[GeoProvincia, ...]
    cantones_por_provincia: dict[str, tuple[GeoCanton, ...]]
    parroquias_por_canton: dict[str, tuple[GeoParroquia, ...]]
    cantones: dict[str, GeoCanton]
    parroquias: dict[str, GeoParroquia]
    provincias_por_codigo: dict[str, GeoProvincia]


@lru_cache(maxsize=1)
def _cargar_indice() -> _Indice:
    with DATA_PATH.open(encoding="utf-8") as handle:
        datos: dict[str, Any] = json.load(handle)

    provincias: list[GeoProvincia] = []
    cantones_por_provincia: dict[str, tuple[GeoCanton, ...]] = {}
    parroquias_por_canton: dict[str, tuple[GeoParroquia, ...]] = {}
    cantones: dict[str, GeoCanton] = {}
    parroquias: dict[str, GeoParroquia] = {}

    for provincia in datos["provinces"]:
        provincias.append(GeoProvincia(codigo=provincia["code"], nombre=provincia["name"]))
        lista_cantones: list[GeoCanton] = []
        for canton in provincia["cantons"]:
            geo_canton = GeoCanton(codigo=canton["code"], nombre=canton["name"], provincia_codigo=provincia["code"])
            lista_cantones.append(geo_canton)
            cantones[geo_canton.codigo] = geo_canton
            lista_parroquias: list[GeoParroquia] = []
            for parroquia in canton["parishes"]:
                geo_parroquia = GeoParroquia(
                    codigo=parroquia["code"], nombre=parroquia["name"], canton_codigo=canton["code"]
                )
                lista_parroquias.append(geo_parroquia)
                parroquias[geo_parroquia.codigo] = geo_parroquia
            parroquias_por_canton[canton["code"]] = tuple(lista_parroquias)
        cantones_por_provincia[provincia["code"]] = tuple(lista_cantones)

    return _Indice(
        provincias=tuple(provincias),
        cantones_por_provincia=cantones_por_provincia,
        parroquias_por_canton=parroquias_por_canton,
        cantones=cantones,
        parroquias=parroquias,
        provincias_por_codigo={provincia.codigo: provincia for provincia in provincias},
    )


def provincias() -> list[GeoProvincia]:
    return list(_cargar_indice().provincias)


def provincia(codigo: str) -> GeoProvincia | None:
    return _cargar_indice().provincias_por_codigo.get(codigo)


def cantones(provincia_codigo: str) -> list[GeoCanton] | None:
    """Cantones de la provincia; None si la provincia no existe."""
    indice = _cargar_indice()
    if provincia_codigo not in indice.provincias_por_codigo:
        return None
    return list(indice.cantones_por_provincia.get(provincia_codigo, ()))


def canton(codigo: str) -> GeoCanton | None:
    return _cargar_indice().cantones.get(codigo)


def parroquias(canton_codigo: str) -> list[GeoParroquia] | None:
    """Parroquias del cantón; None si el cantón no existe."""
    indice = _cargar_indice()
    if canton_codigo not in indice.cantones:
        return None
    return list(indice.parroquias_por_canton.get(canton_codigo, ()))


def parroquia(codigo: str) -> GeoParroquia | None:
    return _cargar_indice().parroquias.get(codigo)
