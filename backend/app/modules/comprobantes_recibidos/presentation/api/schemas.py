"""Esquemas HTTP de comprobantes recibidos (contrato de la spec: JSON en snake_case, importes como string decimal)."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.modules.comprobantes_recibidos.application.dto import FilaHomologacion, HomologacionCmd, ProductoNuevo
from app.modules.inventario.domain.entities import TipoImpuesto

EstadoComprobante = Literal["PENDIENTE", "PROCESADO", "HOMOLOGADO", "REGISTRADO"]
TipoPersonaIn = Literal["PERSONA_NATURAL", "PERSONA_JURIDICA"]
ModoHomologacion = Literal["producto_nuevo", "producto_existente", "servicio"]
TipoImpuestoIn = Literal["0", "5", "15", "no_objeto", "exento_iva"]


def _importe(valor: Decimal | None, decimales: int = 2) -> str | None:
    if valor is None:
        return None
    return f"{Decimal(valor):.{decimales}f}"


# ---------- salidas ----------


class ComprobanteListaItem(BaseModel):
    id: int
    numero_documento: str
    tipo_compra: str | None = None
    fecha_emision: date
    ruc_emisor: str
    razon_social_emisor: str
    proveedor_id: int | None
    es_proveedor: bool
    identificacion_receptor: str
    numero_autorizacion: str
    importe_total: str
    homologados: int
    total_items: int
    estado: EstadoComprobante
    compra_id: int | None
    tiene_xml: bool


class ListaComprobantesOut(BaseModel):
    items: list[ComprobanteListaItem]
    total: int
    page: int
    size: int


class DetalleAdicional(BaseModel):
    nombre: str
    valor: str


class ComprobanteItemOut(BaseModel):
    id: int
    numero_linea: int | None
    codigo_principal: str | None
    codigo_auxiliar: str | None
    descripcion: str
    cantidad: str
    precio_unitario: str
    descuento: str
    precio_sin_impuesto: str
    tarifa_iva: str
    impuesto: str
    codigo_impuesto: str | None
    codigo_porcentaje: str | None
    detalles_adicionales: list[DetalleAdicional]
    homologado: bool
    producto_id: int | None
    producto_nombre: str | None
    producto_codigo: str | None
    servicio_id: int | None
    servicio_nombre: str | None
    servicio_codigo: str | None


class ComprobanteDetalleOut(ComprobanteListaItem):
    direccion_establecimiento: str | None
    valor_sin_impuestos: str
    impuestos: str
    creado_por_nombre: str | None
    items: list[ComprobanteItemOut]


class ResultadoCargaOut(BaseModel):
    referencia: str
    estado: Literal["CREADO", "OMITIDO", "ERROR"]
    motivo: str | None
    id: int | None


class ResultadosCargaOut(BaseModel):
    resultados: list[ResultadoCargaOut]


class LineaJobOut(BaseModel):
    id: int
    clave_acceso: str
    estado: str
    motivo: str | None
    tipo_comprobante: str | None


class JobImportacionOut(BaseModel):
    id: int
    nombre_archivo: str
    estado: Literal["PENDIENTE", "EN_CURSO", "COMPLETADO"]
    total: int
    procesados: int
    cargados: int
    omitidos: int
    errores: int
    creado_en: datetime
    finalizado_en: datetime | None
    lineas_error: list[LineaJobOut]


class IdOut(BaseModel):
    id: int


class EmisorNoRegistradoOut(BaseModel):
    identificacion: str
    tipo_identificacion: Literal["RUC", "CEDULA", "PASAPORTE"]
    razon_social: str
    direccion: str | None
    cantidad_comprobantes: int


class ResultadoRegistroOut(BaseModel):
    clave: str
    ok: bool
    motivo: str | None


class RegistroProveedoresOut(BaseModel):
    resultados: list[ResultadoRegistroOut]


class ResultadoEnvioOut(BaseModel):
    id: int
    ok: bool
    motivo: str | None


class EnviarComprasOut(BaseModel):
    resultados: list[ResultadoEnvioOut]


class EventoOut(BaseModel):
    id: int
    comprobante_id: int | None
    numero_autorizacion: str | None
    accion: str
    usuario_nombre: str | None
    creado_en: datetime
    valores_anteriores: dict[str, Any] | None
    valores_nuevos: dict[str, Any] | None


class EventosOut(BaseModel):
    items: list[EventoOut]
    total: int
    page: int
    size: int


class ActualizadosOut(BaseModel):
    actualizados: int


# ---------- entradas ----------


class ClaveAccesoIn(BaseModel):
    claves_acceso: list[str] = Field(min_length=1, max_length=50)


class ProveedorRegistroIn(BaseModel):
    identificacion: str = Field(min_length=10, max_length=13)
    tipo_persona: TipoPersonaIn
    nombres: str = Field(min_length=2, max_length=255)
    razon_social: str | None = Field(default=None, max_length=255)
    direccion: str | None = Field(default=None, max_length=500)
    telefono: str | None = Field(default=None, max_length=20)
    correo: str | None = Field(default=None, max_length=255)
    grupo_proveedor_id: int | None = None
    activo: bool = True


class RegistroProveedoresIn(BaseModel):
    proveedores: list[ProveedorRegistroIn] = Field(min_length=1, max_length=200)


class EnviarComprasIn(BaseModel):
    comprobante_ids: list[int] = Field(min_length=1, max_length=200)


class ProductoNuevoIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=20)
    nombre: str = Field(min_length=1, max_length=255)
    descripcion: str | None = Field(default=None, max_length=2000)
    codigo_barras: str | None = Field(default=None, max_length=50)
    categoria_id: int | None = None
    unidad_medida: str = Field(default="UN", max_length=20)
    precio_venta: Decimal = Field(default=Decimal("0"), ge=0, decimal_places=2)
    tipo_impuesto: TipoImpuestoIn | None = None
    aplica_iva: bool | None = None
    activo: bool = True

    def a_dominio(self) -> ProductoNuevo:
        return ProductoNuevo(
            codigo=self.codigo.strip(),
            nombre=self.nombre.strip(),
            categoria_id=self.categoria_id,
            descripcion=self.descripcion,
            codigo_barras=self.codigo_barras,
            unidad_medida=self.unidad_medida or "UN",
            precio_venta=self.precio_venta,
            tipo_impuesto=TipoImpuesto(self.tipo_impuesto) if self.tipo_impuesto is not None else None,
            aplica_iva=self.aplica_iva,
            activo=self.activo,
        )


class HomologacionIn(BaseModel):
    modo: ModoHomologacion
    producto: ProductoNuevoIn | None = None
    producto_id: int | None = None
    servicio_id: int | None = None

    def a_comando(self) -> HomologacionCmd:
        return HomologacionCmd(
            modo=self.modo,
            producto=self.producto.a_dominio() if self.producto is not None else None,
            producto_id=self.producto_id,
            servicio_id=self.servicio_id,
        )


class HomologacionLoteItemIn(HomologacionIn):
    comprobante_id: int
    item_id: int


class HomologacionLoteIn(BaseModel):
    items: list[HomologacionLoteItemIn] = Field(min_length=1, max_length=500)

    def a_filas(self) -> list[FilaHomologacion]:
        return [FilaHomologacion(i.comprobante_id, i.item_id, i.a_comando()) for i in self.items]


# ---------- conversión de entidades a salida ----------


def lista_item(fila) -> ComprobanteListaItem:
    c = fila.comprobante
    return ComprobanteListaItem(
        id=c.id,
        numero_documento=c.numero_documento,
        tipo_compra=None,
        fecha_emision=c.fecha_emision,
        ruc_emisor=c.ruc_emisor,
        razon_social_emisor=c.razon_social_emisor,
        proveedor_id=fila.proveedor_id,
        es_proveedor=fila.proveedor_id is not None,
        identificacion_receptor=c.identificacion_receptor,
        numero_autorizacion=c.numero_autorizacion,
        importe_total=_importe(c.importe_total),
        homologados=fila.homologados,
        total_items=fila.total_items,
        estado=c.estado,
        compra_id=c.compra_id,
        tiene_xml=fila.tiene_xml,
    )


def item_out(item, producto_nombre, producto_codigo, servicio_nombre, servicio_codigo) -> ComprobanteItemOut:
    return ComprobanteItemOut(
        id=item.id,
        numero_linea=item.numero_linea,
        codigo_principal=item.codigo_principal,
        codigo_auxiliar=item.codigo_auxiliar,
        descripcion=item.descripcion,
        cantidad=f"{item.cantidad:.6f}",
        precio_unitario=f"{item.precio_unitario:.6f}",
        descuento=_importe(item.descuento),
        precio_sin_impuesto=_importe(item.precio_sin_impuesto),
        tarifa_iva=_importe(item.tarifa_iva),
        impuesto=_importe(item.impuesto),
        codigo_impuesto=item.codigo_impuesto,
        codigo_porcentaje=item.codigo_porcentaje,
        detalles_adicionales=[DetalleAdicional(nombre=d["nombre"], valor=d["valor"]) for d in (item.detalles_adicionales or [])],
        homologado=item.producto_id is not None or item.servicio_id is not None,
        producto_id=item.producto_id,
        producto_nombre=producto_nombre,
        producto_codigo=producto_codigo,
        servicio_id=item.servicio_id,
        servicio_nombre=servicio_nombre,
        servicio_codigo=servicio_codigo,
    )


def detalle_out(detalle) -> ComprobanteDetalleOut:
    base = lista_item(detalle.fila)
    c = detalle.fila.comprobante
    return ComprobanteDetalleOut(
        **base.model_dump(),
        direccion_establecimiento=c.direccion_establecimiento,
        valor_sin_impuestos=_importe(c.valor_sin_impuestos),
        impuestos=_importe(c.impuestos),
        creado_por_nombre=detalle.creado_por_nombre,
        items=[item_out(i, pn, pc, sn, sc) for i, pn, pc, sn, sc in detalle.items],
    )


def job_out(job, lineas_error) -> JobImportacionOut:
    procesados = job.cargados + job.omitidos + job.errores
    return JobImportacionOut(
        id=job.id,
        nombre_archivo=job.nombre_archivo,
        estado=job.estado,
        total=job.total_lineas,
        procesados=procesados,
        cargados=job.cargados,
        omitidos=job.omitidos,
        errores=job.errores,
        creado_en=job.creado_en,
        finalizado_en=job.finalizado_en,
        lineas_error=[
            LineaJobOut(id=l.id, clave_acceso=l.clave_acceso, estado=l.estado, motivo=l.motivo, tipo_comprobante=l.tipo_comprobante)
            for l in lineas_error
        ],
    )


def evento_out(evento, usuario_nombre) -> EventoOut:
    return EventoOut(
        id=evento.id,
        comprobante_id=evento.comprobante_id,
        numero_autorizacion=evento.numero_autorizacion,
        accion=evento.accion,
        usuario_nombre=usuario_nombre,
        creado_en=evento.creado_en,
        valores_anteriores=evento.valores_anteriores,
        valores_nuevos=evento.valores_nuevos,
    )
