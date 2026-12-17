from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from app.modules.facturacion.domain.entities import EstadoFactura, TipoReceptor
from app.modules.inventario.domain.entities import TipoImpuesto
from app.shared.infrastructure.filtros.esquemas import CondicionFiltro


@dataclass(frozen=True)
class ContextoTenant:
    empresa_id: int
    punto_emision_id: int
    usuario_id: int


@dataclass(frozen=True)
class ItemFacturaCommand:
    producto_id: int | None
    servicio_id: int | None
    descripcion: str
    codigo: str | None
    cantidad: Decimal
    precio_unitario: Decimal
    descuento_porcentaje: Decimal
    aplica_iva: bool
    tipo_impuesto: TipoImpuesto
    bodega_id: int | None = None


@dataclass(frozen=True)
class GuardarFacturaCommand:
    factura_id: int | None
    tipo_receptor: TipoReceptor
    cliente_id: int | None
    forma_pago_id: int | None
    fecha_emision: date
    fecha_vencimiento: date | None
    fecha_pago: date | None
    notas: str | None
    terminos: str | None
    items: list[ItemFacturaCommand] = field(default_factory=list)
    tipo_credito_id: int | None = None


@dataclass(frozen=True)
class ListarFacturasQuery:
    page: int = 1
    size: int = 10
    search: str | None = None
    estado: EstadoFactura | None = None
    cliente_id: int | None = None
    fecha_desde: date | None = None
    fecha_hasta: date | None = None
    condiciones: tuple[CondicionFiltro, ...] = ()
    orden: str | None = None


@dataclass
class TotalesFactura:
    cantidad: int = 0
    subtotal: Decimal = Decimal("0")
    iva_15: Decimal = Decimal("0")
    iva_5: Decimal = Decimal("0")
    iva_0: Decimal = Decimal("0")
    total: Decimal = Decimal("0")


@dataclass
class ImpuestoEstadistica:
    tasa: int
    subtotal: Decimal = Decimal("0")
    iva: Decimal = Decimal("0")
    total: Decimal = Decimal("0")


@dataclass
class EstadoEstadistica:
    estado: EstadoFactura
    cantidad: int = 0
    subtotal: Decimal = Decimal("0")
    iva_15: Decimal = Decimal("0")
    iva_5: Decimal = Decimal("0")
    iva_0: Decimal = Decimal("0")
    total: Decimal = Decimal("0")
    numeros: list[str] = field(default_factory=list)


@dataclass
class EstadisticasFactura:
    fecha_desde: date | None
    fecha_hasta: date | None
    por_estado: list[EstadoEstadistica] = field(default_factory=list)
    totales: TotalesFactura = field(default_factory=TotalesFactura)
    por_impuesto: list[ImpuestoEstadistica] = field(default_factory=list)


@dataclass(frozen=True)
class MovimientoFactura:
    """Movimiento de inventario de una factura (salida, reverso) para el detalle."""

    id: int
    codigo: str
    tipo: str
    bodega_id: int
    bodega_nombre: str | None
    fecha: date | None
    descripcion: str
    usuario_nombre: str | None
    motivo: str | None
    movimiento_reversado_id: int | None
    lineas: list[tuple[str | None, Decimal]] = field(default_factory=list)  # (producto, cantidad)


@dataclass(frozen=True)
class CuotaFactura:
    id: int
    numero_cuota: int
    fecha_vencimiento: date
    monto: Decimal
    pagado: Decimal
    saldo: Decimal
    estado: str


@dataclass(frozen=True)
class DetalleFactura:
    """Secciones de rastro de una factura: salida, reverso, cuentas por cobrar, cobros y anulación."""

    salida: list[MovimientoFactura] = field(default_factory=list)
    reverso: list[MovimientoFactura] = field(default_factory=list)
    cuotas: list[CuotaFactura] = field(default_factory=list)
    cobros: list[dict] = field(default_factory=list)
    anulado_por_nombre: str | None = None


@dataclass(frozen=True)
class CronogramaCuota:
    numero_cuota: int
    fecha_vencimiento: date
    monto: Decimal


@dataclass(frozen=True)
class CronogramaFactura:
    """Vista previa del cronograma al registrar (mismo cálculo que al crear las cuotas)."""

    total: Decimal
    tipo_credito_id: int | None
    cuotas: list[CronogramaCuota] = field(default_factory=list)
