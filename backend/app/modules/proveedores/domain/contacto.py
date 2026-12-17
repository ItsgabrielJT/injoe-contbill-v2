"""Normalización y validación de teléfono y correo de proveedor (misma regla que disar)."""

from __future__ import annotations

import re

from app.modules.proveedores.domain.exceptions import CorreoInvalido, TelefonoInvalido

_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_CELL = re.compile(r"09[0-9]{8}")
_LANDLINE = re.compile(r"0[2-7][0-9]{7}")
_INTL_PHONE = re.compile(r"[0-9]{7,15}")
_NON_DIGITS = re.compile(r"[^0-9]")


def normalizar_telefono(raw: str | None) -> str | None:
    """Devuelve el teléfono normalizado (0XXXXXXXXX para Ecuador) o None si viene vacío.

    Lanza TelefonoInvalido si no cumple el formato ecuatoriano ni tiene entre 7 y 15 dígitos.
    """
    if raw is None:
        return None
    stripped = raw.strip()
    if not stripped:
        return None

    digits = _NON_DIGITS.sub("", stripped)
    if digits.startswith("593"):
        rest = digits[3:].lstrip("0")
        if len(rest) == 9 and rest.startswith("9"):
            return "0" + rest
        if len(rest) == 8 and rest[0] in "234567":
            return "0" + rest

    if _CELL.fullmatch(digits) or _LANDLINE.fullmatch(digits) or _INTL_PHONE.fullmatch(digits):
        return digits

    raise TelefonoInvalido()


def normalizar_correo(raw: str | None) -> str | None:
    """Devuelve el correo en MAYÚSCULAS o None si viene vacío. Lanza CorreoInvalido si el formato no es válido."""
    if raw is None:
        return None
    email = raw.strip().upper()
    if not email:
        return None
    if len(email) > 254 or _EMAIL.fullmatch(email) is None:
        raise CorreoInvalido()
    return email
