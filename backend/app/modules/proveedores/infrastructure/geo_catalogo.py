"""Adaptador: resuelve provincia, cantón y parroquia contra el catálogo DPA compartido (catalogos)."""

from __future__ import annotations

from app.modules.catalogos.infrastructure import geo_catalog
from app.modules.proveedores.application.ports.repositorios import NombreUbicacion


class GeoCatalogoDpa:
    def provincia(self, codigo: str) -> NombreUbicacion | None:
        item = geo_catalog.provincia(codigo)
        return NombreUbicacion(codigo=item.codigo, nombre=item.nombre) if item else None

    def canton(self, codigo: str) -> tuple[NombreUbicacion, str] | None:
        item = geo_catalog.canton(codigo)
        if item is None:
            return None
        return NombreUbicacion(codigo=item.codigo, nombre=item.nombre), item.provincia_codigo

    def parroquia(self, codigo: str) -> tuple[NombreUbicacion, str] | None:
        item = geo_catalog.parroquia(codigo)
        if item is None:
            return None
        return NombreUbicacion(codigo=item.codigo, nombre=item.nombre), item.canton_codigo
