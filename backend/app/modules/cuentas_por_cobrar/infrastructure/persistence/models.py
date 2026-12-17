"""Modelos SQLAlchemy de cuentas por cobrar y lecturas de solo lectura de otras tablas.

- Tablas propias (ORM): cuentas_por_cobrar y cuentas_por_cobrar_cambios (migración 0015).
- Tablas de otros módulos (facturas, clientes, tipos_credito, usuarios, empresas): objetos `table()` sin
  metadata propia. Solo se leen (y la factura solo se bloquea); no se crean ni se alteran aquí.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Integer, LargeBinary, Numeric, String, column, func, table
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

# Tipo creado por la migración 0012 (compartido con cuentas_por_pagar): se referencia sin crearlo.
ESTADO_CUOTA = ENUM("PENDIENTE", "PARCIAL", "PAGADA", "ANULADA", name="estado_cuota", create_type=False)


class CuentaPorCobrarModel(Base):
    __tablename__ = "cuentas_por_cobrar"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(Integer, nullable=False)
    punto_emision_id: Mapped[int] = mapped_column(Integer, nullable=False)
    cliente_id: Mapped[int] = mapped_column(Integer, nullable=False)
    factura_id: Mapped[int] = mapped_column(Integer, nullable=False)
    numero_recibo: Mapped[str | None] = mapped_column(String(40))
    numero_cuota: Mapped[int] = mapped_column(Integer, nullable=False)
    fecha_emision: Mapped[date] = mapped_column(Date, nullable=False)
    fecha_vencimiento: Mapped[date] = mapped_column(Date, nullable=False)
    monto: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    saldo: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    estado: Mapped[str] = mapped_column(ESTADO_CUOTA, nullable=False, default="PENDIENTE")
    moneda: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    creado_por: Mapped[int | None] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    actualizado_por: Mapped[int | None] = mapped_column(Integer)
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    eliminado_por: Mapped[int | None] = mapped_column(Integer)
    eliminado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CuentaPorCobrarCambioModel(Base):
    __tablename__ = "cuentas_por_cobrar_cambios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(Integer, nullable=False)
    punto_emision_id: Mapped[int] = mapped_column(Integer, nullable=False)
    cuenta_id: Mapped[int] = mapped_column(Integer, nullable=False)
    tipo_documento: Mapped[str] = mapped_column(String(20), nullable=False)
    documento_id: Mapped[int] = mapped_column(Integer, nullable=False)
    numero_cuota: Mapped[int] = mapped_column(Integer, nullable=False)
    campo: Mapped[str] = mapped_column(String(40), nullable=False)
    valor_anterior: Mapped[str | None] = mapped_column(String(255))
    valor_nuevo: Mapped[str | None] = mapped_column(String(255))
    cambiado_por: Mapped[int] = mapped_column(Integer, nullable=False)
    cambiado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


facturas_ref = table(
    "facturas",
    column("id", Integer),
    column("empresa_id", Integer),
    column("punto_emision_id", Integer),
    column("numero", String),
    column("cliente_id", Integer),
    column("tipo_credito_id", Integer),
    column("estado", String),
    column("fecha_emision", Date),
    column("fecha_vencimiento", Date),
    column("fecha_pago", Date),
    column("total", Numeric(14, 2)),
    column("cuentas_cobrar_generadas_en", DateTime(timezone=True)),
    column("error_cuentas_cobrar", String),
)

clientes_ref = table(
    "clientes",
    column("id", Integer),
    column("empresa_id", Integer),
    column("nombres", String),
    column("razon_social", String),
    column("identificacion", String),
    column("telefono_fiscal", String),
    column("correo_fiscal", String),
)

usuarios_ref = table(
    "usuarios",
    column("id", Integer),
    column("nombre_completo", String),
)

empresas_ref = table(
    "empresas",
    column("id", Integer),
    column("nombre", String),
    column("ruc", String),
    column("logo", LargeBinary),
)

tipos_credito_ref = table(
    "tipos_credito",
    column("id", Integer),
    column("nombre", String),
    column("periodicidad", String),
)
