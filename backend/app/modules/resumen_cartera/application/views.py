"""Vistas de salida del resumen de cartera (sin HTTP ni SQL). Retención es None en clientes."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime

from app.modules.resumen_cartera.domain.estado import EstadoCuentaEC


@dataclass(frozen=True)
class FilaResumen:
    tercero_id: int
    nombre: str
    identificacion: str
    telefono: str | None
    correo: str | None
    documentos: int
    cuotas: int
    total: Decimal
    pagado: Decimal
    retencion: Decimal | None
    saldo: Decimal
    por_vencer: Decimal
    vencido_1_30: Decimal
    vencido_31_60: Decimal
    vencido_61_90: Decimal
    vencido_mas_90: Decimal


@dataclass(frozen=True)
class TotalesResumen:
    documentos: int
    cuotas: int
    total: Decimal
    pagado: Decimal
    retencion: Decimal | None
    saldo: Decimal
    por_vencer: Decimal
    vencido_1_30: Decimal
    vencido_31_60: Decimal
    vencido_61_90: Decimal
    vencido_mas_90: Decimal


@dataclass(frozen=True)
class DatosExportacionResumen:
    filas: list[FilaResumen]
    totales: TotalesResumen
    empresa: str
    ruc: str | None
    ruta_logo: str | None
    usuario: str | None


@dataclass(frozen=True)
class TerceroEstado:
    tipo: str  # PROVEEDOR | CLIENTE
    id: int
    nombre: str
    identificacion: str
    telefono: str | None
    correo: str | None


@dataclass(frozen=True)
class EstadoCuentaVista:
    tercero: TerceroEstado
    estado: EstadoCuentaEC
    desde: date | None
    hasta: date
    empresa: str
    ruc: str | None
    ruta_logo: str | None
    usuario: str | None
    generado_en: datetime
    direccion: str | None = None
