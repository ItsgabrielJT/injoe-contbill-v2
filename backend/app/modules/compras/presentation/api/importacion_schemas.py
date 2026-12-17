"""Esquemas de importación de comprobantes (vista previa, confirmación) y homologaciones."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.modules.compras.application.use_cases.importacion import (
    ConfirmacionImportacion,
    LineaConfirmada,
    ProveedorNuevoDatos,
)
from app.modules.compras.domain.importacion import redondear_seis
from app.modules.compras.presentation.api.schemas import MAX_LINEAS, TipoImpuestoIn

TipoPersonaIn = Literal["PERSONA_NATURAL", "PERSONA_JURIDICA"]


# ---------- salida: vista previa ----------


class SugerenciaOut(BaseModel):
    origen: Literal["TABLA", "CODIGO"] | None
    homologacion_id: int | None
    producto_id: int | None
    servicio_id: int | None
    nombre: str | None


class LineaPrevioOut(BaseModel):
    indice: int
    codigo_principal: str | None
    descripcion: str
    cantidad: str
    precio_unitario: str
    descuento: str
    descuento_porcentaje: str
    subtotal: str
    codigo_tarifa: str | None
    tipo_impuesto: str | None
    sugerencia: SugerenciaOut


class EmisorOut(BaseModel):
    ruc: str | None
    razon_social: str | None


class ProveedorExistenteOut(BaseModel):
    id: int
    identificacion: str
    nombres: str
    activo: bool


class ProveedorNuevoSugeridoOut(BaseModel):
    identificacion: str
    nombres: str | None
    razon_social: str | None
    tipo_persona: TipoPersonaIn


class VistaPreviaImportacionOut(BaseModel):
    formato: Literal["XML", "RIDE"]
    xml_content: str | None
    clave_acceso: str | None
    numero_autorizacion: str | None
    fecha_autorizacion_sri: datetime | None
    numero_documento: str | None
    fecha_emision: date | None
    emisor: EmisorOut
    comprador_identificacion: str | None
    proveedor: ProveedorExistenteOut | None
    proveedor_nuevo: ProveedorNuevoSugeridoOut | None
    totales: dict[str, str]
    lineas: list[LineaPrevioOut]
    advertencias: list[str]


# ---------- entrada: confirmación ----------


class ProveedorNuevoIn(BaseModel):
    identificacion: str = Field(..., min_length=10, max_length=13)
    nombres: str = Field(..., min_length=2, max_length=255)
    razon_social: str | None = Field(None, max_length=255)
    tipo_persona: TipoPersonaIn = "PERSONA_JURIDICA"
    direccion: str | None = Field(None, max_length=255)
    telefono: str | None = Field(None, max_length=50)
    correo: str | None = Field(None, max_length=255)

    def a_datos(self) -> ProveedorNuevoDatos:
        return ProveedorNuevoDatos(
            identificacion=self.identificacion,
            nombres=self.nombres,
            razon_social=self.razon_social,
            tipo_persona=self.tipo_persona,
            direccion=self.direccion,
            telefono=self.telefono,
            correo=self.correo,
        )


class LineaConfirmarIn(BaseModel):
    codigo_principal: str | None = Field(None, max_length=50)
    descripcion: str = Field(..., min_length=1, max_length=500)
    # Sin límite de decimales: los valores con más de 6 se redondean a 6 (como en la vista previa).
    cantidad: Decimal = Field(..., gt=0, max_digits=30)
    precio_unitario: Decimal = Field(..., ge=0, max_digits=30)
    descuento_porcentaje: Decimal = Field(Decimal("0"), ge=0, le=100)
    tipo_impuesto: TipoImpuestoIn
    producto_id: int | None = None
    servicio_id: int | None = None
    bodega_id: int | None = None
    recordar_homologacion: bool = False

    def a_linea(self) -> LineaConfirmada:
        return LineaConfirmada(
            codigo_principal=self.codigo_principal.strip() if self.codigo_principal else None,
            descripcion=self.descripcion,
            cantidad=redondear_seis(self.cantidad),
            precio_unitario=redondear_seis(self.precio_unitario),
            descuento_porcentaje=self.descuento_porcentaje,
            tipo_impuesto=self.tipo_impuesto,
            producto_id=self.producto_id,
            servicio_id=self.servicio_id,
            bodega_id=self.bodega_id,
            recordar_homologacion=self.recordar_homologacion,
        )


class ConfirmarImportacionIn(BaseModel):
    """Vista previa editada. Si viene xml_content, el servidor vuelve a leerlo y usa su autorización."""

    xml_content: str | None = Field(None, max_length=2 * 1024 * 1024)
    clave_acceso: str | None = Field(None, min_length=49, max_length=49)
    numero_autorizacion: str | None = Field(None, max_length=60)
    fecha_autorizacion_sri: datetime | None = None
    numero_documento: str = Field(..., min_length=1, max_length=40)
    fecha_emision: date
    proveedor_id: int | None = None
    proveedor_nuevo: ProveedorNuevoIn | None = None
    bodega_id: int | None = None
    tipo_credito_id: int | None = None
    sustento_tributario_id: int | None = None
    notas: str | None = Field(None, max_length=1000)
    lineas: list[LineaConfirmarIn] = Field(..., min_length=1, max_length=MAX_LINEAS)

    def a_datos(self) -> ConfirmacionImportacion:
        return ConfirmacionImportacion(
            xml_content=self.xml_content,
            clave_acceso=self.clave_acceso,
            numero_autorizacion=self.numero_autorizacion,
            fecha_autorizacion_sri=self.fecha_autorizacion_sri,
            numero_documento=self.numero_documento,
            fecha_emision=self.fecha_emision,
            proveedor_id=self.proveedor_id,
            proveedor_nuevo=self.proveedor_nuevo.a_datos() if self.proveedor_nuevo else None,
            bodega_id=self.bodega_id,
            tipo_credito_id=self.tipo_credito_id,
            sustento_tributario_id=self.sustento_tributario_id,
            notas=self.notas,
            lineas=[linea.a_linea() for linea in self.lineas],
        )


# ---------- homologaciones ----------


class HomologacionOut(BaseModel):
    id: int
    proveedor_id: int
    codigo_proveedor: str
    producto_id: int | None
    servicio_id: int | None
    nombre: str | None
    origen: Literal["PRODUCTO", "SERVICIO"]
