"""Límite de tamaño del body solo para las rutas de comprobantes recibidos (M1).

- Por Content-Length y, si no viene, contando bytes mientras llegan. Responde 413 con {"detail": ...}.
- Límites: importar/txt ~2.1 MB, importar/xml ~41 MB (20 archivos de 2 MB más multipart), resto del módulo 1 MB.
- Solo actúa sobre el prefijo del módulo: el resto de la aplicación no cambia.
"""

from __future__ import annotations

import json

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import settings

PREFIJO = settings.API_V1_STR + "/comprobantes-recibidos"
MB = 1024 * 1024
LIMITE_TXT = int(2.1 * MB)
LIMITE_XML = 41 * MB
LIMITE_RESTO = 1 * MB
MENSAJE_413 = "El cuerpo de la solicitud supera el tamaño permitido"


def limite_para(ruta: str, metodo: str) -> int:
    if metodo == "POST" and ruta == f"{PREFIJO}/importar/txt":
        return LIMITE_TXT
    if metodo == "POST" and ruta == f"{PREFIJO}/importar/xml":
        return LIMITE_XML
    return LIMITE_RESTO


async def _responder_413(send: Send) -> None:
    cuerpo = json.dumps({"detail": MENSAJE_413}).encode("utf-8")
    await send({
        "type": "http.response.start",
        "status": 413,
        "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(cuerpo)).encode())],
    })
    await send({"type": "http.response.body", "body": cuerpo})


class LimiteBodyComprobantes:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope["path"].startswith(PREFIJO):
            await self.app(scope, receive, send)
            return
        limite = limite_para(scope["path"], scope["method"])
        cabeceras = dict(scope.get("headers", []))
        declarado = cabeceras.get(b"content-length")
        if declarado is not None and declarado.isdigit() and int(declarado) > limite:
            await _responder_413(send)
            return

        recibidos = 0
        excedido = False
        iniciado = False

        async def recibir_contando() -> Message:
            # FastAPI convierte cualquier excepción al leer el body en 400: por eso no se lanza, se corta con disconnect.
            nonlocal recibidos, excedido
            if excedido:
                return {"type": "http.disconnect"}
            mensaje = await receive()
            if mensaje["type"] == "http.request":
                recibidos += len(mensaje.get("body", b""))
                if recibidos > limite:
                    excedido = True
                    return {"type": "http.disconnect"}
            return mensaje

        async def enviar_filtrando(mensaje: Message) -> None:
            nonlocal iniciado
            if excedido:
                return  # se descarta la respuesta que produjo el body cortado
            if mensaje["type"] == "http.response.start":
                iniciado = True
            await send(mensaje)

        await self.app(scope, recibir_contando, enviar_filtrando)
        if excedido and not iniciado:
            await _responder_413(send)
