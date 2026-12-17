from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.notas_credito_proveedor.application.dto import ItemEntrada, ItemRegistro, NotaCreditoEntrada
from app.modules.notas_credito_proveedor.application.ports.repositorios import ResumenNc, TotalesNc
from app.modules.notas_credito_proveedor.application.use_cases.notas_credito import AsignacionEntrada, DetalleNc
from app.shared.domain.dinero import redondear

MAX_LINEAS = 200


def _dec(valor: Decimal | None) -> str:
    return str(redondear(valor or Decimal("0")))


class ItemNcIn(BaseModel):
    compra_item_id: int
    cantidad: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    bodega_id: int | None = None

    def a_entrada(self) -> ItemEntrada:
        return ItemEntrada(compra_item_id=self.compra_item_id, cantidad=self.cantidad, bodega_id=self.bodega_id)


class NotaCreditoIn(BaseModel):
    """Cuerpo del formulario. Precio, descuento e impuesto salen de la compra; el backend recalcula los totales."""

    numero: str = Field(..., min_length=1, max_length=40)
    compra_id: int
    fecha_emision: date
    tipo: Literal["VALORADA", "DEVOLUCION"]
    motivo_codigo: str | None = Field(None, max_length=10)
    motivo: str | None = Field(None, max_length=255)
    observacion: str | None = Field(None, max_length=1000)
    numero_autorizacion: str | None = Field(None, max_length=60)
    clave_acceso: str | None = Field(None, max_length=60)
    items: list[ItemNcIn] = Field(..., min_length=1, max_length=MAX_LINEAS)

    def a_entrada(self) -> NotaCreditoEntrada:
        return NotaCreditoEntrada(
            numero=self.numero,
            compra_id=self.compra_id,
            fecha_emision=self.fecha_emision,
            tipo=self.tipo,
            motivo_codigo=self.motivo_codigo,
            motivo=self.motivo,
            observacion=self.observacion,
            numero_autorizacion=self.numero_autorizacion,
            clave_acceso=self.clave_acceso,
            items=[i.a_entrada() for i in self.items],
        )


class AnularIn(BaseModel):
    motivo: str = Field(..., min_length=1, max_length=255)


class AsignacionIn(BaseModel):
    cuota_id: int
    monto: Decimal = Field(..., gt=0, max_digits=14, decimal_places=2)


class ReasignarIn(BaseModel):
    asignaciones: list[AsignacionIn] = Field(..., min_length=1, max_length=200)

    def a_entrada(self) -> list[AsignacionEntrada]:
        return [AsignacionEntrada(cuota_id=a.cuota_id, monto=a.monto) for a in self.asignaciones]


# ---------- salida ----------


class TotalesOut(BaseModel):
    subtotal: str
    imponible: str
    imponible_0: str
    iva: str
    total: str


class ItemOut(BaseModel):
    id: int | None
    compra_item_id: int
    producto_id: int | None
    servicio_id: int | None
    bodega_id: int | None
    bodega_nombre: str | None
    descripcion: str
    cantidad: str
    precio_unitario: str
    descuento_porcentaje: str
    tipo_impuesto: str
    subtotal: str
    iva_amount: str
    total: str
    movimiento_inventario_id: int | None
    inventario_egresado_en: datetime | None

    @classmethod
    def de(cls, i: ItemRegistro, bodegas: dict[int, str]) -> "ItemOut":
        return cls(
            id=i.id,
            compra_item_id=i.compra_item_id,
            producto_id=i.producto_id,
            servicio_id=i.servicio_id,
            bodega_id=i.bodega_id,
            bodega_nombre=bodegas.get(i.bodega_id) if i.bodega_id else None,
            descripcion=i.descripcion,
            cantidad=_dec(i.cantidad),
            precio_unitario=_dec(i.precio_unitario),
            descuento_porcentaje=_dec(i.descuento_porcentaje),
            tipo_impuesto=i.tipo_impuesto,
            subtotal=_dec(i.subtotal),
            iva_amount=_dec(i.iva_amount),
            total=_dec(i.total),
            movimiento_inventario_id=i.movimiento_inventario_id,
            inventario_egresado_en=i.inventario_egresado_en,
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


class CuotaDescontadaOut(BaseModel):
    cuota_id: int
    numero_cuota: int
    fecha_vencimiento: date | None
    monto: str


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


class ReasignacionOut(BaseModel):
    antes: list[dict]
    despues: list[dict]
    total_antes: str
    total_despues: str
    cambiado_por: str | None
    cambiado_en: datetime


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
    puede_anular: bool
    puede_reasignar: bool
    puede_eliminar: bool


class DetalleNcOut(BaseModel):
    id: int
    numero: str
    tipo: str
    estado: str
    compra: dict
    proveedor: dict
    fecha_emision: date
    numero_autorizacion: str | None
    clave_acceso: str | None
    motivo_codigo: str | None
    motivo: str | None
    observacion: str | None
    totales: TotalesOut
    descuento: str
    items: list[ItemOut]
    cuotas: list[CuotaDescontadaOut]
    movimientos: list[MovimientoOut]
    reasignaciones: list[ReasignacionOut]
    anulacion: AnulacionOut | None
    auditoria: AuditoriaOut
    procesado: dict
    aplicado_en: datetime | None
    inventario_egresado_en: datetime | None
    banderas: BanderasOut

    @classmethod
    def de(cls, d: DetalleNc) -> "DetalleNcOut":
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
            numero=r.numero,
            tipo=r.tipo,
            estado=r.estado,
            compra={"id": r.compra_id, "numero": n.compra_numero, "fecha": n.compra_fecha},
            proveedor={"id": r.proveedor_id, "nombre": n.proveedor_nombre, "identificacion": n.proveedor_identificacion},
            fecha_emision=r.fecha_emision,
            numero_autorizacion=r.numero_autorizacion,
            clave_acceso=r.clave_acceso,
            motivo_codigo=r.motivo_codigo,
            motivo=r.motivo,
            observacion=r.observacion,
            totales=_totales(r),
            descuento=_dec(r.descuento),
            items=[ItemOut.de(i, bodegas) for i in r.items],
            cuotas=[
                CuotaDescontadaOut(
                    cuota_id=c.cuota_id, numero_cuota=c.numero_cuota,
                    fecha_vencimiento=c.fecha_vencimiento, monto=_dec(c.monto),
                )
                for c in d.cuotas
            ],
            movimientos=[
                MovimientoOut(id=m.id, codigo=m.codigo, tipo=m.tipo, bodega_id=m.bodega_id,
                              bodega_nombre=m.bodega_nombre, descripcion=m.descripcion, es_reverso=m.es_reverso,
                              motivo=m.motivo, lineas=[{"producto": p, "cantidad": _dec(c)} for p, c in m.lineas])
                for m in d.movimientos
            ],
            reasignaciones=[
                ReasignacionOut(antes=x.antes, despues=x.despues, total_antes=_dec(x.total_antes),
                                total_despues=_dec(x.total_despues), cambiado_por=x.cambiado_por,
                                cambiado_en=x.cambiado_en)
                for x in d.reasignaciones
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
            aplicado_en=r.aplicado_en,
            inventario_egresado_en=r.inventario_egresado_en,
            banderas=BanderasOut(
                puede_editar=d.puede_editar,
                puede_procesar=d.puede_procesar,
                puede_anular=d.puede_anular,
                puede_reasignar=d.puede_reasignar,
                puede_eliminar=d.puede_eliminar,
            ),
        )


class FilaNcOut(BaseModel):
    id: int
    numero: str
    compra_id: int
    compra_numero: str | None
    proveedor_id: int
    proveedor_nombre: str
    proveedor_identificacion: str
    fecha_emision: date
    numero_autorizacion: str | None
    tipo: str
    motivo: str | None
    subtotal: str
    iva: str
    total: str
    aplicado: str
    por_aplicar: str
    estado: str

    @classmethod
    def de(cls, r: ResumenNc) -> "FilaNcOut":
        c = r.registro
        return cls(
            id=r.id,
            numero=c.numero,
            compra_id=c.compra_id,
            compra_numero=r.compra_numero,
            proveedor_id=c.proveedor_id,
            proveedor_nombre=r.proveedor_nombre,
            proveedor_identificacion=r.proveedor_identificacion,
            fecha_emision=c.fecha_emision,
            numero_autorizacion=c.numero_autorizacion,
            tipo=c.tipo,
            motivo=c.motivo,
            subtotal=_dec(c.subtotal_15 + c.subtotal_5 + c.subtotal_0 + c.subtotal_objeto + c.subtotal_exento),
            iva=_dec(c.iva_15 + c.iva_5),
            total=_dec(c.total),
            aplicado=_dec(r.aplicado),
            por_aplicar=_dec(r.por_aplicar),
            estado=c.estado,
        )


class TotalesListadoOut(BaseModel):
    subtotal: str
    imponible: str
    imponible_0: str
    iva: str
    total: str
    aplicado: str
    por_aplicar: str

    @classmethod
    def de(cls, t: TotalesNc) -> "TotalesListadoOut":
        return cls(
            subtotal=_dec(t.subtotal), imponible=_dec(t.imponible), imponible_0=_dec(t.imponible_0),
            iva=_dec(t.iva), total=_dec(t.total), aplicado=_dec(t.aplicado), por_aplicar=_dec(t.por_aplicar),
        )


class ListaNcOut(BaseModel):
    data: list[FilaNcOut]
    total: int
    page: int
    size: int
    pages: int
    totales: TotalesListadoOut


class FilaAuditoriaOut(BaseModel):
    id: int
    numero: str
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
