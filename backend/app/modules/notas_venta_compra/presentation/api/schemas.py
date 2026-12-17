from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.notas_venta_compra.application.dto import ItemEntrada, ItemRegistro, NotaEntrada, NotaRegistro
from app.modules.notas_venta_compra.application.ports.repositorios import ResumenNota, TotalesNotas
from app.modules.notas_venta_compra.application.use_cases.notas import (
    DetalleNota,
    DetallesEntrada,
    ProcesarEntrada,
    VistaPrevia,
)
from app.shared.domain.dinero import redondear

TipoImpuestoIn = Literal["0", "5", "15", "no_objeto", "exento_iva"]
MAX_LINEAS = 200


def _dec(valor: Decimal | None) -> str:
    return str(redondear(valor or Decimal("0")))


class ItemNotaIn(BaseModel):
    producto_id: int | None = None
    servicio_id: int | None = None
    bodega_id: int | None = None
    codigo: str | None = Field(None, max_length=50)
    descripcion: str | None = Field(None, max_length=500)
    cantidad: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    precio_unitario: Decimal = Field(..., ge=0, max_digits=14, decimal_places=2)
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


class NotaIn(BaseModel):
    """Cuerpo del formulario. No admite totales: el backend los recalcula."""

    numero_nota: str = Field(..., min_length=1, max_length=40)
    proveedor_id: int
    fecha_emision: date
    fecha_vencimiento: date | None = None
    fecha_pago: date | None = None
    tipo_credito_id: int | None = None
    bodega_id: int | None = None
    forma_pago_id: int | None = None
    numero_autorizacion: str | None = Field(None, max_length=60)
    fecha_autorizacion_sri: datetime | None = None
    notas: str | None = Field(None, max_length=1000)
    items: list[ItemNotaIn] = Field(..., min_length=1, max_length=MAX_LINEAS)

    def a_entrada(self) -> NotaEntrada:
        return NotaEntrada(
            numero_nota=self.numero_nota,
            proveedor_id=self.proveedor_id,
            fecha_emision=self.fecha_emision,
            fecha_vencimiento=self.fecha_vencimiento,
            fecha_pago=self.fecha_pago,
            tipo_credito_id=self.tipo_credito_id,
            bodega_id=self.bodega_id,
            forma_pago_id=self.forma_pago_id,
            numero_autorizacion=self.numero_autorizacion,
            fecha_autorizacion_sri=self.fecha_autorizacion_sri,
            notas=self.notas,
            items=[item.a_entrada() for item in self.items],
        )


class ProcesarIn(BaseModel):
    numero_autorizacion: str | None = Field(None, max_length=60)
    fecha_autorizacion_sri: datetime | None = None
    fecha_vencimiento: date | None = None
    fecha_pago: date | None = None

    def a_entrada(self) -> ProcesarEntrada:
        return ProcesarEntrada(
            numero_autorizacion=self.numero_autorizacion,
            fecha_autorizacion_sri=self.fecha_autorizacion_sri,
            fecha_vencimiento=self.fecha_vencimiento,
            fecha_pago=self.fecha_pago,
        )


class DetallesIn(BaseModel):
    notas: str | None = Field(None, max_length=1000)
    numero_autorizacion: str | None = Field(None, max_length=60)
    fecha_autorizacion_sri: datetime | None = None

    def a_entrada(self) -> DetallesEntrada:
        return DetallesEntrada(
            notas=self.notas,
            numero_autorizacion=self.numero_autorizacion,
            fecha_autorizacion_sri=self.fecha_autorizacion_sri,
        )


class AnularIn(BaseModel):
    motivo: str = Field(..., min_length=1, max_length=255)


class LineaIngresoIn(BaseModel):
    item_id: int
    bodega_id: int


class IngresarStockIn(BaseModel):
    lineas: list[LineaIngresoIn] = Field(..., min_length=1, max_length=MAX_LINEAS)


class VistaPreviaIn(NotaIn):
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

    @classmethod
    def de(cls, i: ItemRegistro, bodegas: dict[int, str]) -> "ItemOut":
        return cls(
            id=i.id,
            producto_id=i.producto_id,
            servicio_id=i.servicio_id,
            bodega_id=i.bodega_id,
            bodega_nombre=bodegas.get(i.bodega_id) if i.bodega_id else None,
            codigo=i.codigo,
            descripcion=i.descripcion,
            cantidad=_dec(i.cantidad),
            precio_unitario=_dec(i.precio_unitario),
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


class CuotaOut(BaseModel):
    id: int
    numero_cuota: int
    fecha_emision: date
    fecha_vencimiento: date
    monto: str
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


class DetalleNotaOut(BaseModel):
    id: int
    numero_nota: str
    estado: str
    proveedor: dict
    fecha_emision: date
    fecha_vencimiento: date | None
    fecha_pago: date | None
    fecha_autorizacion_sri: datetime | None
    numero_autorizacion: str | None
    tipo_credito: dict | None
    bodega: dict | None
    forma_pago: dict | None
    notas: str | None
    porcentaje: str
    totales: TotalesOut
    descuento: str
    items: list[ItemOut]
    cuotas: list[CuotaOut]
    movimientos: list[MovimientoOut]
    pagos_aplicados: list[dict]
    anulacion: AnulacionOut | None
    auditoria: AuditoriaOut
    procesado: dict
    inventario_ingresado_en: datetime | None
    banderas: BanderasOut

    @classmethod
    def de(cls, d: DetalleNota) -> "DetalleNotaOut":
        r, n = d.registro, d.nombres
        bodegas = n.bodegas
        usuarios = n.usuarios
        anulacion = None
        if r.estado == "ANULADA":
            anulacion = AnulacionOut(
                motivo=r.motivo_anulacion or "",
                usuario=usuarios.get(r.anulado_por) if r.anulado_por else None,
                fecha=r.anulado_en,
            )
        return cls(
            id=r.id,
            numero_nota=r.numero_nota,
            estado=r.estado,
            proveedor={"id": r.proveedor_id, "nombre": n.proveedor_nombre, "identificacion": n.proveedor_identificacion},
            fecha_emision=r.fecha_emision,
            fecha_vencimiento=r.fecha_vencimiento,
            fecha_pago=r.fecha_pago,
            fecha_autorizacion_sri=r.fecha_autorizacion_sri,
            numero_autorizacion=r.numero_autorizacion,
            tipo_credito={"id": r.tipo_credito_id, "nombre": n.tipo_credito_nombre} if r.tipo_credito_id else None,
            bodega={"id": r.bodega_id, "nombre": bodegas.get(r.bodega_id)} if r.bodega_id else None,
            forma_pago={"id": r.forma_pago_id, "nombre": n.forma_pago_nombre} if r.forma_pago_id else None,
            notas=r.notas,
            porcentaje=d.porcentaje,
            totales=_totales(r),
            descuento=_dec(r.descuento),
            items=[ItemOut.de(i, bodegas) for i in r.items],
            cuotas=[
                CuotaOut(id=c.id, numero_cuota=c.numero_cuota, fecha_emision=c.fecha_emision,
                         fecha_vencimiento=c.fecha_vencimiento, monto=_dec(c.monto), pagado=_dec(c.pagado),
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
    cronograma: list[dict]

    @classmethod
    def de(cls, v: VistaPrevia) -> "VistaPreviaOut":
        return cls(
            lineas=[ItemOut.de(i, {}) for i in v.registro.items],
            totales=_totales(v.registro),
            cronograma=[
                {"numero_cuota": c.numero, "fecha_vencimiento": c.fecha_vencimiento, "monto": _dec(c.monto),
                 "saldo": _dec(c.monto)}
                for c in v.cronograma
            ],
        )


class FilaNotaOut(BaseModel):
    id: int
    numero_nota: str
    proveedor_id: int
    proveedor_nombre: str
    proveedor_identificacion: str
    fecha_emision: date
    fecha_vencimiento: date | None
    numero_autorizacion: str | None
    subtotal: str
    descuento: str
    total: str
    pagado: str
    saldo: str
    estado: str
    stock: str

    @classmethod
    def de(cls, r: ResumenNota) -> "FilaNotaOut":
        c = r.registro
        return cls(
            id=r.id,
            numero_nota=c.numero_nota,
            proveedor_id=c.proveedor_id,
            proveedor_nombre=r.proveedor_nombre,
            proveedor_identificacion=r.proveedor_identificacion,
            fecha_emision=c.fecha_emision,
            fecha_vencimiento=c.fecha_vencimiento,
            numero_autorizacion=c.numero_autorizacion,
            subtotal=_dec(c.subtotal_15 + c.subtotal_5 + c.subtotal_0 + c.subtotal_objeto + c.subtotal_exento),
            descuento=_dec(c.descuento),
            total=_dec(c.total),
            pagado=_dec(r.pagado),
            saldo=_dec(r.saldo),
            estado=c.estado,
            stock=r.stock,
        )


class TotalesListadoOut(BaseModel):
    subtotal: str
    imponible: str
    imponible_0: str
    iva: str
    total: str
    pagado: str
    saldo: str
    descuento: str = "0.00"

    @classmethod
    def de(cls, t: TotalesNotas) -> "TotalesListadoOut":
        return cls(
            subtotal=_dec(t.subtotal), imponible=_dec(t.imponible), imponible_0=_dec(t.imponible_0),
            iva=_dec(t.iva), total=_dec(t.total), pagado=_dec(t.pagado), saldo=_dec(t.saldo),
            descuento=_dec(t.descuento),
        )


class ListaNotasOut(BaseModel):
    data: list[FilaNotaOut]
    total: int
    page: int
    size: int
    pages: int
    totales: TotalesListadoOut


class FilaAuditoriaOut(BaseModel):
    id: int
    numero_nota: str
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
