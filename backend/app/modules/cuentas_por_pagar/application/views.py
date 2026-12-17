"""Vistas de salida de cuentas por pagar (DTO de aplicación, sin HTTP ni SQL)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from app.modules.cuentas_por_pagar.domain import reglas
from app.shared.application.paginacion import Pagina


@dataclass(frozen=True)
class CuotaRef:
    """Cuota para compras, pagos y notas de crédito (contrato público del módulo)."""

    id: int
    numero_cuota: int
    fecha_emision: date
    fecha_vencimiento: date
    monto: Decimal
    retencion: Decimal  # parte de la cuota retenida: se resta del saldo; no cuenta como pagado
    pagado: Decimal  # monto - retencion - saldo (sin retención)
    saldo: Decimal
    estado: str  # estado guardado: PENDIENTE | PARCIAL | PAGADA | ANULADA


@dataclass(frozen=True)
class CuotaBloqueada:
    id: int
    proveedor_id: int
    tipo_documento: str
    documento_id: int
    numero_documento: str | None
    numero_cuota: int
    fecha_vencimiento: date
    monto: Decimal
    saldo: Decimal
    estado: str


@dataclass(frozen=True)
class CuotaPendiente:
    id: int
    proveedor_id: int
    tipo_documento: str
    documento_id: int
    numero_documento: str | None
    numero_cuota: int
    fecha_vencimiento: date
    monto: Decimal
    retencion: Decimal
    pagado: Decimal
    saldo: Decimal
    estado: str


@dataclass(frozen=True)
class CuotaFila:
    """Una cuota con su documento, proveedor y cálculos de cartera. Es la fila del listado y del detalle."""

    id: int
    proveedor_id: int
    nombre: str
    identificacion: str
    telefono: str | None
    correo: str | None
    tipo_documento: str
    documento_id: int
    numero_documento: str | None
    total_documento: Decimal | None
    numero_cuota: int
    fecha_emision: date
    fecha_vencimiento: date
    dias: int | None
    cartera: str
    monto: Decimal
    pagado: Decimal
    retencion: Decimal
    saldo: Decimal
    pendiente: Decimal
    estado: str  # visible: PENDIENTE | PARCIAL | VENCIDA | PAGADA | ANULADA
    estado_cuota: str  # guardado en la tabla

    @property
    def tipo_identificacion(self) -> str:
        return reglas.tipo_identificacion(self.identificacion)


@dataclass(frozen=True)
class TotalesCuotas:
    cuota: Decimal
    pagado: Decimal
    retencion: Decimal
    saldo: Decimal
    pendiente: Decimal


@dataclass(frozen=True)
class ListadoCuentas:
    pagina: Pagina[CuotaFila]
    totales: TotalesCuotas


@dataclass(frozen=True)
class ProveedorResumen:
    id: int
    nombre: str
    identificacion: str
    telefono: str | None
    correo: str | None

    @property
    def tipo_identificacion(self) -> str:
        return reglas.tipo_identificacion(self.identificacion)


@dataclass(frozen=True)
class CabeceraDocumento:
    tipo_documento: str
    documento_id: int
    numero_documento: str
    fecha_emision: date
    fecha_vencimiento: date | None
    total: Decimal
    estado: str
    tipo_credito: str | None
    periodicidad: str | None
    proveedor: ProveedorResumen


@dataclass(frozen=True)
class CambioFila:
    id: int
    numero_cuota: int
    campo: str
    valor_anterior: str | None
    valor_nuevo: str | None
    cambiado_por: str | None
    cambiado_en: datetime


@dataclass(frozen=True)
class FilaAuditoria:
    cuota_id: int
    tipo_documento: str
    numero_documento: str | None
    numero_cuota: int
    creado_por: str | None
    creado_en: datetime | None
    actualizado_por: str | None
    actualizado_en: datetime | None
    eliminado_por: str | None
    eliminado_en: datetime | None


@dataclass(frozen=True)
class PagoAplicado:
    """Pago que afecta una cuota. La fase de pagos a proveedores lo llena; hoy no hay pagos."""

    cuota_id: int
    referencia: str
    fecha: date
    monto: Decimal
    estado: str
    pago_id: int
    numero: int
    numero_cuota: int
    tipo: str = "PAGO"  # PAGO | NOTA_CREDITO (en NOTA_CREDITO, pago_id es el id de la nota y numero es 0)


@dataclass(frozen=True)
class DocumentoDetalle:
    cabecera: CabeceraDocumento
    cuotas: list[CuotaFila]
    totales: TotalesCuotas
    cuotas_vencidas: int
    cuotas_pagadas: int
    estado_cartera: str
    editable: bool
    pagos_aplicados: list[PagoAplicado]
    cambios: list[CambioFila]
    auditoria: list[FilaAuditoria]


@dataclass(frozen=True)
class CuotaEdicion:
    """Cuota bloqueada para editar el cronograma: pagado = monto - retencion - saldo guardado (sin retención).
    retencion se conserva al editar y el monto nunca puede bajar de retencion."""

    id: int
    numero_cuota: int
    fecha_vencimiento: date
    monto: Decimal
    pagado: Decimal
    retencion: Decimal
    estado: str


@dataclass(frozen=True)
class CuotaEditada:
    id: int
    fecha_vencimiento: date
    monto: Decimal
    retencion: Decimal
    saldo: Decimal
    estado: str


@dataclass(frozen=True)
class RegistroCambio:
    cuota_id: int
    numero_cuota: int
    campo: str
    valor_anterior: str | None
    valor_nuevo: str | None


@dataclass(frozen=True)
class DatosExportacion:
    filas: list[CuotaFila]
    totales: TotalesCuotas
    empresa: str
    ruc: str | None
    ruta_logo: str | None
    usuario: str | None
