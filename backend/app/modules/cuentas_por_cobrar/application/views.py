"""Vistas de salida de cuentas por cobrar (DTO de aplicación, sin HTTP ni SQL)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from app.modules.cuentas_por_cobrar.domain import reglas
from app.shared.application.paginacion import Pagina

CERO_RETENCION = Decimal("0.00")  # la CxC no tiene retención: la columna $ RETENCIÓN siempre es 0.00


@dataclass(frozen=True)
class CuotaRef:
    """Cuota para facturación y otros módulos (contrato público del módulo)."""

    id: int
    numero_cuota: int
    fecha_emision: date
    fecha_vencimiento: date
    monto: Decimal
    pagado: Decimal  # monto - saldo
    saldo: Decimal
    estado: str  # estado guardado: PENDIENTE | PARCIAL | PAGADA | ANULADA


@dataclass(frozen=True)
class CuotaFila:
    """Una cuota con su factura, cliente y cálculos de cartera. Es la fila del listado y del detalle."""

    id: int
    cliente_id: int
    nombre: str
    identificacion: str
    telefono: str | None
    correo: str | None
    tipo_documento: str
    documento_id: int
    numero_documento: str | None
    numero_recibo: str | None
    total_documento: Decimal | None
    numero_cuota: int
    fecha_emision: date
    fecha_vencimiento: date
    dias: int | None
    cartera: str
    monto: Decimal
    pagado: Decimal
    saldo: Decimal
    pendiente: Decimal
    estado: str  # visible: PENDIENTE | PARCIAL | VENCIDA | PAGADA | ANULADA
    estado_cuota: str  # guardado en la tabla

    @property
    def retencion(self) -> Decimal:
        return CERO_RETENCION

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
class ClienteResumen:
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
    estado: str  # estado de la factura: BORRADOR, AUTORIZADA, CANCELADA...
    tipo_credito: str | None
    periodicidad: str | None
    cliente: ClienteResumen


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
class CobroAplicado:
    """Cobro que afecta una cuota. La fase 6 (cobros) lo llena; hoy no hay cobros."""

    cuota_id: int
    referencia: str
    fecha: date
    monto: Decimal
    estado: str
    cobro_id: int
    numero: int
    numero_cuota: int


@dataclass(frozen=True)
class DocumentoDetalle:
    cabecera: CabeceraDocumento
    cuotas: list[CuotaFila]
    totales: TotalesCuotas
    cuotas_vencidas: int
    cuotas_pagadas: int
    estado_cartera: str
    editable: bool
    cobros_aplicados: list[CobroAplicado]
    cambios: list[CambioFila]
    auditoria: list[FilaAuditoria]


@dataclass(frozen=True)
class CuotaEdicion:
    """Cuota bloqueada para editar el cronograma: pagado = monto - saldo guardado."""

    id: int
    numero_cuota: int
    fecha_vencimiento: date
    monto: Decimal
    pagado: Decimal
    estado: str


@dataclass(frozen=True)
class CuotaEditada:
    id: int
    fecha_vencimiento: date
    monto: Decimal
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
class VistaPreviaAnteriores:
    """Facturas AUTORIZADAS sin cuentas por cobrar: cuántas son y cuánto suman."""

    cantidad: int
    total: Decimal


@dataclass(frozen=True)
class ResultadoAnteriores:
    """Cuotas creadas por la acción GENERAR CUENTAS ANTERIORES (0 si ya estaban generadas)."""

    creadas: int
    total: Decimal


@dataclass(frozen=True)
class DatosExportacion:
    filas: list[CuotaFila]
    totales: TotalesCuotas
    empresa: str
    ruc: str | None
    ruta_logo: str | None
    usuario: str | None


@dataclass(frozen=True)
class CuotaBloqueada:
    """Cuota CxC leída para cobros (con FOR UPDATE cuando se bloquea): datos del documento y del cliente."""

    id: int
    cliente_id: int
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
    """Cuota con saldo de un cliente (sin anuladas), para elegir cuotas al registrar un cobro."""

    id: int
    cliente_id: int
    tipo_documento: str
    documento_id: int
    numero_documento: str | None
    numero_cuota: int
    fecha_vencimiento: date
    monto: Decimal
    pagado: Decimal
    saldo: Decimal
    estado: str
