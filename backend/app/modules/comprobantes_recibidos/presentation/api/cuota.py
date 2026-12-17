"""Límite de solicitudes en memoria por (empresa, usuario, acción): 20 por minuto. Sin dependencias nuevas.

Es un límite por proceso: suficiente para frenar ráfagas de carga y homologación; no sustituye a un límite global.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque

from app.modules.comprobantes_recibidos.domain.exceptions import DemasiadasSolicitudes

LIMITE_POR_MINUTO = 20
VENTANA_SEGUNDOS = 60.0
_registros: dict[tuple[int, int, str], deque[float]] = defaultdict(deque)


def verificar_cuota(empresa_id: int, usuario_id: int, accion: str) -> None:
    """Registra una solicitud o responde 429 si el usuario ya gastó su cuota de la ventana.

    N4: al expirar la ventana se purgan las claves vacías, para que el diccionario no crezca sin límite.
    """
    ahora = time.monotonic()
    for clave in list(_registros):
        vencidas = _registros[clave]
        while vencidas and ahora - vencidas[0] > VENTANA_SEGUNDOS:
            vencidas.popleft()
        if not vencidas:
            del _registros[clave]
    registros = _registros[(empresa_id, usuario_id, accion)]
    if len(registros) >= LIMITE_POR_MINUTO:
        raise DemasiadasSolicitudes()
    registros.append(ahora)


def reiniciar_cuotas() -> None:
    _registros.clear()
