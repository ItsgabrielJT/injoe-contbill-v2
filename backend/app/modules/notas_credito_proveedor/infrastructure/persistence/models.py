from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.inventario.domain.entities import TipoImpuesto
from app.shared.infrastructure.persistencia.auditoria import AuditoriaMixin


class NotaCreditoProveedorModel(AuditoriaMixin, Base):
    __tablename__ = "notas_credito_proveedor"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(ForeignKey("empresas.id"), nullable=False)
    punto_emision_id: Mapped[int] = mapped_column(ForeignKey("puntos_emision.id"), nullable=False)
    numero: Mapped[str] = mapped_column(String(20), nullable=False)
    compra_id: Mapped[int] = mapped_column(ForeignKey("compras.id"), nullable=False)
    proveedor_id: Mapped[int] = mapped_column(ForeignKey("proveedores.id"), nullable=False)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)
    motivo_codigo: Mapped[str | None] = mapped_column(String(10), nullable=True)
    motivo: Mapped[str | None] = mapped_column(String(255), nullable=True)
    observacion: Mapped[str | None] = mapped_column(Text, nullable=True)
    numero_autorizacion: Mapped[str | None] = mapped_column(String(60), nullable=True)
    clave_acceso: Mapped[str | None] = mapped_column(String(60), nullable=True)
    fecha_emision: Mapped[date] = mapped_column(Date, nullable=False)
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
    inventario_egresado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    aplicado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    procesado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    procesado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)
    motivo_anulacion: Mapped[str | None] = mapped_column(String(255), nullable=True)
    anulado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    anulado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)

    items: Mapped[list["NotaCreditoItemModel"]] = relationship(
        back_populates="nota", cascade="all, delete-orphan", order_by="NotaCreditoItemModel.id"
    )


class NotaCreditoItemModel(Base):
    __tablename__ = "notas_credito_proveedor_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nota_credito_id: Mapped[int] = mapped_column(
        ForeignKey("notas_credito_proveedor.id", ondelete="CASCADE"), nullable=False
    )
    compra_item_id: Mapped[int] = mapped_column(ForeignKey("compras_items.id"), nullable=False)
    producto_id: Mapped[int | None] = mapped_column(ForeignKey("productos.id"), nullable=True)
    servicio_id: Mapped[int | None] = mapped_column(ForeignKey("servicios.id"), nullable=True)
    bodega_id: Mapped[int | None] = mapped_column(ForeignKey("bodegas.id"), nullable=True)
    descripcion: Mapped[str] = mapped_column(String(500), nullable=False)
    cantidad: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    descuento_porcentaje: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("0"))
    tipo_impuesto: Mapped[TipoImpuesto] = mapped_column(
        Enum(TipoImpuesto, name="tipo_impuesto", native_enum=True, create_type=False, values_callable=lambda e: [i.value for i in e]),
        nullable=False,
    )
    subtotal: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    iva_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=Decimal("0"))
    movimiento_inventario_id: Mapped[int | None] = mapped_column(ForeignKey("movimientos_inventario.id"), nullable=True)
    inventario_egresado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    nota: Mapped[NotaCreditoProveedorModel] = relationship(back_populates="items")


class NotaCreditoCuotaModel(Base):
    """Cuotas CxP que la nota descuenta (distribución vigente)."""

    __tablename__ = "notas_credito_proveedor_cuotas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nota_credito_id: Mapped[int] = mapped_column(
        ForeignKey("notas_credito_proveedor.id", ondelete="CASCADE"), nullable=False
    )
    cuenta_por_pagar_id: Mapped[int] = mapped_column(ForeignKey("cuentas_por_pagar.id"), nullable=False)
    monto: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class NotaCreditoAplicacionModel(Base):
    __tablename__ = "notas_credito_proveedor_aplicaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nota_credito_id: Mapped[int] = mapped_column(
        ForeignKey("notas_credito_proveedor.id", ondelete="CASCADE"), nullable=False
    )
    cuenta_por_pagar_id: Mapped[int] = mapped_column(ForeignKey("cuentas_por_pagar.id"), nullable=False)
    monto: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    aplicado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    aplicado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    cancelado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelado_por: Mapped[int | None] = mapped_column(ForeignKey("usuarios.id"), nullable=True)


class NotaCreditoReasignacionModel(Base):
    __tablename__ = "notas_credito_proveedor_reasignaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    nota_credito_id: Mapped[int] = mapped_column(
        ForeignKey("notas_credito_proveedor.id", ondelete="CASCADE"), nullable=False
    )
    antes: Mapped[list] = mapped_column(JSONB, nullable=False)
    despues: Mapped[list] = mapped_column(JSONB, nullable=False)
    total_antes: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_despues: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    cambiado_por: Mapped[int] = mapped_column(ForeignKey("usuarios.id"), nullable=False)
    cambiado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
