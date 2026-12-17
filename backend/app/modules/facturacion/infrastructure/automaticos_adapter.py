"""Adaptadores de los pasos automáticos de factura hacia inventario.public y cuentas_por_cobrar.public.

Solo hacen flush (los public no hacen commit): la transacción la confirma el caso de uso de facturación.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.cuentas_por_cobrar import public as cxc
from app.modules.facturacion.application.dto import CuotaFactura, MovimientoFactura
from app.modules.facturacion.domain.entities import Factura
from app.modules.inventario import public as inventario
from app.modules.inventario.application.dto import ContextoTenant as ContextoInventario
from app.modules.inventario.domain.entities import TipoMovimiento
from app.shared.application.trazabilidad import OrigenDocumento

ORIGEN_FACTURA = "FACTURA"


def _tenant_inventario(tenant) -> ContextoInventario:
    return ContextoInventario(
        empresa_id=tenant.empresa_id,
        punto_emision_id=tenant.punto_emision_id,
        usuario_id=tenant.usuario_id,
    )


def _fecha_origen(factura: Factura) -> date:
    if factura.fecha_autorizacion is not None:
        return factura.fecha_autorizacion.date()
    return factura.fecha_emision


def _origen(factura: Factura, tenant, motivo: str | None = None) -> OrigenDocumento:
    return OrigenDocumento(
        tipo=ORIGEN_FACTURA,
        id=factura.id,
        numero=factura.numero,
        fecha=_fecha_origen(factura),
        tercero_nombre=factura.cliente_nombres,
        tercero_identificacion=factura.cliente_identificacion,
        usuario_id=tenant.usuario_id,
        motivo=motivo,
        etiqueta_tercero="CLIENTE",
    )


class InventarioFacturaAdaptador:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def tiene_salida(self, tenant, factura_id: int) -> bool:
        filas = await inventario.listar_movimientos_documento(
            self._s, _tenant_inventario(tenant), ORIGEN_FACTURA, factura_id
        )
        return any(f.movimiento.tipo == TipoMovimiento.SALIDA for f in filas)

    async def registrar_salida(self, tenant, factura: Factura, bodega_id: int, lineas: Sequence[object]) -> None:
        await inventario.registrar_movimiento_documento(
            self._s,
            _tenant_inventario(tenant),
            "SALIDA",
            bodega_id,
            [inventario.LineaDocumento(producto_id=linea.producto_id, cantidad=linea.cantidad) for linea in lineas],
            _origen(factura, tenant),
        )

    async def revertir_salida(self, tenant, factura: Factura, motivo: str) -> None:
        await inventario.revertir_movimientos_documento(
            self._s, _tenant_inventario(tenant), ORIGEN_FACTURA, factura.id, _origen(factura, tenant, motivo)
        )

    async def movimientos(self, tenant, factura_id: int) -> list[MovimientoFactura]:
        filas = await inventario.listar_movimientos_documento(
            self._s, _tenant_inventario(tenant), ORIGEN_FACTURA, factura_id
        )
        resultado: list[MovimientoFactura] = []
        for fila in filas:
            m = fila.movimiento
            resultado.append(
                MovimientoFactura(
                    id=m.id,
                    codigo=m.codigo,
                    tipo=m.tipo.value,
                    bodega_id=m.bodega_id,
                    bodega_nombre=m.bodega_nombre,
                    fecha=m.origen_fecha or (m.creado_en.date() if m.creado_en else None),
                    descripcion=fila.descripcion,
                    usuario_nombre=m.usuario_nombre,
                    motivo=m.motivo,
                    movimiento_reversado_id=m.movimiento_reversado_id,
                    lineas=[(linea.producto_nombre, Decimal(linea.cantidad)) for linea in m.lineas],
                )
            )
        return resultado


class CuentasPorCobrarFacturaAdaptador:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def generar(
        self,
        tenant,
        factura: Factura,
        *,
        cuotas: int,
        periodicidad: str,
        fecha_base: date,
    ) -> None:
        await cxc.crear_cuotas(
            self._s,
            tenant,
            factura_id=factura.id,
            total=factura.total,
            fecha_emision=factura.fecha_emision,
            fecha_base=fecha_base,
            cuotas=cuotas,
            periodicidad=periodicidad,
        )

    async def anular(self, tenant, factura_id: int) -> int:
        return await cxc.anular_cuotas(self._s, tenant, factura_id)

    async def tiene_cobros(self, tenant, factura_id: int) -> bool:
        return await cxc.tiene_cobros(self._s, tenant, factura_id)

    async def cuotas(self, tenant, factura_id: int) -> list[CuotaFactura]:
        return [
            CuotaFactura(
                id=c.id,
                numero_cuota=c.numero_cuota,
                fecha_vencimiento=c.fecha_vencimiento,
                monto=c.monto,
                pagado=c.pagado,
                saldo=c.saldo,
                estado=c.estado,
            )
            for c in await cxc.listar_cuotas(self._s, tenant, factura_id)
        ]

    async def cobros(self, tenant, factura_id: int) -> list[dict]:
        return [
            {
                "cuota_id": c.cuota_id,
                "referencia": c.referencia,
                "fecha": c.fecha,
                "monto": c.monto,
                "estado": c.estado,
                "cobro_id": c.cobro_id,
                "numero": c.numero,
                "numero_cuota": c.numero_cuota,
            }
            for c in await cxc.cobros_aplicados(self._s, tenant, factura_id)
        ]
