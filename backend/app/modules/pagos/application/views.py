"""Vistas de salida de pagos a proveedores (DTO de aplicación, sin HTTP ni SQL)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from app.shared.application.paginacion import Pagina


@dataclass(frozen=True)
class CuotaAplicada:
    """Cuota CxP afectada por un pago: monto aplicado y datos del documento (enlace por documento_id)."""

    cuota_id: int
    tipo_documento: str
    documento_id: int
    numero_documento: str | None
    numero_cuota: int
    fecha_vencimiento: date
    monto: Decimal


@dataclass(frozen=True)
class FormaPagado:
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
class AuditoriaPago:
    creado_por: str | None
    creado_en: datetime | None
    actualizado_por: str | None
    actualizado_en: datetime | None
    eliminado_por: str | None
    eliminado_en: datetime | None


@dataclass(frozen=True)
class PagoFila:
    """Fila del listado: cabecera con proveedor, documentos y formas resumidos."""

    id: int
    numero: int
    proveedor_id: int
    proveedor_nombre: str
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
class TotalesPagos:
    total: Decimal
    pagado: Decimal
    retencion: Decimal


@dataclass(frozen=True)
class ListadoPagos:
    pagina: Pagina[PagoFila]
    totales: TotalesPagos


@dataclass(frozen=True)
class AnulacionPago:
    motivo: str
    usuario: str | None
    fecha: datetime | None


@dataclass(frozen=True)
class DetallePago:
    id: int
    numero: int
    proveedor_id: int
    proveedor_nombre: str
    identificacion: str
    fecha: date
    descripcion: str | None
    estado: str
    total: Decimal
    procesado_en: datetime | None
    procesado_por: str | None
    anulacion: AnulacionPago | None
    formas: list[FormaPagado]
    cuotas: list[CuotaAplicada]
    trazabilidad: list[str]
    auditoria: AuditoriaPago

    @property
    def puede_anular(self) -> bool:
        return self.estado == "PROCESADO"


@dataclass(frozen=True)
class FilaAuditoriaPago:
    pago_id: int
    numero: int
    creado_por: str | None
    creado_en: datetime | None
    actualizado_por: str | None
    actualizado_en: datetime | None
    eliminado_por: str | None
    eliminado_en: datetime | None


@dataclass(frozen=True)
class PagoDeCuota:
    """Pago que afecta una cuota CxP (para PAGOS APLICADOS en CxP y compras)."""

    cuota_id: int
    pago_id: int
    numero: int
    numero_cuota: int
    fecha: date
    monto: Decimal
    estado: str


@dataclass(frozen=True)
class PagoCreado:
    id: int
    numero: int
    total: Decimal
    estado: str


@dataclass(frozen=True)
class DatosExportacionPagos:
    filas: list[PagoFila]
    totales: TotalesPagos
    empresa: str
    ruc: str | None
    ruta_logo: str | None
    usuario: str | None
