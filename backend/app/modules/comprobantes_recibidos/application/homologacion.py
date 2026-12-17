"""Homologación de ítems con producto o servicio (HU-05, HU-06, HU-12): individual, deshacer y lote todo o nada.

- Producto nuevo: se crea con el caso de uso de inventario de injoe, en la misma transacción (flush, sin commit).
- Memoria de códigos (HU-07, regla 5): upsert en codigos_producto_proveedor; deshacer NO la borra.
- Precio (HU-12, regla 4): solo productos, con proveedor registrado y precio unitario > 0. Deshacer no borra el precio.
- Estado derivado tras cada cambio; REGISTRADO no admite cambios (409).
- Lote: se aplican todas las filas en una transacción; si una falla, se revierte todo y el error trae la fila.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.comprobantes_recibidos.application.dto import (
    MODO_PRODUCTO_EXISTENTE,
    MODO_PRODUCTO_NUEVO,
    MODO_SERVICIO,
    FilaHomologacion,
    HomologacionCmd,
    ProductoNuevo,
)
from app.modules.comprobantes_recibidos.domain import reglas
from app.modules.comprobantes_recibidos.domain.exceptions import (
    ComprobanteNoEncontrado,
    ComprobanteRecibidoError,
    ComprobanteRegistrado,
    HomologacionInvalida,
    ItemNoEncontrado,
)
from app.modules.comprobantes_recibidos.infrastructure.persistence.models import (
    ACCIONES_EVENTO,
    ComprobanteRecibidoEventoModel,
    ComprobanteRecibidoItemModel,
    ComprobanteRecibidoModel,
)
from app.modules.comprobantes_recibidos.infrastructure.persistence.repositorio import RepositorioComprobantes
from app.modules.comprobantes_recibidos.infrastructure.persistence.repositorios_atomicos import ProductoRepositorioAtomico
from app.modules.compras.application.dto import ContextoTenant
from app.modules.compras.infrastructure.persistence.importacion_repository import ImportacionRepository
from app.modules.inventario.application.dto import ContextoTenant as ContextoInventario
from app.modules.inventario.application.dto import CrearProductoCommand
from app.modules.inventario.application.use_cases.productos import CrearProductoUseCase
from app.modules.inventario.infrastructure.persistence.repositories import (
    SqlAlchemyBodegaRepository,
    SqlAlchemyCategoriaRepository,
    SqlAlchemyMovimientoRepository,
)
from app.shared.domain.exceptions import ErrorDeDominio
from app.shared.infrastructure.reloj import ahora as ahora_ecuador

_DOS = Decimal("0.01")


def _precio_compra(precio_unitario: Decimal) -> Decimal:
    return precio_unitario.quantize(_DOS, rounding=ROUND_HALF_UP)


class CasoHomologacion:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = RepositorioComprobantes(session)
        self.importacion = ImportacionRepository(session)

    # ---------- casos públicos ----------

    async def homologar(self, tenant: ContextoTenant, comprobante_id: int, item_id: int, cmd: HomologacionCmd) -> None:
        comprobante = await self._comprobante(tenant, comprobante_id)
        item = await self._item(comprobante, item_id)
        await self._aplicar(tenant, comprobante, item, cmd)
        await self.session.commit()

    async def deshacer(self, tenant: ContextoTenant, comprobante_id: int, item_id: int) -> None:
        comprobante = await self._comprobante(tenant, comprobante_id)
        if comprobante.estado == reglas.ESTADO_REGISTRADO:
            raise ComprobanteRegistrado()
        item = await self._item(comprobante, item_id)
        anteriores = {"producto_id": item.producto_id, "servicio_id": item.servicio_id}
        item.producto_id = None
        item.servicio_id = None
        await self._recalcular(comprobante)
        self._evento(tenant, comprobante, "DESHACER_HOMOLOGACION", anteriores, {"producto_id": None, "servicio_id": None})
        await self.session.commit()

    async def lote(self, tenant: ContextoTenant, filas: list[FilaHomologacion]) -> int:
        """Todo o nada: si una fila falla, ninguna se guarda y el error lleva el índice de la fila (campo fila)."""
        for indice, fila in enumerate(filas):
            try:
                comprobante = await self._comprobante(tenant, fila.comprobante_id)
                item = await self._item(comprobante, fila.item_id)
                await self._aplicar(tenant, comprobante, item, fila.cmd)
            except ComprobanteRecibidoError as exc:
                await self.session.rollback()
                exc.fila = indice
                raise
            except ErrorDeDominio as exc:
                await self.session.rollback()
                raise ComprobanteRecibidoError(exc.mensaje, fila=indice) from exc
            except Exception:
                await self.session.rollback()
                raise
        await self.session.commit()
        return len(filas)

    # ---------- núcleo (sin commit) ----------

    async def _aplicar(self, tenant: ContextoTenant, comprobante: ComprobanteRecibidoModel,
                       item: ComprobanteRecibidoItemModel, cmd: HomologacionCmd) -> None:
        if comprobante.estado == reglas.ESTADO_REGISTRADO:
            raise ComprobanteRegistrado()
        anteriores = {"producto_id": item.producto_id, "servicio_id": item.servicio_id}
        producto_id, servicio_id = await self._resolver(tenant, comprobante, item, cmd)
        item.producto_id = producto_id
        item.servicio_id = servicio_id

        proveedor_id = await self.repo.proveedor_id(
            comprobante.empresa_id, comprobante.punto_emision_id, comprobante.ruc_emisor
        )
        tenant_comprobante = ContextoTenant(
            empresa_id=comprobante.empresa_id,
            punto_emision_id=comprobante.punto_emision_id,
            usuario_id=tenant.usuario_id,
        )
        if proveedor_id is not None and item.codigo_principal:
            await self.importacion.guardar_homologacion(
                tenant_comprobante, proveedor_id, item.codigo_principal, producto_id, servicio_id
            )
        if producto_id is not None and proveedor_id is not None and item.precio_unitario > 0:
            await self.repo.upsert_precio_compra(
                proveedor_id, producto_id, _precio_compra(item.precio_unitario), ahora_ecuador()
            )

        await self._recalcular(comprobante)
        self._evento(tenant, comprobante, "HOMOLOGAR", anteriores, {"producto_id": producto_id, "servicio_id": servicio_id})

    async def _resolver(self, tenant: ContextoTenant, comprobante: ComprobanteRecibidoModel,
                        item: ComprobanteRecibidoItemModel, cmd: HomologacionCmd) -> tuple[int | None, int | None]:
        if cmd.modo == MODO_PRODUCTO_NUEVO:
            if cmd.producto is None:
                raise HomologacionInvalida("Faltan los datos del producto")
            return await self._crear_producto(tenant, item, cmd.producto), None
        if cmd.modo == MODO_PRODUCTO_EXISTENTE:
            if cmd.producto_id is None:
                raise HomologacionInvalida("Falta el producto a enlazar")
            producto = await self.repo.producto_activo(tenant.empresa_id, tenant.punto_emision_id, cmd.producto_id)
            if producto is None:
                raise HomologacionInvalida("El producto no existe o está inactivo")
            return producto, None
        if cmd.modo == MODO_SERVICIO:
            if cmd.servicio_id is None:
                raise HomologacionInvalida("Falta el servicio a enlazar")
            servicio = await self.repo.servicio_activo(tenant.empresa_id, tenant.punto_emision_id, cmd.servicio_id)
            if servicio is None:
                raise HomologacionInvalida("El servicio no existe o está inactivo")
            return None, servicio
        raise HomologacionInvalida("Modo de homologación no válido")

    async def _crear_producto(self, tenant: ContextoTenant, item: ComprobanteRecibidoItemModel, producto: ProductoNuevo) -> int:
        if producto.categoria_id is None:
            raise HomologacionInvalida("La categoría es obligatoria")
        if producto.precio_venta <= 0:
            raise HomologacionInvalida("El precio de venta debe ser mayor a 0")
        tipo_impuesto = producto.tipo_impuesto or reglas.tipo_iva_del_item(item.codigo_porcentaje, item.tarifa_iva)
        if tipo_impuesto is None:
            raise HomologacionInvalida("Falta el tipo de IVA del producto")
        aplica_iva = producto.aplica_iva if producto.aplica_iva is not None else item.tarifa_iva > 0
        caso = CrearProductoUseCase(
            ProductoRepositorioAtomico(self.session),
            SqlAlchemyCategoriaRepository(self.session),
            SqlAlchemyBodegaRepository(self.session),
            SqlAlchemyMovimientoRepository(self.session),
        )
        creado = await caso.execute(
            CrearProductoCommand(
                codigo=producto.codigo,
                nombre=producto.nombre,
                categoria_id=producto.categoria_id,
                precio_venta=producto.precio_venta,
                tipo_impuesto=tipo_impuesto,
                codigo_barras=producto.codigo_barras,
                descripcion=producto.descripcion,
                aplica_iva=aplica_iva,
                unidad_medida=producto.unidad_medida,
                activo=producto.activo,
            ),
            ContextoInventario(empresa_id=tenant.empresa_id, punto_emision_id=tenant.punto_emision_id, usuario_id=tenant.usuario_id),
        )
        return creado.id

    async def _recalcular(self, comprobante: ComprobanteRecibidoModel) -> None:
        items = await self.repo.items(comprobante.id)
        homologados = sum(1 for i in items if reglas.esta_homologado(i.producto_id, i.servicio_id))
        comprobante.estado = reglas.derivar_estado(len(items), homologados)
        comprobante.actualizado_en = ahora_ecuador()

    async def _comprobante(self, tenant: ContextoTenant, comprobante_id: int) -> ComprobanteRecibidoModel:
        comprobante = await self.repo.obtener(tenant.empresa_id, tenant.punto_emision_id, comprobante_id, bloquear=True)
        if comprobante is None:
            raise ComprobanteNoEncontrado()
        return comprobante

    async def _item(self, comprobante: ComprobanteRecibidoModel, item_id: int) -> ComprobanteRecibidoItemModel:
        item = await self.repo.item(comprobante.id, item_id)
        if item is None:
            raise ItemNoEncontrado()
        return item

    def _evento(self, tenant: ContextoTenant, comprobante: ComprobanteRecibidoModel, accion: str,
                 anteriores: dict, nuevos: dict) -> None:
        assert accion in ACCIONES_EVENTO, accion
        self.repo.agregar(
            ComprobanteRecibidoEventoModel(
                empresa_id=tenant.empresa_id,
                punto_emision_id=tenant.punto_emision_id,
                comprobante_id=comprobante.id,
                numero_autorizacion=comprobante.numero_autorizacion,
                accion=accion,
                valores_anteriores=anteriores,
                valores_nuevos=nuevos,
                usuario_id=tenant.usuario_id,
            )
        )
