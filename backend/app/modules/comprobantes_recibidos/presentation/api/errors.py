"""Traducción de errores de dominio de comprobantes recibidos a HTTP: {"detail": mensaje} y, en lotes, "fila"."""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.modules.comprobantes_recibidos.domain.exceptions import ComprobanteRecibidoError


def registrar_errores(app: FastAPI) -> None:
    @app.exception_handler(ComprobanteRecibidoError)
    async def manejar_error_comprobantes(_request: Request, exc: ComprobanteRecibidoError) -> JSONResponse:
        contenido: dict = {"detail": exc.mensaje}
        if exc.fila is not None:
            contenido["fila"] = exc.fila
        return JSONResponse(status_code=exc.status_code, content=contenido)
