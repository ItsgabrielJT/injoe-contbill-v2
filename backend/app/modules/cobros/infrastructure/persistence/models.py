"""Modelos SQLAlchemy de cobros a clientes (migración 0016) y lecturas de solo lectura de otros módulos."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, Date, DateTime, Integer, LargeBinary, Numeric, String, column, func, table
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class CobroModel(Base):
    __tablename__ = "cobros"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(Integer, nullable=False)
    punto_emision_id: Mapped[int] = mapped_column(Integer, nullable=False)
    numero: Mapped[int] = mapped_column(Integer, nullable=False)
    cliente_id: Mapped[int] = mapped_column(Integer, nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    descripcion: Mapped[str | None] = mapped_column(String(500))
    total: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    estado: Mapped[str] = mapped_column(String(12), nullable=False, default="PROCESADO")
    procesado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    procesado_por: Mapped[int | None] = mapped_column(Integer)
    motivo_anulacion: Mapped[str | None] = mapped_column(String(255))
    anulado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    anulado_por: Mapped[int | None] = mapped_column(Integer)
    creado_por: Mapped[int | None] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    actualizado_por: Mapped[int | None] = mapped_column(Integer)
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    eliminado_por: Mapped[int | None] = mapped_column(Integer)
    eliminado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CobroCuotaModel(Base):
    __tablename__ = "cobros_cuotas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(Integer, nullable=False)
    punto_emision_id: Mapped[int] = mapped_column(Integer, nullable=False)
    cobro_id: Mapped[int] = mapped_column(Integer, nullable=False)
    cuenta_por_cobrar_id: Mapped[int] = mapped_column(Integer, nullable=False)
    monto: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class CobroFormaModel(Base):
    __tablename__ = "cobros_formas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(Integer, nullable=False)
    punto_emision_id: Mapped[int] = mapped_column(Integer, nullable=False)
    cobro_id: Mapped[int] = mapped_column(Integer, nullable=False)
    forma_pago_id: Mapped[int] = mapped_column(Integer, nullable=False)
    cuenta_bancaria_id: Mapped[int | None] = mapped_column(Integer)
    numero_documento: Mapped[str] = mapped_column(String(60), nullable=False)
    monto: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    vigente: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


# Tablas de otros módulos: solo lectura, sin modelo propio.
clientes_ref = table(
    "clientes",
    column("id", Integer),
    column("empresa_id", Integer),
    column("punto_emision_id", Integer),
    column("nombres", String),
    column("razon_social", String),
    column("identificacion", String),
    column("correo_fiscal", String),
    column("activo", Boolean),
)
formas_pago_ref = table(
    "formas_pago",
    column("id", Integer),
    column("empresa_id", Integer),
    column("punto_emision_id", Integer),
    column("codigo", String),
    column("nombre", String),
    column("aplica_venta", Boolean),
    column("activo", Boolean),
    column("eliminado_en", DateTime(timezone=True)),
)
cuentas_bancarias_ref = table(
    "cuentas_bancarias",
    column("id", Integer),
    column("empresa_id", Integer),
    column("punto_emision_id", Integer),
    column("banco_id", Integer),
    column("numero_cuenta", String),
    column("activo", Boolean),
    column("eliminado_en", DateTime(timezone=True)),
)
bancos_ref = table("bancos", column("id", Integer), column("nombre", String))
puntos_emision_ref = table("puntos_emision", column("id", Integer), column("empresa_id", Integer))
usuarios_ref = table("usuarios", column("id", Integer), column("nombre_completo", String))
empresas_ref = table(
    "empresas",
    column("id", Integer),
    column("nombre", String),
    column("ruc", String),
    column("direccion", String),
    column("logo", LargeBinary),
)
