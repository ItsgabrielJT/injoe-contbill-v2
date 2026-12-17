"""Adaptador de inventario para compras: usa inventario.public (ingreso, reverso y movimientos de la compra)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.compras.application.dto import ContextoTenant
from app.modules.compras.application.ports.repositorios import MovimientoCompra
from app.modules.inventario import public as inventario
from app.modules.inventario.application.dto import ContextoTenant as ContextoInventario
from app.shared.application.trazabilidad import OrigenDocumento

ORIGEN_COMPRA = "COMPRA"


class AdaptadorInventario:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    @staticmethod
    def _tenant(tenant: ContextoTenant) -> ContextoInventario:
        return ContextoInventario(
            empresa_id=tenant.empresa_id,
            punto_emision_id=tenant.punto_emision_id,
            usuario_id=tenant.usuario_id,
        )

    async def ingresar_compra(
        self,
        tenant: ContextoTenant,
        *,
        compra_id: int,
        numero: str,
        fecha: date,
        proveedor_nombre: str | None,
        proveedor_identificacion: str | None,
        usuario_nombre: str | None,
        bodega_id: int,
        lineas: list[tuple[int, Decimal]],
    ) -> int | None:
        origen = OrigenDocumento(
            tipo=ORIGEN_COMPRA,
            id=compra_id,
            numero=numero,
            fecha=fecha,
            tercero_nombre=proveedor_nombre,
            tercero_identificacion=proveedor_identificacion,
            usuario_id=tenant.usuario_id,
            etiqueta_tercero="PROVEEDOR",
            usuario_nombre=usuario_nombre,
        )
        movimiento = await inventario.registrar_movimiento_documento(
            self.session,
            self._tenant(tenant),
            "INGRESO",
            bodega_id,
            [inventario.LineaDocumento(producto_id=p, cantidad=c) for p, c in lineas],
            origen,
        )
        return movimiento.id if movimiento is not None else None

    async def revertir_compra(
        self,
        tenant: ContextoTenant,
        *,
        compra_id: int,
        numero: str,
        fecha: date,
        proveedor_nombre: str | None,
        proveedor_identificacion: str | None,
        usuario_nombre: str | None,
        motivo: str,
    ) -> None:
        origen = OrigenDocumento(
            tipo=ORIGEN_COMPRA,
            id=compra_id,
            numero=numero,
            fecha=fecha,
            tercero_nombre=proveedor_nombre,
            tercero_identificacion=proveedor_identificacion,
            usuario_id=tenant.usuario_id,
            motivo=motivo,
            etiqueta_tercero="PROVEEDOR",
            usuario_nombre=usuario_nombre,
        )
        await inventario.revertir_movimientos_documento(
            self.session, self._tenant(tenant), ORIGEN_COMPRA, compra_id, origen
        )

    async def movimientos_compra(self, tenant: ContextoTenant, compra_id: int) -> list[MovimientoCompra]:
        filas = await inventario.listar_movimientos_documento(
            self.session, self._tenant(tenant), ORIGEN_COMPRA, compra_id
        )
        return [
            MovimientoCompra(
                id=f.movimiento.id,
                codigo=f.movimiento.codigo,
                tipo=f.movimiento.tipo.value,
                bodega_id=f.movimiento.bodega_id,
                bodega_nombre=getattr(f.movimiento, "bodega_nombre", None),
                descripcion=f.descripcion,
                es_reverso=f.movimiento.movimiento_reversado_id is not None,
                motivo=f.movimiento.motivo,
                lineas=tuple((l.producto_nombre, l.cantidad) for l in f.movimiento.lineas),
            )
            for f in filas
        ]
