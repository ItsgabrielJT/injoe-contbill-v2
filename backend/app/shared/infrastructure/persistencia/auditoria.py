"""Mixin SQLAlchemy de auditoría: creado, actualizado y eliminado (borrado lógico).

Los valores los asigna la aplicación desde el contexto autenticado y el reloj; nunca desde el cuerpo de la petición.
Las columnas *_por apuntan a usuarios.id.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, declared_attr, mapped_column


class AuditoriaMixin:
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    eliminado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    @declared_attr
    def creado_por(cls) -> Mapped[int | None]:
        return mapped_column(ForeignKey("usuarios.id"), nullable=True)

    @declared_attr
    def actualizado_por(cls) -> Mapped[int | None]:
        return mapped_column(ForeignKey("usuarios.id"), nullable=True)

    @declared_attr
    def eliminado_por(cls) -> Mapped[int | None]:
        return mapped_column(ForeignKey("usuarios.id"), nullable=True)
