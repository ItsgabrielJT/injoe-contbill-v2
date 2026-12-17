from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.compras.application.dto import CompraEntrada, ItemEntrada, ItemRegistro, RetencionRegistro
from app.modules.compras.application.ports.repositorios import ResumenCompra, TotalesCompras
from app.modules.compras.application.ports.repositorios import TipoRetencionProveedor
from app.modules.compras.application.use_cases.compras import (
    DefaultsProveedor,
    DetalleCompra,
    DetallesEntrada,
    ProcesarEntrada,
    VistaPrevia,
)
from app.shared.domain.dinero import redondear

TipoImpuestoIn = Literal["0", "5", "15", "no_objeto", "exento_iva"]
MAX_LINEAS = 200


SEIS_DECIMALES = Decimal("0.000001")


def _dec(valor: Decimal | None) -> str:
    return str(redondear(valor or Decimal("0")))


def _dec6(valor: Decimal | None) -> str:
    """Cantidad o precio de ítem: hasta 6 decimales, sin ceros finales sobrantes, mínimo 2 decimales."""
    cuantizado = (valor or Decimal("0")).quantize(SEIS_DECIMALES, rounding=ROUND_HALF_UP)
    entero, _, decimales = format(cuantizado, "f").partition(".")
    return f"{entero}.{decimales.rstrip('0').ljust(2, '0')}"


class ItemCompraIn(BaseModel):
    producto_id: int | None = None
    servicio_id: int | None = None
    bodega_id: int | None = None
    codigo: str | None = Field(None, max_length=50)
    descripcion: str | None = Field(None, max_length=500)
    cantidad: Decimal = Field(..., gt=0, max_digits=18, decimal_places=6)
    precio_unitario: Decimal = Field(..., ge=0, max_digits=18, decimal_places=6)
    descuento_porcentaje: Decimal = Field(Decimal("0"), ge=0, le=100)
    tipo_impuesto: TipoImpuestoIn

    def a_entrada(self) -> ItemEntrada:
        return ItemEntrada(
            producto_id=self.producto_id,
            servicio_id=self.servicio_id,
            bodega_id=self.bodega_id,
            codigo=self.codigo,
            descripcion=self.descripcion,
            cantidad=self.cantidad,
            precio_unitario=self.precio_unitario,
            descuento_porcentaje=self.descuento_porcentaje,
            tipo_impuesto=self.tipo_impuesto,
        )


class CompraIn(BaseModel):
    """Cuerpo del formulario. No admite totales: el backend los recalcula."""

    numero_documento: str = Field(..., min_length=1, max_length=40)
    proveedor_id: int
    fecha_emision: date
    fecha_vencimiento: date | None = None
    fecha_pago: date | None = None
    tipo_credito_id: int | None = None
    sustento_tributario_id: int | None = None
    bodega_id: int | None = None
    forma_pago_id: int | None = None
    numero_autorizacion: str | None = Field(None, max_length=60)
    fecha_autorizacion_sri: datetime | None = None
    notas: str | None = Field(None, max_length=1000)
    terminos: str | None = Field(None, max_length=1000)
    retenciones_ids: list[int] = Field(default_factory=list, max_length=20)
    items: list[ItemCompraIn] = Field(..., min_length=1, max_length=MAX_LINEAS)

    def a_entrada(self) -> CompraEntrada:
        return CompraEntrada(
            numero_documento=self.numero_documento,
            proveedor_id=self.proveedor_id,
            fecha_emision=self.fecha_emision,
            fecha_vencimiento=self.fecha_vencimiento,
            fecha_pago=self.fecha_pago,
            tipo_credito_id=self.tipo_credito_id,
            sustento_tributario_id=self.sustento_tributario_id,
            bodega_id=self.bodega_id,
            forma_pago_id=self.forma_pago_id,
            numero_autorizacion=self.numero_autorizacion,
            fecha_autorizacion_sri=self.fecha_autorizacion_sri,
            notas=self.notas,
            terminos=self.terminos,
            items=[item.a_entrada() for item in self.items],
            retenciones_ids=tuple(self.retenciones_ids),
        )


class ProcesarIn(BaseModel):
    numero_autorizacion: str | None = Field(None, max_length=60)
    fecha_autorizacion_sri: datetime | None = None
    fecha_vencimiento: date | None = None
    fecha_pago: date | None = None
    retenciones_ids: list[int] | None = Field(None, max_length=20)  # None: usa las retenciones guardadas en el borrador

    def a_entrada(self) -> ProcesarEntrada:
        return ProcesarEntrada(
            numero_autorizacion=self.numero_autorizacion,
            fecha_autorizacion_sri=self.fecha_autorizacion_sri,
            fecha_vencimiento=self.fecha_vencimiento,
            fecha_pago=self.fecha_pago,
            retenciones_ids=tuple(self.retenciones_ids) if self.retenciones_ids is not None else None,
        )


class DetallesIn(BaseModel):
    notas: str | None = Field(None, max_length=1000)
    numero_autorizacion: str | None = Field(None, max_length=60)
    fecha_autorizacion_sri: datetime | None = None
    sustento_tributario_id: int | None = None
    retenciones_ids: list[int] | None = Field(None, max_length=20)

    def a_entrada(self) -> DetallesEntrada:
        return DetallesEntrada(
            notas=self.notas,
            numero_autorizacion=self.numero_autorizacion,
            fecha_autorizacion_sri=self.fecha_autorizacion_sri,
            sustento_tributario_id=self.sustento_tributario_id,
            retenciones_ids=tuple(self.retenciones_ids) if self.retenciones_ids is not None else None,
        )


class AnularIn(BaseModel):
    motivo: str = Field(..., min_length=1, max_length=255)


class LineaIngresoIn(BaseModel):
    item_id: int
    bodega_id: int


class IngresarStockIn(BaseModel):
    lineas: list[LineaIngresoIn] = Field(..., min_length=1, max_length=MAX_LINEAS)


class VistaPreviaIn(CompraIn):
    """Mismo cuerpo que al guardar; devuelve cálculo sin persistir."""


# ---------- salida ----------


class TotalesOut(BaseModel):
    subtotal: str
    imponible: str
    imponible_0: str
    iva: str
    total: str


class ItemOut(BaseModel):
    id: int | None
    producto_id: int | None
    servicio_id: int | None
    bodega_id: int | None
    bodega_nombre: str | None
    codigo: str | None
    descripcion: str
    cantidad: str
    precio_unitario: str
    descuento_porcentaje: str
    tipo_impuesto: str
    subtotal: str
    iva_amount: str
    total: str
    movimiento_inventario_id: int | None
    inventario_ingresado_en: datetime | None
    cantidad_devuelta: str = "0.00"

    @classmethod
    def de(cls, i: ItemRegistro, bodegas: dict[int, str], devueltas: dict[int, Decimal] | None = None) -> "ItemOut":
        return cls(
            cantidad_devuelta=_dec((devueltas or {}).get(i.id, Decimal("0"))),
            id=i.id,
            producto_id=i.producto_id,
            servicio_id=i.servicio_id,
            bodega_id=i.bodega_id,
            bodega_nombre=bodegas.get(i.bodega_id) if i.bodega_id else None,
            codigo=i.codigo,
            descripcion=i.descripcion,
            cantidad=_dec6(i.cantidad),
            precio_unitario=_dec6(i.precio_unitario),
            descuento_porcentaje=_dec(i.descuento_porcentaje),
            tipo_impuesto=i.tipo_impuesto,
            subtotal=_dec(i.subtotal),
            iva_amount=_dec(i.iva_amount),
            total=_dec(i.total),
            movimiento_inventario_id=i.movimiento_inventario_id,
            inventario_ingresado_en=i.inventario_ingresado_en,
        )


def _totales(c) -> TotalesOut:
    subtotal = c.subtotal_15 + c.subtotal_5 + c.subtotal_0 + c.subtotal_objeto + c.subtotal_exento
    return TotalesOut(
        subtotal=_dec(subtotal),
        imponible=_dec(c.subtotal_15 + c.subtotal_5),
        imponible_0=_dec(c.subtotal_0),
        iva=_dec(c.iva_15 + c.iva_5),
        total=_dec(c.total),
    )


class RetencionOut(BaseModel):
    id: int | None
    tipo_retencion_id: int
    tipo: str | None
    codigo_sri: str | None
    nombre: str | None
    base_imponible: str
    porcentaje: str
    valor_retenido: str


class CuotaOut(BaseModel):
    id: int
    numero_cuota: int
    fecha_emision: date
    fecha_vencimiento: date
    monto: str
    retencion: str
    pagado: str
    saldo: str
    estado: str


class MovimientoOut(BaseModel):
    id: int
    codigo: str
    tipo: str
    bodega_id: int
    bodega_nombre: str | None
    descripcion: str
    es_reverso: bool
    motivo: str | None
    lineas: list[dict]


class AnulacionOut(BaseModel):
    motivo: str
    usuario: str | None
    fecha: datetime | None


class AuditoriaOut(BaseModel):
    creado_por: str | None
    creado_en: datetime | None
    actualizado_por: str | None
    actualizado_en: datetime | None
    eliminado_por: str | None
    eliminado_en: datetime | None


class BanderasOut(BaseModel):
    puede_editar: bool
    puede_procesar: bool
    puede_ingresar_stock: bool
    puede_anular: bool
    puede_eliminar: bool


class DetalleCompraOut(BaseModel):
    id: int
    numero_documento: str
    estado: str
    proveedor: dict
    fecha_emision: date
    fecha_vencimiento: date | None
    fecha_pago: date | None
    fecha_autorizacion_sri: datetime | None
    numero_autorizacion: str | None
    tipo_credito: dict | None
    sustento: dict | None
    bodega: dict | None
    forma_pago: dict | None
    notas: str | None
    terminos: str | None
    porcentaje: str
    totales: TotalesOut
    descuento: str
    items: list[ItemOut]
    retenciones: list[RetencionOut]
    cuotas: list[CuotaOut]
    movimientos: list[MovimientoOut]
    pagos_aplicados: list[dict]
    anulacion: AnulacionOut | None
    auditoria: AuditoriaOut
    procesado: dict
    inventario_ingresado_en: datetime | None
    banderas: BanderasOut

    @classmethod
    def de(cls, d: DetalleCompra) -> "DetalleCompraOut":
        r, n = d.registro, d.nombres
        bodegas = n.bodegas
        usuarios = n.usuarios
        retenciones = []
        for ret in r.retenciones:
            tipo, codigo, nombre = n.tipos_retencion.get(ret.tipo_retencion_id, (None, None, None))
            retenciones.append(RetencionOut(
                id=ret.id,
                tipo_retencion_id=ret.tipo_retencion_id,
                tipo=tipo,
                codigo_sri=codigo,
                nombre=nombre,
                base_imponible=_dec(ret.base_imponible),
                porcentaje=_dec(ret.porcentaje),
                valor_retenido=_dec(ret.valor_retenido),
            ))
        anulacion = None
        if r.estado == "ANULADA":
            anulacion = AnulacionOut(
                motivo=r.motivo_anulacion or "",
                usuario=usuarios.get(r.anulado_por) if r.anulado_por else None,
                fecha=r.anulado_en,
            )
        return cls(
            id=r.id,
            numero_documento=r.numero_documento,
            estado=r.estado,
            proveedor={"id": r.proveedor_id, "nombre": n.proveedor_nombre, "identificacion": n.proveedor_identificacion},
            fecha_emision=r.fecha_emision,
            fecha_vencimiento=r.fecha_vencimiento,
            fecha_pago=r.fecha_pago,
            fecha_autorizacion_sri=r.fecha_autorizacion_sri,
            numero_autorizacion=r.numero_autorizacion,
            tipo_credito={"id": r.tipo_credito_id, "nombre": n.tipo_credito_nombre} if r.tipo_credito_id else None,
            sustento={"id": r.sustento_tributario_id, "codigo": n.sustento_codigo, "descripcion": n.sustento_descripcion}
            if r.sustento_tributario_id else None,
            bodega={"id": r.bodega_id, "nombre": bodegas.get(r.bodega_id)} if r.bodega_id else None,
            forma_pago={"id": r.forma_pago_id, "nombre": n.forma_pago_nombre} if r.forma_pago_id else None,
            notas=r.notas,
            terminos=r.terminos,
            porcentaje=d.porcentaje,
            totales=_totales(r),
            descuento=_dec(r.descuento),
            items=[ItemOut.de(i, bodegas, d.devueltas) for i in r.items],
            retenciones=retenciones,
            cuotas=[
                CuotaOut(id=c.id, numero_cuota=c.numero_cuota, fecha_emision=c.fecha_emision,
                         fecha_vencimiento=c.fecha_vencimiento, monto=_dec(c.monto), retencion=_dec(c.retencion),
                         pagado=_dec(c.pagado),
                         saldo=_dec(c.saldo), estado=c.estado)
                for c in d.cuotas
            ],
            movimientos=[
                MovimientoOut(id=m.id, codigo=m.codigo, tipo=m.tipo, bodega_id=m.bodega_id,
                              bodega_nombre=m.bodega_nombre, descripcion=m.descripcion, es_reverso=m.es_reverso,
                              motivo=m.motivo, lineas=[{"producto": p, "cantidad": _dec(c)} for p, c in m.lineas])
                for m in d.movimientos
            ],
            pagos_aplicados=[
                {
                    "cuota_id": p.cuota_id,
                    "pago_id": p.pago_id,
                    "referencia": p.referencia,
                    "numero": p.numero,
                    "numero_cuota": p.numero_cuota,
                    "fecha": p.fecha,
                    "monto": _dec(p.monto),
                    "estado": p.estado,
                }
                for p in d.pagos_aplicados
            ],
            anulacion=anulacion,
            auditoria=AuditoriaOut(
                creado_por=usuarios.get(r.creado_por) if r.creado_por else None,
                creado_en=r.creado_en,
                actualizado_por=usuarios.get(r.actualizado_por) if r.actualizado_por else None,
                actualizado_en=r.actualizado_en,
                eliminado_por=usuarios.get(r.eliminado_por) if r.eliminado_por else None,
                eliminado_en=r.eliminado_en,
            ),
            procesado={"en": r.procesado_en, "por": usuarios.get(r.procesado_por) if r.procesado_por else None},
            inventario_ingresado_en=r.inventario_ingresado_en,
            banderas=BanderasOut(
                puede_editar=d.puede_editar,
                puede_procesar=d.puede_procesar,
                puede_ingresar_stock=d.puede_ingresar_stock,
                puede_anular=d.puede_anular,
                puede_eliminar=d.puede_eliminar,
            ),
        )


class VistaPreviaOut(BaseModel):
    lineas: list[ItemOut]
    totales: TotalesOut
    retenciones: list[RetencionOut]
    cronograma: list[dict]

    @classmethod
    def de(cls, v: VistaPrevia) -> "VistaPreviaOut":
        return cls(
            lineas=[ItemOut.de(i, {}) for i in v.registro.items],
            totales=_totales(v.registro),
            retenciones=[
                RetencionOut(id=None, tipo_retencion_id=r.tipo_retencion_id, tipo=r.tipo, codigo_sri=None, nombre=None,
                             base_imponible=_dec(r.base_imponible), porcentaje=_dec(r.porcentaje),
                             valor_retenido=_dec(r.valor_retenido))
                for r in v.retenciones
            ],
            cronograma=[
                {"numero_cuota": c.numero, "fecha_vencimiento": c.fecha_vencimiento, "monto": _dec(c.monto),
                 "retencion": _dec(r), "saldo": _dec(c.monto - r)}
                for c, r in zip(v.cronograma, v.retencion_cuotas)
            ],
        )


class FilaCompraOut(BaseModel):
    id: int
    numero_documento: str
    proveedor_id: int
    proveedor_nombre: str
    proveedor_identificacion: str
    fecha_emision: date
    fecha_autorizacion_sri: datetime | None
    tipo_compra_codigo: str | None
    tipo_compra_descripcion: str | None
    tipo_credito_nombre: str | None
    subtotal: str
    imponible: str
    imponible_0: str
    porcentaje: str
    iva: str
    total: str
    pagado: str
    retencion: str
    saldo: str
    estado: str

    @classmethod
    def de(cls, r: ResumenCompra) -> "FilaCompraOut":
        c = r.registro
        return cls(
            id=r.id,
            numero_documento=c.numero_documento,
            proveedor_id=c.proveedor_id,
            proveedor_nombre=r.proveedor_nombre,
            proveedor_identificacion=r.proveedor_identificacion,
            fecha_emision=c.fecha_emision,
            fecha_autorizacion_sri=c.fecha_autorizacion_sri,
            tipo_compra_codigo=r.sustento_codigo,
            tipo_compra_descripcion=r.sustento_descripcion,
            tipo_credito_nombre=r.tipo_credito_nombre,
            subtotal=_dec(c.subtotal_15 + c.subtotal_5 + c.subtotal_0 + c.subtotal_objeto + c.subtotal_exento),
            imponible=_dec(c.subtotal_15 + c.subtotal_5),
            imponible_0=_dec(c.subtotal_0),
            porcentaje=r.porcentaje,
            iva=_dec(c.iva_15 + c.iva_5),
            total=_dec(c.total),
            pagado=_dec(r.pagado),
            retencion=_dec(r.retencion),
            saldo=_dec(r.saldo),
            estado=c.estado,
        )


class TotalesListadoOut(BaseModel):
    subtotal: str
    imponible: str
    imponible_0: str
    iva: str
    total: str
    pagado: str
    retencion: str
    saldo: str

    @classmethod
    def de(cls, t: TotalesCompras) -> "TotalesListadoOut":
        return cls(
            subtotal=_dec(t.subtotal), imponible=_dec(t.imponible), imponible_0=_dec(t.imponible_0),
            iva=_dec(t.iva), total=_dec(t.total), pagado=_dec(t.pagado), retencion=_dec(t.retencion),
            saldo=_dec(t.saldo),
        )


class ListaComprasOut(BaseModel):
    data: list[FilaCompraOut]
    total: int
    page: int
    size: int
    pages: int
    totales: TotalesListadoOut


class FilaAuditoriaOut(BaseModel):
    id: int
    numero_documento: str
    estado: str
    creado_por: str | None
    creado_en: datetime | None
    actualizado_por: str | None
    actualizado_en: datetime | None
    eliminado_por: str | None
    eliminado_en: datetime | None


class ListaAuditoriaOut(BaseModel):
    data: list[FilaAuditoriaOut]
    total: int
    page: int
    size: int
    pages: int


class CatalogoItemOut(BaseModel):
    tipo: str
    id: int
    codigo: str | None
    nombre: str
    tipo_impuesto: str
    aplica_inventario: bool
    precio_compra: str | None


class TipoRetencionProveedorOut(BaseModel):
    id: int
    tipo: str
    codigo_sri: str
    porcentaje: str
    nombre: str

    @classmethod
    def de(cls, t: TipoRetencionProveedor) -> "TipoRetencionProveedorOut":
        return cls(id=t.id, tipo=t.tipo, codigo_sri=t.codigo_sri, porcentaje=_dec(t.porcentaje), nombre=t.nombre)


class DefaultsProveedorOut(BaseModel):
    es_agente_retencion: bool
    direccion: str | None
    tipos_retencion: list[TipoRetencionProveedorOut]

    @classmethod
    def de(cls, d: DefaultsProveedor) -> "DefaultsProveedorOut":
        return cls(
            es_agente_retencion=d.es_agente_retencion,
            direccion=d.direccion,
            tipos_retencion=[TipoRetencionProveedorOut.de(t) for t in d.tipos_retencion],
        )
