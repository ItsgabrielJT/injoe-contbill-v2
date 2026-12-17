"""DTOs de notas de crédito de proveedor: contexto de tenant, comandos de entrada y registros planos."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal


@dataclass(frozen=True)
class ContextoTenant:
    empresa_id: int
    punto_emision_id: int
    usuario_id: int


@dataclass(frozen=True)
class ItemEntrada:
    """Línea que referencia una línea de la compra. Precio, descuento e impuesto salen de la compra."""

    compra_item_id: int
    cantidad: Decimal
    bodega_id: int | None = None


@dataclass(frozen=True)
class NotaCreditoEntrada:
    numero: str
    compra_id: int
    fecha_emision: date
    tipo: str
    items: list[ItemEntrada]
    motivo_codigo: str | None = None
    motivo: str | None = None
    observacion: str | None = None
    numero_autorizacion: str | None = None
    clave_acceso: str | None = None


@dataclass(frozen=True)
class DatosProcesar:
    fecha_emision: date | None = None


@dataclass(frozen=True)
class DetallesEntrada:
    observacion: str | None = None


@dataclass
class ItemRegistro:
    id: int | None
    compra_item_id: int
    producto_id: int | None
    servicio_id: int | None
    bodega_id: int | None
    descripcion: str
    cantidad: Decimal
    precio_unitario: Decimal
    descuento_porcentaje: Decimal
    tipo_impuesto: str
    subtotal: Decimal = Decimal("0")
    iva_amount: Decimal = Decimal("0")
    total: Decimal = Decimal("0")
    movimiento_inventario_id: int | None = None
    inventario_egresado_en: datetime | None = None


@dataclass
class NotaCreditoRegistro:
    id: int | None
    empresa_id: int
    punto_emision_id: int
    usuario_id: int
    numero: str
    compra_id: int
    proveedor_id: int
    tipo: str
    estado: str
    fecha_emision: date
    motivo_codigo: str | None = None
    motivo: str | None = None
    observacion: str | None = None
    numero_autorizacion: str | None = None
    clave_acceso: str | None = None
    subtotal_15: Decimal = Decimal("0")
    subtotal_5: Decimal = Decimal("0")
    subtotal_0: Decimal = Decimal("0")
    subtotal_objeto: Decimal = Decimal("0")
    subtotal_exento: Decimal = Decimal("0")
    iva_15: Decimal = Decimal("0")
    iva_5: Decimal = Decimal("0")
    ice: Decimal = Decimal("0")
    irbpnr: Decimal = Decimal("0")
    descuento: Decimal = Decimal("0")
    total: Decimal = Decimal("0")
    inventario_egresado_en: datetime | None = None
    aplicado_en: datetime | None = None
    procesado_en: datetime | None = None
    procesado_por: int | None = None
    motivo_anulacion: str | None = None
    anulado_en: datetime | None = None
    anulado_por: int | None = None
    creado_por: int | None = None
    creado_en: datetime | None = None
    actualizado_por: int | None = None
    actualizado_en: datetime | None = None
    eliminado_por: int | None = None
    eliminado_en: datetime | None = None
    items: list[ItemRegistro] = field(default_factory=list)
