"""Adaptador de compras para notas de crédito: lectura de la compra original vía compras.public."""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.compras import public as compras
from app.modules.notas_credito_proveedor.application.dto import ContextoTenant
from app.modules.notas_credito_proveedor.application.ports.repositorios import CompraNc, ItemCompraNc


class AdaptadorCompras:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def obtener(self, tenant: ContextoTenant, compra_id: int) -> CompraNc | None:
        ref = await compras.obtener_compra_ref(self.session, tenant, compra_id)
        if ref is None:
            return None
        return CompraNc(
            id=ref.id,
            numero_documento=ref.numero_documento,
            proveedor_id=ref.proveedor_id,
            estado=ref.estado,
            fecha_emision=ref.fecha_emision,
            total=ref.total,
            items=tuple(
                ItemCompraNc(
                    id=i.id,
                    producto_id=i.producto_id,
                    servicio_id=i.servicio_id,
                    codigo=i.codigo,
                    descripcion=i.descripcion,
                    cantidad=i.cantidad,
                    precio_unitario=i.precio_unitario,
                    descuento_porcentaje=i.descuento_porcentaje,
                    tipo_impuesto=i.tipo_impuesto,
                    bodega_id=i.bodega_id,
                )
                for i in ref.items
            ),
        )
