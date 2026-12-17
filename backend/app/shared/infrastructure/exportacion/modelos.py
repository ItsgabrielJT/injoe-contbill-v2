"""Modelos de exportación de listados: columnas y encabezado común de Excel y PDF."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from app.shared.infrastructure.reloj import ahora


@dataclass(frozen=True)
class ColumnaExportacion:
    """`numerica`: valor Decimal que se escribe como número (#,##0.00 en Excel).
    `moneda`: además de numérica, en PDF se muestra con símbolo $ (p. ej. $1,234.56).
    `ancho`: caracteres en Excel. `ancho_pdf`: puntos en PDF."""

    clave: str
    titulo: str
    ancho: float | None = None
    numerica: bool = False
    moneda: bool = False
    ancho_pdf: float | None = None


@dataclass(frozen=True)
class EncabezadoListado:
    titulo: str
    empresa: str
    ruc: str | None = None
    usuario: str | None = None
    filtros: str | None = None
    generado_en: datetime = field(default_factory=ahora)
    logo: bytes | None = None
