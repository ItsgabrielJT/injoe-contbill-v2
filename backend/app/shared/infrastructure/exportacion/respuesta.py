"""Respuesta HTTP de los listados exportables: selección de columnas, xlsx/pdf y cabecera de descarga."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from fastapi import Response

from app.shared.application.exportacion import ColumnasInvalidas, DatosListadoExportacion
from app.shared.infrastructure.exportacion.listado import generar_listado
from app.shared.infrastructure.exportacion.modelos import ColumnaExportacion, EncabezadoListado

FormatoExportacionListado = Literal["xlsx", "pdf"]
MEDIA_TYPES_LISTADO = {
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}


def seleccionar_columnas(disponibles: Sequence[ColumnaExportacion], texto: str | None) -> list[ColumnaExportacion]:
    """Columnas pedidas por clave separada por comas, en el orden pedido. Sin texto: todas las columnas."""
    if texto is None or not texto.strip():
        return list(disponibles)
    por_clave = {columna.clave: columna for columna in disponibles}
    claves = list(dict.fromkeys(parte.strip() for parte in texto.split(",") if parte.strip()))
    desconocidas = [clave for clave in claves if clave not in por_clave]
    if not claves or desconocidas:
        raise ColumnasInvalidas(desconocidas)
    return [por_clave[clave] for clave in claves]


def respuesta_listado(
    *,
    titulo: str,
    nombre_archivo: str,
    formato: FormatoExportacionListado,
    datos: DatosListadoExportacion,
    disponibles: Sequence[ColumnaExportacion],
    columnas: str | None,
    filtros: str | None,
) -> Response:
    encabezado = EncabezadoListado(
        titulo=titulo,
        empresa=datos.empresa.upper(),
        ruc=datos.ruc,
        usuario=(datos.usuario or "").upper() or None,
        filtros=filtros,
    )
    contenido = generar_listado(formato, encabezado, seleccionar_columnas(disponibles, columnas), datos.filas)
    return Response(
        content=contenido,
        media_type=MEDIA_TYPES_LISTADO[formato],
        headers={"Content-Disposition": f'attachment; filename="{nombre_archivo}.{formato}"'},
    )
