from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.inventario.domain.entities import TipoImpuesto
from app.shared.infrastructure.persistencia.auditoria import AuditoriaMixin


class CompraModel(AuditoriaMixin, Base):
    __tablename__ = "compras"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"), nullable=False)
    punto_emision_id: Mapped[int] = mapped_column(ForeignKey("puntos_emision.id"), nullable=False)
    numero_documento: Mapped[str] = mapped_column(String(20), nullable=False)
    proveedor_id: Mapped[int] = mapped_column(ForeignKey("proveedores.id"), nullable=False)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    tipo_credito_id: Mapped[int | None] = mapped_column(ForeignKey("tipos_credito.id"), nullable=True)
    sustento_tributario_id: Mapped[int | None] = mapped_column(ForeignKey("sustentos_tributarios.id"), nullable=True)
    bodega_id: Mapped[int | None] = mapped_column(ForeignKey("bodegas.id"), nullable=True)
    forma_pago_id: Mapped[int | None] = mapped_column(ForeignKey("formas_pago.id"), nullable=True)
    numero_autorizacion: Mapped[str | None] = mapped_column(String(60), nullable=True)
    fecha_autorizacion_sri: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fecha_emision: Mapped[date] = mapped_column(Date, nullable=False)
    fecha_vencimiento: Mapped[date | None] = mapped_column(Date, nullable=True)
    fecha_pago: Mapped[date | None] = mapped_column(Date, nullable=True)
    subtotal_15: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    subtotal_5: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    subtotal_0: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    subtotal_objeto: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    subtotal_exento: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    iva_15: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    iva_5: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    ice: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    irbpnr: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    descuento: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    estado: Mapped[str] = mapped_column(
        Enum("BORRADOR", "PROCESADA", "ANULADA", name="estado_documento_compra", native_enum=True, create_type=False),
        nullable=False,
        default="BORRADOR",
    )
    notas: Mapped[str | None] = mapped_column(Text, nullable=True)
    terminos: Mapped[str | None] = mapped_column(Text, nullable=True)
    inventario_ingresado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    procesado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    procesado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    motivo_anulacion: Mapped[str | None] = mapped_column(String(255), nullable=True)
    anulado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    anulado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)

    items: Mapped[list["CompraItemModel"]] = relationship(
        back_populates="compra", cascade="all, delete-orphan", order_by="CompraItemModel.id"
    )
    retenciones: Mapped[list["CompraRetencionModel"]] = relationship(
        back_populates="compra", cascade="all, delete-orphan", order_by="CompraRetencionModel.id"
    )


class CompraItemModel(Base):
    __tablename__ = "compras_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    compra_id: Mapped[int] = mapped_column(ForeignKey("compras.id", ondelete="CASCADE"), nullable=False)
    producto_id: Mapped[int | None] = mapped_column(ForeignKey("productos.id"), nullable=True)
    servicio_id: Mapped[int | None] = mapped_column(ForeignKey("servicios.id"), nullable=True)
    bodega_id: Mapped[int | None] = mapped_column(ForeignKey("bodegas.id"), nullable=True)
    codigo: Mapped[str | None] = mapped_column(String(50), nullable=True)
    descripcion: Mapped[str] = mapped_column(String(500), nullable=False)
    cantidad: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    descuento_porcentaje: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0"))
    tipo_impuesto: Mapped[TipoImpuesto] = mapped_column(
        Enum(TipoImpuesto, name="tipo_impuesto", native_enum=True, create_type=False, values_callable=lambda e: [i.value for i in e]),
        nullable=False,
    )
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    iva_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    ice_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    irbpnr_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    movimiento_inventario_id: Mapped[int | None] = mapped_column(ForeignKey("movimientos_inventario.id"), nullable=True)
    inventario_ingresado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    compra: Mapped[CompraModel] = relationship(back_populates="items")


class CompraRetencionModel(Base):
    __tablename__ = "compras_retenciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    compra_id: Mapped[int] = mapped_column(ForeignKey("compras.id", ondelete="CASCADE"), nullable=False)
    tipo_retencion_id: Mapped[int] = mapped_column(ForeignKey("tipos_retencion.id"), nullable=False)
    base_imponible: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    porcentaje: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    valor_retenido: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    compra: Mapped[CompraModel] = relationship(back_populates="retenciones")
