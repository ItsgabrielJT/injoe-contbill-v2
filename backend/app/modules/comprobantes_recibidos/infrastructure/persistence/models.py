"""Modelos de comprobantes recibidos. Sin DDL: las tablas las crea la migración 0020 (backend/sql/0020_comprobantes_recibidos.sql)."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ComprobanteRecibidoModel(Base):
    __tablename__ = "comprobantes_recibidos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"), nullable=False)
    punto_emision_id: Mapped[int] = mapped_column(ForeignKey("puntos_emision.id"), nullable=False)
    tipo_comprobante: Mapped[str] = mapped_column(String(50), nullable=False)
    numero_documento: Mapped[str] = mapped_column(String(20), nullable=False)
    fecha_emision: Mapped[date] = mapped_column(Date, nullable=False)
    fecha_autorizacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    numero_autorizacion: Mapped[str] = mapped_column(String(64), nullable=False)
    tipo_emision: Mapped[str | None] = mapped_column(String(50), nullable=True)
    documento_modificado_tipo: Mapped[str | None] = mapped_column(String(50), nullable=True)
    documento_modificado_numero: Mapped[str | None] = mapped_column(String(50), nullable=True)
    numero_interno: Mapped[str | None] = mapped_column(String(50), nullable=True)
    codigo_sustento_omision: Mapped[str | None] = mapped_column(String(50), nullable=True)
    ruc_emisor: Mapped[str] = mapped_column(String(13), nullable=False)
    razon_social_emisor: Mapped[str] = mapped_column(String(255), nullable=False)
    direccion_establecimiento: Mapped[str | None] = mapped_column(String(500), nullable=True)
    identificacion_receptor: Mapped[str] = mapped_column(String(13), nullable=False)
    valor_sin_impuestos: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0"))
    impuestos: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0"))
    importe_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0"))
    estado: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDIENTE")
    xml_contenido: Mapped[str | None] = mapped_column(Text, nullable=True)
    compra_id: Mapped[int | None] = mapped_column(ForeignKey("compras.id"), nullable=True)
    import_job_id: Mapped[int | None] = mapped_column(
        ForeignKey("comprobantes_recibidos_import_jobs.id"), nullable=True
    )
    creado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    actualizado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    items: Mapped[list["ComprobanteRecibidoItemModel"]] = relationship(
        back_populates="comprobante", cascade="all, delete-orphan", order_by="ComprobanteRecibidoItemModel.id"
    )


class ComprobanteRecibidoItemModel(Base):
    __tablename__ = "comprobantes_recibidos_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    comprobante_id: Mapped[int] = mapped_column(
        ForeignKey("comprobantes_recibidos.id", ondelete="CASCADE"), nullable=False
    )
    numero_linea: Mapped[int | None] = mapped_column(Integer, nullable=True)
    codigo_principal: Mapped[str | None] = mapped_column(String(50), nullable=True)
    codigo_auxiliar: Mapped[str | None] = mapped_column(String(50), nullable=True)
    descripcion: Mapped[str] = mapped_column(String(500), nullable=False)
    cantidad: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    descuento: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    precio_sin_impuesto: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    tarifa_iva: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0"))
    impuesto: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    codigo_impuesto: Mapped[str | None] = mapped_column(String(10), nullable=True)
    codigo_porcentaje: Mapped[str | None] = mapped_column(String(4), nullable=True)
    detalles_adicionales: Mapped[list | None] = mapped_column(JSON, nullable=True)
    producto_id: Mapped[int | None] = mapped_column(ForeignKey("productos.id"), nullable=True)
    servicio_id: Mapped[int | None] = mapped_column(ForeignKey("servicios.id"), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    comprobante: Mapped[ComprobanteRecibidoModel] = relationship(back_populates="items")


class ComprobanteRecibidoImportJobModel(Base):
    __tablename__ = "comprobantes_recibidos_import_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"), nullable=False)
    punto_emision_id: Mapped[int] = mapped_column(ForeignKey("puntos_emision.id"), nullable=False)
    nombre_archivo: Mapped[str] = mapped_column(String(255), nullable=False)
    estado: Mapped[str] = mapped_column(String(20), nullable=False)
    total_lineas: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    cargados: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    omitidos: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    errores: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    creado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    finalizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    lineas: Mapped[list["ComprobanteRecibidoImportJobLineaModel"]] = relationship(
        back_populates="job", cascade="all, delete-orphan", order_by="ComprobanteRecibidoImportJobLineaModel.id"
    )


class ComprobanteRecibidoImportJobLineaModel(Base):
    __tablename__ = "comprobantes_recibidos_import_job_lineas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    job_id: Mapped[int] = mapped_column(
        ForeignKey("comprobantes_recibidos_import_jobs.id", ondelete="CASCADE"), nullable=False
    )
    clave_acceso: Mapped[str] = mapped_column(String(49), nullable=False)
    tipo_comprobante: Mapped[str | None] = mapped_column(String(50), nullable=True)
    estado: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDIENTE")
    motivo: Mapped[str | None] = mapped_column(String(500), nullable=True)
    comprobante_id: Mapped[int | None] = mapped_column(
        ForeignKey("comprobantes_recibidos.id", ondelete="SET NULL"), nullable=True
    )
    en_proceso_desde: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    job: Mapped[ComprobanteRecibidoImportJobModel] = relationship(back_populates="lineas")


class ComprobanteRecibidoEventoModel(Base):
    __tablename__ = "comprobantes_recibidos_eventos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"), nullable=False)
    comprobante_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    punto_emision_id: Mapped[int] = mapped_column(ForeignKey("puntos_emision.id"), nullable=False)
    numero_autorizacion: Mapped[str | None] = mapped_column(String(64), nullable=True)
    accion: Mapped[str] = mapped_column(String(30), nullable=False)
    valores_anteriores: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    valores_nuevos: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


ACCIONES_EVENTO = (
    "CARGAR",
    "HOMOLOGAR",
    "DESHACER_HOMOLOGACION",
    "REGISTRAR_PROVEEDOR",
    "ELIMINAR",
    "ENVIAR_COMPRAS",
    "RECONSULTAR_XML",
)
