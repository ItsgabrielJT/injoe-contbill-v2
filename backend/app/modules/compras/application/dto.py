"""DTOs de compras: contexto de tenant, comandos de entrada y registros planos de salida."""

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
    producto_id: int | None
    servicio_id: int | None
    bodega_id: int | None
    codigo: str | None
    descripcion: str | None
    cantidad: Decimal
    precio_unitario: Decimal
    descuento_porcentaje: Decimal
    tipo_impuesto: str


@dataclass(frozen=True)
class CompraEntrada:
    """Cuerpo del formulario de compra (sin totales: el backend los recalcula)."""

    numero_documento: str
    proveedor_id: int
    fecha_emision: date
    items: list[ItemEntrada]
    fecha_vencimiento: date | None = None
    fecha_pago: date | None = None
    tipo_credito_id: int | None = None
    sustento_tributario_id: int | None = None
    bodega_id: int | None = None
    forma_pago_id: int | None = None
    numero_autorizacion: str | None = None
    fecha_autorizacion_sri: datetime | None = None
    notas: str | None = None
    terminos: str | None = None
    retenciones_ids: tuple[int, ...] = ()


@dataclass
class ItemRegistro:
    id: int | None
    producto_id: int | None
    servicio_id: int | None
    bodega_id: int | None
    codigo: str | None
    descripcion: str
    cantidad: Decimal
    precio_unitario: Decimal
    descuento_porcentaje: Decimal
    tipo_impuesto: str
    subtotal: Decimal = Decimal("0")
    iva_amount: Decimal = Decimal("0")
    total: Decimal = Decimal("0")
    movimiento_inventario_id: int | None = None
    inventario_ingresado_en: datetime | None = None


@dataclass
class RetencionRegistro:
    id: int | None
    tipo_retencion_id: int
    base_imponible: Decimal
    porcentaje: Decimal
    valor_retenido: Decimal


@dataclass
class CompraRegistro:
    """Cabecera completa tal como se guarda. El repositorio lo convierte a modelos SQLAlchemy."""

    id: int | None
    empresa_id: int
    punto_emision_id: int
    usuario_id: int
    numero_documento: str
    proveedor_id: int
    estado: str
    fecha_emision: date
    fecha_vencimiento: date | None = None
    fecha_pago: date | None = None
    tipo_credito_id: int | None = None
    sustento_tributario_id: int | None = None
    bodega_id: int | None = None
    forma_pago_id: int | None = None
    numero_autorizacion: str | None = None
    fecha_autorizacion_sri: datetime | None = None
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
    notas: str | None = None
    terminos: str | None = None
    inventario_ingresado_en: datetime | None = None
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
    retenciones: list[RetencionRegistro] = field(default_factory=list)
