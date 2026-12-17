"""Adaptador de inventario para notas de crédito: SALIDA POR DEVOLUCIÓN y su reverso, vía inventario.public."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inventario import public as inventario
from app.modules.inventario.application.dto import ContextoTenant as ContextoInventario
from app.modules.notas_credito_proveedor.application.dto import ContextoTenant
from app.modules.notas_credito_proveedor.application.ports.repositorios import MovimientoNc
from app.shared.application.trazabilidad import OrigenDocumento

ORIGEN_NOTA_CREDITO = "NOTA_CREDITO_PROVEEDOR"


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

    async def registrar_salida(
        self,
        tenant: ContextoTenant,
        *,
        nc_id: int,
        numero: str,
        fecha: date,
        proveedor_nombre: str | None,
        proveedor_identificacion: str | None,
        usuario_nombre: str | None,
        bodega_id: int,
        lineas: list[tuple[int, Decimal]],
    ) -> int | None:
        origen = OrigenDocumento(
            tipo=ORIGEN_NOTA_CREDITO,
            id=nc_id,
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
            "SALIDA",
            bodega_id,
            [inventario.LineaDocumento(producto_id=p, cantidad=c) for p, c in lineas],
            origen,
        )
        return movimiento.id if movimiento is not None else None

    async def revertir(
        self,
        tenant: ContextoTenant,
        *,
        nc_id: int,
        numero: str,
        fecha: date,
        proveedor_nombre: str | None,
        proveedor_identificacion: str | None,
        usuario_nombre: str | None,
        motivo: str,
    ) -> None:
        origen = OrigenDocumento(
            tipo=ORIGEN_NOTA_CREDITO,
            id=nc_id,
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
            self.session, self._tenant(tenant), ORIGEN_NOTA_CREDITO, nc_id, origen
        )

    async def movimientos(self, tenant: ContextoTenant, nc_id: int) -> list[MovimientoNc]:
        filas = await inventario.listar_movimientos_documento(
            self.session, self._tenant(tenant), ORIGEN_NOTA_CREDITO, nc_id
        )
        return [
            MovimientoNc(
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
