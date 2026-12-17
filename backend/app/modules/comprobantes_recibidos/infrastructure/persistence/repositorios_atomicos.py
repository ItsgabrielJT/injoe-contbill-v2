"""Repositorios de inventario y proveedores que solo hacen flush: el caso de uso que los llama no confirma nada.

Los casos de uso de inventario y de proveedores confirman por su cuenta. La homologación y el envío a Compras
necesitan que el alta de producto o proveedor se revierta si falla el resto de la operación (todo o nada).
El mapeo de columnas es el del repositorio original; solo cambia el commit por flush.
"""

from __future__ import annotations

from app.modules.inventario.domain.entities import Producto
from app.modules.inventario.infrastructure.persistence.models import ProductoModel
from app.modules.inventario.infrastructure.persistence.repositories import SqlAlchemyProductoRepository
from app.modules.proveedores.domain.entities import Proveedor
from app.modules.proveedores.infrastructure.persistence.repositories import SqlAlchemyProveedorRepository


class ProductoRepositorioAtomico(SqlAlchemyProductoRepository):
    async def guardar(self, producto: Producto) -> Producto:
        # B4: solo altas. Este repositorio lo usa únicamente la creación de producto desde un ítem.
        if producto.id is not None:
            raise RuntimeError("ProductoRepositorioAtomico solo admite altas")
        modelo = ProductoModel(empresa_id=producto.empresa_id, punto_emision_id=producto.punto_emision_id)
        self.session.add(modelo)
        modelo.codigo = producto.codigo
        modelo.codigo_barras = producto.codigo_barras
        modelo.nombre = producto.nombre
        modelo.descripcion = producto.descripcion
        modelo.categoria_id = producto.categoria_id
        modelo.precio_venta = producto.precio_venta
        modelo.aplica_iva = producto.aplica_iva
        modelo.aplica_inventario = producto.aplica_inventario
        modelo.tipo_impuesto = producto.tipo_impuesto
        modelo.stock_minimo = producto.stock_minimo
        modelo.stock_maximo = producto.stock_maximo
        modelo.unidad_medida = producto.unidad_medida
        modelo.peso = producto.peso
        modelo.activo = producto.activo
        await self.session.flush()
        await self.session.refresh(modelo, attribute_names=["id", "creado_en", "actualizado_en"])
        return await self.obtener_por_id(modelo.id, producto.empresa_id, producto.punto_emision_id)  # type: ignore[return-value]


class ProveedorRepositorioAtomico(SqlAlchemyProveedorRepository):
    """Igual que el repositorio de proveedores, pero guardar() solo hace flush por defecto."""

    async def guardar(self, proveedor: Proveedor, *, confirmar: bool = False) -> Proveedor:
        return await super().guardar(proveedor, confirmar=confirmar)
