"""Endpoints de catálogo geográfico (DPA Ecuador) para selects encadenados. Requieren JWT."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.modules.acceso.presentation.api.dependencies import get_payload_autenticado
from app.modules.catalogos.domain.exceptions import GeoFiltroInvalido
from app.modules.catalogos.infrastructure import geo_catalog

geo_router = APIRouter(prefix="/catalogos/geo", tags=["catálogos geográficos"])


@geo_router.get("/provincias", response_model=None)
async def listar_provincias(_payload: Annotated[dict, Depends(get_payload_autenticado)]) -> list[dict[str, str]]:
    return [{"codigo": item.codigo, "nombre": item.nombre} for item in geo_catalog.provincias()]


@geo_router.get("/cantones", response_model=None)
async def listar_cantones(
    _payload: Annotated[dict, Depends(get_payload_autenticado)],
    provincia: str | None = Query(None),
) -> list[dict[str, str]]:
    if not provincia or not provincia.isdigit() or len(provincia) != 2:
        raise GeoFiltroInvalido("La provincia es obligatoria y debe tener 2 dígitos")
    cantones = geo_catalog.cantones(provincia)
    if cantones is None:
        raise GeoFiltroInvalido("La provincia no existe")
    return [{"codigo": item.codigo, "nombre": item.nombre, "provincia_codigo": item.provincia_codigo} for item in cantones]


@geo_router.get("/parroquias", response_model=None)
async def listar_parroquias(
    _payload: Annotated[dict, Depends(get_payload_autenticado)],
    canton: str | None = Query(None),
) -> list[dict[str, str]]:
    if not canton or not canton.isdigit() or len(canton) != 4:
        raise GeoFiltroInvalido("El cantón es obligatorio y debe tener 4 dígitos")
    parroquias = geo_catalog.parroquias(canton)
    if parroquias is None:
        raise GeoFiltroInvalido("El cantón no existe")
    return [{"codigo": item.codigo, "nombre": item.nombre, "canton_codigo": item.canton_codigo} for item in parroquias]
