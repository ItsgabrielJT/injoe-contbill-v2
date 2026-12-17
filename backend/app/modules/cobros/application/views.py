"""Vistas de salida de cobros a clientes (DTO de aplicación, sin HTTP ni SQL)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from app.shared.application.paginacion import Pagina


@dataclass(frozen=True)
class CuotaAplicada:
    """Cuota CxC afectada por un cobro: monto aplicado y datos del documento (enlace por documento_id)."""

    cuota_id: int
    tipo_documento: str
    documento_id: int
    numero_documento: str | None
    numero_cuota: int
    fecha_vencimiento: date
    monto: Decimal


@dataclass(frozen=True)
class FormaCobrado:
    id: int
    forma_pago_id: int
    forma_codigo: str
    forma_nombre: str
    cuenta_bancaria_id: int | None
    banco_nombre: str | None
    numero_cuenta: str | None
    numero_documento: str
    monto: Decimal
    vigente: bool


@dataclass(frozen=True)
class AuditoriaCobro:
    creado_por: str | None
    creado_en: datetime | None
    actualizado_por: str | None
    actualizado_en: datetime | None
    eliminado_por: str | None
    eliminado_en: datetime | None


@dataclass(frozen=True)
class CobroFila:
    """Fila del listado: cabecera con cliente, documentos y formas resumidos."""

    id: int
    numero: int
    cliente_id: int
    cliente_nombre: str
    identificacion: str
    correo: str | None
    fecha: date
    estado: str
    descripcion: str | None
    total: Decimal
    documentos: str
    formas: str
    creado_por: str | None
    procesado_por: str | None
    creado_en: datetime | None
    procesado_en: datetime | None


@dataclass(frozen=True)
class TotalesCobros:
    total: Decimal
    pagado: Decimal
    retencion: Decimal


@dataclass(frozen=True)
class ListadoCobros:
    pagina: Pagina[CobroFila]
    totales: TotalesCobros


@dataclass(frozen=True)
class AnulacionCobro:
    motivo: str
    usuario: str | None
    fecha: datetime | None


@dataclass(frozen=True)
class DetalleCobro:
    id: int
    numero: int
    cliente_id: int
    cliente_nombre: str
    identificacion: str
    fecha: date
    descripcion: str | None
    estado: str
    total: Decimal
    procesado_en: datetime | None
    procesado_por: str | None
    anulacion: AnulacionCobro | None
    formas: list[FormaCobrado]
    cuotas: list[CuotaAplicada]
    trazabilidad: list[str]
    auditoria: AuditoriaCobro

    @property
    def puede_anular(self) -> bool:
        return self.estado == "PROCESADO"


@dataclass(frozen=True)
class FilaAuditoriaCobro:
    cobro_id: int
    numero: int
    creado_por: str | None
    creado_en: datetime | None
    actualizado_por: str | None
    actualizado_en: datetime | None
    eliminado_por: str | None
    eliminado_en: datetime | None


@dataclass(frozen=True)
class CobroDeCuota:
    """Cobro que afecta una cuota CxC (para COBROS APLICADOS en la factura y en CxC)."""

    cuota_id: int
    cobro_id: int
    numero: int
    numero_cuota: int
    fecha: date
    monto: Decimal
    estado: str


@dataclass(frozen=True)
class CobroCreado:
    id: int
    numero: int
    total: Decimal
    estado: str


@dataclass(frozen=True)
class DatosExportacionCobros:
    filas: list[CobroFila]
    totales: TotalesCobros
    empresa: str
    ruc: str | None
    ruta_logo: str | None
    usuario: str | None
