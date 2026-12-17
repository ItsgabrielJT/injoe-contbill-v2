"""Modelos SQLAlchemy de cuentas por pagar y lecturas de solo lectura de otras tablas.

- Tablas propias (ORM): cuentas_por_pagar y cuentas_por_pagar_cambios (migración 0012).
- Tablas de otros módulos (compras, proveedores, usuarios, empresas, tipos_credito): objetos `table()` sin
  metadata propia. Solo se leen; no se crean ni se alteran aquí. Así no se duplican modelos de otros módulos.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, Integer, LargeBinary, Numeric, String, column, func, table
from sqlalchemy.dialects.postgresql import ENUM
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

# Tipo creado por la migración 0012: se referencia sin crearlo para que las comparaciones y los INSERT
# envíen el tipo correcto (un varchar no se asigna a una columna estado_cuota).
ESTADO_CUOTA = ENUM("PENDIENTE", "PARCIAL", "PAGADA", "ANULADA", name="estado_cuota", create_type=False)


class CuentaPorPagarModel(Base):
    __tablename__ = "cuentas_por_pagar"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    empresa_id: Mapped[int] = mapped_column(Integer, nullable=False)
    punto_emision_id: Mapped[int] = mapped_column(Integer, nullable=False)
    proveedor_id: Mapped[int] = mapped_column(Integer, nullable=False)
    compra_id: Mapped[int | None] = mapped_column(Integer)
    nota_venta_compra_id: Mapped[int | None] = mapped_column(Integer)
    numero_cuota: Mapped[int] = mapped_column(Integer, nullable=False)
    fecha_emision: Mapped[date] = mapped_column(Date, nullable=False)
    fecha_vencimiento: Mapped[date] = mapped_column(Date, nullable=False)
    monto: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    retencion: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    saldo: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    estado: Mapped[str] = mapped_column(ESTADO_CUOTA, nullable=False, default="PENDIENTE")
    moneda: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    creado_por: Mapped[int | None] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    actualizado_por: Mapped[int | None] = mapped_column(Integer)
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    eliminado_por: Mapped[int | None] = mapped_column(Integer)
    eliminado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CuentaPorPagarCambioModel(Base):
    __tablename__ = "cuentas_por_pagar_cambios"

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


compras_ref = table(
    "compras",
    column("id", Integer),
    column("empresa_id", Integer),
    column("punto_emision_id", Integer),
    column("numero_documento", String),
    column("proveedor_id", Integer),
    column("tipo_credito_id", Integer),
    column("fecha_emision", Date),
    column("fecha_vencimiento", Date),
    column("total", Numeric(14, 2)),
    column("estado", String),
    column("eliminado_en", DateTime(timezone=True)),
)

notas_venta_compra_ref = table(
    "notas_venta_compra",
    column("id", Integer),
    column("empresa_id", Integer),
    column("punto_emision_id", Integer),
    column("numero_nota", String),
    column("proveedor_id", Integer),
    column("tipo_credito_id", Integer),
    column("fecha_emision", Date),
    column("fecha_vencimiento", Date),
    column("total", Numeric(14, 2)),
    column("estado", String),
    column("eliminado_en", DateTime(timezone=True)),
)

proveedores_ref = table(
    "proveedores",
    column("id", Integer),
    column("empresa_id", Integer),
    column("nombres", String),
    column("razon_social", String),
    column("identificacion", String),
    column("telefono", String),
    column("correo", String),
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
    column("direccion", String),
    column("logo", LargeBinary),
)

tipos_credito_ref = table(
    "tipos_credito",
    column("id", Integer),
    column("nombre", String),
    column("periodicidad", String),
)
