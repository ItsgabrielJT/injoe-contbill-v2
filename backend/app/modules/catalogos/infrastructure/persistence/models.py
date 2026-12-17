from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship

from app.core.database import Base


class CatalogoAuditableMixin:
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    eliminado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    @declared_attr
    def empresa_id(cls) -> Mapped[int]:
        return mapped_column(ForeignKey("empresas.id"), index=True, nullable=False)

    @declared_attr
    def punto_emision_id(cls) -> Mapped[int]:
        return mapped_column(ForeignKey("puntos_emision.id"), index=True, nullable=False)

    @declared_attr
    def creado_por(cls) -> Mapped[int | None]:
        return mapped_column(ForeignKey("usuarios.id"))

    @declared_attr
    def actualizado_por(cls) -> Mapped[int | None]:
        return mapped_column(ForeignKey("usuarios.id"))

    @declared_attr
    def eliminado_por(cls) -> Mapped[int | None]:
        return mapped_column(ForeignKey("usuarios.id"))


class TipoCreditoModel(CatalogoAuditableMixin, Base):
    __tablename__ = "tipos_credito"

    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    cuotas: Mapped[int] = mapped_column(Integer, nullable=False)
    periodicidad: Mapped[str] = mapped_column(String(10), nullable=False)
    orden: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    aplica_venta: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    aplica_compra: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class GrupoProveedorModel(CatalogoAuditableMixin, Base):
    __tablename__ = "grupos_proveedor"

    codigo: Mapped[str] = mapped_column(String(20), nullable=False)
    nombre: Mapped[str] = mapped_column(String(150), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text)


class BancoModel(CatalogoAuditableMixin, Base):
    __tablename__ = "bancos"

    nombre: Mapped[str] = mapped_column(String(150), nullable=False)


class CuentaBancariaModel(CatalogoAuditableMixin, Base):
    __tablename__ = "cuentas_bancarias"

    banco_id: Mapped[int] = mapped_column(ForeignKey("bancos.id"), nullable=False)
    numero_cuenta: Mapped[str] = mapped_column(String(50), nullable=False)
    tipo: Mapped[str] = mapped_column(String(10), nullable=False)
    saldo: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0"), nullable=False)


class TipoRetencionModel(CatalogoAuditableMixin, Base):
    __tablename__ = "tipos_retencion"

    tipo: Mapped[str] = mapped_column(String(10), nullable=False)
    codigo_sri: Mapped[str] = mapped_column(String(10), nullable=False)
    porcentaje: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    nombre: Mapped[str] = mapped_column(String(255), nullable=False)


class FormaPagoModel(CatalogoAuditableMixin, Base):
    __tablename__ = "formas_pago"

    codigo: Mapped[str] = mapped_column(String(30), nullable=False)
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text)
    forma_pago_sri_id: Mapped[int | None] = mapped_column(ForeignKey("formas_pago_sri.id"))
    aplica_venta: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    aplica_compra: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    forma_pago_sri = relationship("FormaPagoSriModel")


class SustentoTributarioModel(Base):
    __tablename__ = "sustentos_tributarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo: Mapped[str] = mapped_column(String(10), nullable=False, unique=True)
    descripcion: Mapped[str] = mapped_column(String(255), nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


# FormaPagoSriModel vive en facturación. Se importa al final (sin ciclo: facturación importa FormaPagoModel de aquí)
# para que la relación forma_pago_sri resuelva al configurar los mappers, sin importar el orden de carga.
from app.modules.facturacion.infrastructure.persistence import models as _facturacion_models  # noqa: E402, F401
