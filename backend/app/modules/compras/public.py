"""API pública del módulo compras para otros módulos (pagos, notas de crédito de proveedor, notas de venta en compras).

Reglas:
- Solo lectura. Nunca expone modelos SQLAlchemy ni repositorios.
- Siempre filtra por empresa_id y punto_emision_id del tenant recibido.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.compras.application.dto import ContextoTenant
from app.modules.compras.infrastructure.persistence.repositories import SqlAlchemyCompraRepository


@dataclass(frozen=True)
class ItemCompraRef:
    id: int
    producto_id: int | None
    servicio_id: int | None
    descripcion: str
    cantidad: Decimal
    precio_unitario: Decimal
    total: Decimal
    codigo: str | None
    bodega_id: int | None
    descuento_porcentaje: Decimal
    tipo_impuesto: str


@dataclass(frozen=True)
class CompraRef:
    id: int
    numero_documento: str
    proveedor_id: int
    estado: str
    fecha_emision: date
    total: Decimal
    items: tuple[ItemCompraRef, ...]


async def obtener_compra_ref(session: AsyncSession, tenant: ContextoTenant, compra_id: int) -> CompraRef | None:
    """Compra vigente del tenant (cualquier estado, incluida ANULADA) o None si no existe."""
    registro = await SqlAlchemyCompraRepository(session).obtener(compra_id, tenant)
    if registro is None:
        return None
    return CompraRef(
        id=registro.id,
        numero_documento=registro.numero_documento,
        proveedor_id=registro.proveedor_id,
        estado=registro.estado,
        fecha_emision=registro.fecha_emision,
        total=registro.total,
        items=tuple(
            ItemCompraRef(
                id=i.id,
                producto_id=i.producto_id,
                servicio_id=i.servicio_id,
                descripcion=i.descripcion,
                cantidad=i.cantidad,
                precio_unitario=i.precio_unitario,
                total=i.total,
                codigo=i.codigo,
                bodega_id=i.bodega_id,
                descuento_porcentaje=i.descuento_porcentaje,
                tipo_impuesto=i.tipo_impuesto,
            )
            for i in registro.items
        ),
    )


async def numeros_compra(session: AsyncSession, tenant: ContextoTenant, compra_ids: list[int]) -> dict[int, str]:
    """{compra_id: numero_documento} de las compras pedidas del tenant. Ids ajenos o inexistentes no aparecen."""
    resultado: dict[int, str] = {}
    repo = SqlAlchemyCompraRepository(session)
    for compra_id in dict.fromkeys(compra_ids):
        registro = await repo.obtener(compra_id, tenant)
        if registro is not None:
            resultado[compra_id] = registro.numero_documento
    return resultado
