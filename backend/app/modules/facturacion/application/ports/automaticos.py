"""Puertos de los pasos automáticos de una factura autorizada: salida de inventario y cuentas por cobrar.

Describen capacidades. Los adaptadores (infrastructure/automaticos_adapter.py) usan inventario.public y
cuentas_por_cobrar.public. Todas las operaciones solo hacen flush: el caso de uso confirma la transacción.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Protocol

from app.modules.facturacion.application.dto import CuotaFactura, MovimientoFactura
from app.modules.facturacion.domain.entities import Factura


class InventarioFacturaPort(Protocol):
    async def tiene_salida(self, tenant, factura_id: int) -> bool: ...

    async def registrar_salida(self, tenant, factura: Factura, bodega_id: int, lineas: Sequence[object]) -> None: ...

    async def revertir_salida(self, tenant, factura: Factura, motivo: str) -> None: ...

    async def movimientos(self, tenant, factura_id: int) -> list[MovimientoFactura]: ...


class CuentasPorCobrarFacturaPort(Protocol):
    async def generar(
        self,
        tenant,
        factura: Factura,
        *,
        cuotas: int,
        periodicidad: str,
        fecha_base: date,
    ) -> None: ...

    async def anular(self, tenant, factura_id: int) -> int: ...

    async def tiene_cobros(self, tenant, factura_id: int) -> bool: ...

    async def cuotas(self, tenant, factura_id: int) -> list[CuotaFactura]: ...

    async def cobros(self, tenant, factura_id: int) -> list[dict]: ...

