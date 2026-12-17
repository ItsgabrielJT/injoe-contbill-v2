"""Acción GENERAR CUENTAS ANTERIORES: crea una cuota por el total de cada factura AUTORIZADA sin cuentas por cobrar.

Vista previa (cantidad y total) y ejecución. Idempotente: las facturas que ya tienen cuotas no se consideran.
Las cuotas nacen PENDIENTES, con fecha base fecha_pago o fecha_emision.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from decimal import Decimal

from app.modules.cuentas_por_cobrar.application.dto import ContextoTenant
from app.modules.cuentas_por_cobrar.application.ports.repositorios import (
    CuentasPorCobrarRepositorio,
    UnidadDeTrabajo,
)
from app.modules.cuentas_por_cobrar.application.use_cases.cuotas import crear_cuotas_factura
from app.modules.cuentas_por_cobrar.application.views import ResultadoAnteriores, VistaPreviaAnteriores
from app.shared.domain.cuotas import MENSUAL
from app.shared.domain.dinero import CERO, redondear


class VistaPreviaCuentasAnteriores:
    def __init__(self, repo: CuentasPorCobrarRepositorio) -> None:
        self._repo = repo

    async def execute(self, tenant: ContextoTenant, cliente_id: int | None) -> VistaPreviaAnteriores:
        facturas = await self._repo.facturas_sin_cuentas(tenant, cliente_id)
        total = sum((redondear(f["total"]) for f in facturas), CERO)
        return VistaPreviaAnteriores(cantidad=len(facturas), total=total)


class GenerarCuentasAnteriores:
    def __init__(
        self,
        repo: CuentasPorCobrarRepositorio,
        uow: UnidadDeTrabajo,
        ahora: Callable[[], datetime],
    ) -> None:
        self._repo = repo
        self._uow = uow
        self._ahora = ahora

    async def execute(self, tenant: ContextoTenant, cliente_id: int | None) -> ResultadoAnteriores:
        facturas = await self._repo.facturas_sin_cuentas(tenant, cliente_id, bloquear=True)
        creadas = 0
        total = Decimal("0")
        for factura in facturas:
            fecha_base = factura["fecha_pago"] or factura["fecha_emision"]
            await crear_cuotas_factura(
                self._repo,
                tenant,
                factura_id=factura["id"],
                total=factura["total"],
                fecha_emision=factura["fecha_emision"],
                fecha_base=fecha_base,
                cuotas=1,
                periodicidad=MENSUAL,
                ahora=self._ahora(),
            )
            creadas += 1
            total += redondear(factura["total"])
        await self._uow.commit()
        return ResultadoAnteriores(creadas=creadas, total=redondear(total))
