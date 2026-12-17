from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.shared.infrastructure.filtros.esquemas import CondicionFiltro
from app.modules.facturacion.application.dto import (
    CronogramaFactura,
    DetalleFactura,
    EstadisticasFactura,
    EstadoEstadistica,
    GuardarFacturaCommand,
    ImpuestoEstadistica,
    ItemFacturaCommand,
    ListarFacturasQuery,
    TotalesFactura,
)
from app.modules.facturacion.domain.entities import EstadoFactura, Factura, FacturaItem, FormaPago, FormaPagoSri, TipoReceptor
from app.modules.inventario.domain.entities import TipoImpuesto


class ItemFacturaRequest(BaseModel):
    producto_id: int | None = None
    servicio_id: int | None = None
    descripcion: str
    codigo: str | None = None
    cantidad: Decimal = Field(..., gt=0)
    precio_unitario: Decimal = Field(..., ge=0)
    descuento_porcentaje: Decimal = Field(default=Decimal("0"), ge=0)
    aplica_iva: bool = True
    tipo_impuesto: TipoImpuesto
    bodega_id: int | None = None

    def to_command(self) -> ItemFacturaCommand:
        return ItemFacturaCommand(**self.model_dump())


class FacturaCreateRequest(BaseModel):
    tipo_receptor: TipoReceptor
    cliente_id: int | None = None
    forma_pago_id: int | None = None
    fecha_emision: date
    fecha_vencimiento: date | None = None
    fecha_pago: date | None = None
    notas: str | None = None
    terminos: str | None = None
    tipo_credito_id: int | None = None
    items: list[ItemFacturaRequest]

    def to_command(self, factura_id: int | None = None) -> GuardarFacturaCommand:
        data = self.model_dump()
        items = [ItemFacturaCommand(**item) for item in data.pop("items")]
        return GuardarFacturaCommand(factura_id=factura_id, items=items, **data)


class ItemFacturaResponse(BaseModel):
    id: int
    producto_id: int | None = None
    servicio_id: int | None = None
    descripcion: str
    codigo: str | None = None
    cantidad: Decimal
    precio_unitario: Decimal
    descuento_porcentaje: Decimal
    aplica_iva: bool
    tipo_impuesto: TipoImpuesto
    bodega_id: int | None = None
    bodega_nombre: str | None = None
    aplica_inventario: bool = False
    subtotal: Decimal
    iva_amount: Decimal
    total: Decimal

    @classmethod
    def from_domain(cls, item: FacturaItem) -> "ItemFacturaResponse":
        return cls(
            id=item.id or 0,
            producto_id=item.producto_id,
            servicio_id=item.servicio_id,
            descripcion=item.descripcion,
            codigo=item.codigo,
            cantidad=item.cantidad,
            precio_unitario=item.precio_unitario,
            descuento_porcentaje=item.descuento_porcentaje,
            aplica_iva=item.aplica_iva,
            tipo_impuesto=item.tipo_impuesto,
            bodega_id=item.bodega_id,
            bodega_nombre=item.bodega_nombre,
            aplica_inventario=item.aplica_inventario,
            subtotal=item.subtotal,
            iva_amount=item.iva_amount,
            total=item.total,
        )


class FacturaResponse(BaseModel):
    id: int
    empresa_id: int
    punto_emision_id: int
    numero: str
    tipo_receptor: TipoReceptor
    estado: EstadoFactura
    cliente_id: int | None = None
    forma_pago_id: int | None = None
    fecha_emision: date
    fecha_vencimiento: date | None = None
    fecha_pago: date | None = None
    fecha_autorizacion: datetime | None = None
    clave_acceso: str | None = None
    xml_content: str | None = None
    reason_error: str | None = None
    numero_autorizacion: str | None = None
    subtotal_15: Decimal
    subtotal_5: Decimal
    subtotal_0: Decimal
    subtotal_objeto: Decimal
    subtotal_exento: Decimal
    iva_15: Decimal
    iva_5: Decimal
    iva_0: Decimal = Decimal("0")
    subtotal: Decimal = Decimal("0")
    descuento: Decimal
    total: Decimal
    notas: str | None = None
    terminos: str | None = None
    cliente_nombres: str | None = None
    cliente_identificacion: str | None = None
    cliente_correo: str | None = None
    cliente_direccion: str | None = None
    cliente_telefono: str | None = None
    forma_pago_nombre: str | None = None
    forma_pago_sri_codigo: str | None = None
    items: list[ItemFacturaResponse] = []
    creado_en: datetime | None = None
    tipo_credito_id: int | None = None
    cuentas_cobrar_generadas_en: datetime | None = None
    error_cuentas_cobrar: str | None = None
    error_inventario: str | None = None
    reintentar_automaticos: bool = False
    motivo_anulacion: str | None = None
    anulado_en: datetime | None = None
    anulado_por: int | None = None

    @classmethod
    def from_domain(cls, factura: Factura) -> "FacturaResponse":
        return cls(
            id=factura.id or 0,
            empresa_id=factura.empresa_id,
            punto_emision_id=factura.punto_emision_id,
            numero=factura.numero,
            tipo_receptor=factura.tipo_receptor,
            estado=factura.estado,
            cliente_id=factura.cliente_id,
            forma_pago_id=factura.forma_pago_id,
            fecha_emision=factura.fecha_emision,
            fecha_vencimiento=factura.fecha_vencimiento,
            fecha_pago=factura.fecha_pago,
            fecha_autorizacion=factura.fecha_autorizacion,
            clave_acceso=factura.clave_acceso,
            xml_content=factura.xml_content,
            reason_error=factura.reason_error,
            numero_autorizacion=factura.numero_autorizacion,
            subtotal_15=factura.subtotal_15,
            subtotal_5=factura.subtotal_5,
            subtotal_0=factura.subtotal_0,
            subtotal_objeto=factura.subtotal_objeto,
            subtotal_exento=factura.subtotal_exento,
            iva_15=factura.iva_15,
            iva_5=factura.iva_5,
            iva_0=Decimal("0"),
            subtotal=factura.subtotal,
            descuento=factura.descuento,
            total=factura.total,
            notas=factura.notas,
            terminos=factura.terminos,
            cliente_nombres=factura.cliente_nombres,
            cliente_identificacion=factura.cliente_identificacion,
            cliente_correo=factura.cliente_correo,
            cliente_direccion=factura.cliente_direccion,
            cliente_telefono=factura.cliente_telefono,
            forma_pago_nombre=factura.forma_pago_nombre,
            forma_pago_sri_codigo=factura.forma_pago_sri_codigo,
            items=[ItemFacturaResponse.from_domain(item) for item in factura.items],
            creado_en=factura.creado_en,
            tipo_credito_id=factura.tipo_credito_id,
            cuentas_cobrar_generadas_en=factura.cuentas_cobrar_generadas_en,
            error_cuentas_cobrar=factura.error_cuentas_cobrar,
            error_inventario=factura.error_inventario,
            reintentar_automaticos=bool(factura.error_inventario or factura.error_cuentas_cobrar),
            motivo_anulacion=factura.motivo_anulacion,
            anulado_en=factura.anulado_en,
            anulado_por=factura.anulado_por,
        )


class FacturaDataResponse(BaseModel):
    data: FacturaResponse
    message: str


class FacturaTotalesResponse(BaseModel):
    cantidad: int
    subtotal: Decimal
    iva_15: Decimal
    iva_5: Decimal
    iva_0: Decimal
    total: Decimal

    @classmethod
    def from_domain(cls, totales: TotalesFactura) -> "FacturaTotalesResponse":
        return cls(
            cantidad=totales.cantidad,
            subtotal=totales.subtotal,
            iva_15=totales.iva_15,
            iva_5=totales.iva_5,
            iva_0=totales.iva_0,
            total=totales.total,
        )


class FacturaListResponse(BaseModel):
    data: list[FacturaResponse]
    total: int
    page: int
    size: int
    pages: int
    totales: FacturaTotalesResponse | None = None
    message: str = "Facturas"


class EstadoEstadisticaResponse(BaseModel):
    estado: EstadoFactura
    cantidad: int
    subtotal: Decimal
    iva_15: Decimal
    iva_5: Decimal
    iva_0: Decimal
    total: Decimal
    numeros: list[str] = []

    @classmethod
    def from_domain(cls, fila: EstadoEstadistica) -> "EstadoEstadisticaResponse":
        return cls(
            estado=fila.estado,
            cantidad=fila.cantidad,
            subtotal=fila.subtotal,
            iva_15=fila.iva_15,
            iva_5=fila.iva_5,
            iva_0=fila.iva_0,
            total=fila.total,
            numeros=fila.numeros,
        )


class ImpuestoEstadisticaResponse(BaseModel):
    tasa: int
    subtotal: Decimal
    iva: Decimal
    total: Decimal

    @classmethod
    def from_domain(cls, fila: ImpuestoEstadistica) -> "ImpuestoEstadisticaResponse":
        return cls(tasa=fila.tasa, subtotal=fila.subtotal, iva=fila.iva, total=fila.total)


class EstadisticasFacturaResponse(BaseModel):
    fecha_desde: date | None = None
    fecha_hasta: date | None = None
    por_estado: list[EstadoEstadisticaResponse]
    totales: FacturaTotalesResponse
    por_impuesto: list[ImpuestoEstadisticaResponse]

    @classmethod
    def from_domain(cls, data: EstadisticasFactura) -> "EstadisticasFacturaResponse":
        return cls(
            fecha_desde=data.fecha_desde,
            fecha_hasta=data.fecha_hasta,
            por_estado=[EstadoEstadisticaResponse.from_domain(fila) for fila in data.por_estado],
            totales=FacturaTotalesResponse.from_domain(data.totales),
            por_impuesto=[ImpuestoEstadisticaResponse.from_domain(fila) for fila in data.por_impuesto],
        )


class EstadisticasDataResponse(BaseModel):
    data: EstadisticasFacturaResponse
    message: str = "Estadísticas de facturas"


class FormaPagoResponse(BaseModel):
    id: int
    codigo: str
    nombre: str
    forma_pago_sri_id: int | None = None
    forma_pago_sri_codigo: str | None = None
    forma_pago_sri_nombre: str | None = None
    aplica_venta: bool
    aplica_compra: bool
    activo: bool

    @classmethod
    def from_domain(cls, forma: FormaPago) -> "FormaPagoResponse":
        return cls(
            id=forma.id,
            codigo=forma.codigo,
            nombre=forma.nombre,
            forma_pago_sri_id=forma.forma_pago_sri_id,
            forma_pago_sri_codigo=forma.forma_pago_sri_codigo,
            forma_pago_sri_nombre=forma.forma_pago_sri_nombre,
            aplica_venta=forma.aplica_venta,
            aplica_compra=forma.aplica_compra,
            activo=forma.activo,
        )


class FormaPagoSriResponse(BaseModel):
    id: int
    codigo: str
    nombre: str
    activo: bool

    @classmethod
    def from_domain(cls, forma: FormaPagoSri) -> "FormaPagoSriResponse":
        return cls(id=forma.id, codigo=forma.codigo, nombre=forma.nombre, activo=forma.activo)


def listar_facturas_query(
    page: int,
    size: int,
    search: str | None,
    estado: EstadoFactura | None,
    cliente_id: int | None,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
    condiciones: list[CondicionFiltro] | None = None,
    orden: str | None = None,
) -> ListarFacturasQuery:
    return ListarFacturasQuery(
        page=page,
        size=size,
        search=search,
        estado=estado,
        cliente_id=cliente_id,
        condiciones=tuple(condiciones or ()),
        orden=orden,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
    )


class CancelarFacturaRequest(BaseModel):
    motivo: str = Field(..., max_length=255)

    @field_validator("motivo")
    @classmethod
    def _motivo_no_vacio(cls, valor: str) -> str:
        limpio = valor.strip()
        if not limpio:
            raise ValueError("INDIQUE EL MOTIVO DE LA ANULACIÓN")
        return limpio


class MovimientoFacturaResponse(BaseModel):
    id: int
    codigo: str
    tipo: str
    bodega_id: int
    bodega_nombre: str | None = None
    fecha: date | None = None
    descripcion: str
    usuario: str | None = None
    motivo: str | None = None
    movimiento_reversado_id: int | None = None
    lineas: list[dict]

    @classmethod
    def from_domain(cls, mov) -> "MovimientoFacturaResponse":
        return cls(
            id=mov.id,
            codigo=mov.codigo,
            tipo=mov.tipo,
            bodega_id=mov.bodega_id,
            bodega_nombre=mov.bodega_nombre,
            fecha=mov.fecha,
            descripcion=mov.descripcion,
            usuario=mov.usuario_nombre,
            motivo=mov.motivo,
            movimiento_reversado_id=mov.movimiento_reversado_id,
            lineas=[{"producto": nombre, "cantidad": cantidad} for nombre, cantidad in mov.lineas],
        )


class CuotaFacturaResponse(BaseModel):
    id: int
    numero_cuota: int
    fecha_vencimiento: date
    monto: Decimal
    pagado: Decimal
    saldo: Decimal
    estado: str


class CuentasFacturaResponse(BaseModel):
    total: Decimal
    pagado: Decimal
    saldo: Decimal
    cuotas: list[CuotaFacturaResponse]


class AnulacionResponse(BaseModel):
    motivo: str
    anulado_en: datetime | None = None
    anulado_por: int | None = None
    anulado_por_nombre: str | None = None


class FacturaDetalleResponse(FacturaResponse):
    salida_inventario: list[MovimientoFacturaResponse] = []
    reverso_inventario: list[MovimientoFacturaResponse] = []
    cuentas_por_cobrar: CuentasFacturaResponse | None = None
    cobros_aplicados: list[dict] = []
    anulacion: AnulacionResponse | None = None

    @classmethod
    def from_detalle(cls, factura: Factura, detalle: DetalleFactura) -> "FacturaDetalleResponse":
        base = FacturaResponse.from_domain(factura).model_dump()
        cuotas = detalle.cuotas
        cuentas = None
        if cuotas:
            cuentas = CuentasFacturaResponse(
                total=factura.total,
                pagado=sum((c.pagado for c in cuotas), Decimal("0")),
                saldo=sum((c.saldo for c in cuotas), Decimal("0")),
                cuotas=[CuotaFacturaResponse(**c.__dict__) for c in cuotas],
            )
        anulacion = None
        if factura.anulado_en or factura.motivo_anulacion:
            anulacion = AnulacionResponse(
                motivo=factura.motivo_anulacion or "",
                anulado_en=factura.anulado_en,
                anulado_por=factura.anulado_por,
                anulado_por_nombre=detalle.anulado_por_nombre,
            )
        return cls(
            **base,
            salida_inventario=[MovimientoFacturaResponse.from_domain(m) for m in detalle.salida],
            reverso_inventario=[MovimientoFacturaResponse.from_domain(m) for m in detalle.reverso],
            cuentas_por_cobrar=cuentas,
            cobros_aplicados=detalle.cobros,
            anulacion=anulacion,
        )


class FacturaDetalleDataResponse(BaseModel):
    data: FacturaDetalleResponse
    message: str


class CronogramaCuotaResponse(BaseModel):
    numero_cuota: int
    fecha_vencimiento: date
    monto: Decimal


class CronogramaFacturaResponse(BaseModel):
    total: Decimal
    tipo_credito_id: int | None = None
    cuotas: list[CronogramaCuotaResponse]

    @classmethod
    def from_domain(cls, cronograma: CronogramaFactura) -> "CronogramaFacturaResponse":
        return cls(
            total=cronograma.total,
            tipo_credito_id=cronograma.tipo_credito_id,
            cuotas=[CronogramaCuotaResponse(**c.__dict__) for c in cronograma.cuotas],
        )


class CronogramaDataResponse(BaseModel):
    data: CronogramaFacturaResponse
    message: str
