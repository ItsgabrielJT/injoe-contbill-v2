"""Reloj del sistema en zona horaria de Guayaquil (America/Guayaquil)."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

ZONA_ECUADOR = ZoneInfo("America/Guayaquil")


def ahora() -> datetime:
    return datetime.now(ZONA_ECUADOR)


def hoy() -> date:
    return ahora().date()
