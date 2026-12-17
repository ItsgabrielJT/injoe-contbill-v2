"""Puertos de pagos: lo que los casos de uso necesitan de la persistencia y de cuentas por pagar."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol

from app.modules.pagos.application.dto import ContextoTenant, FiltrosPagos
from app.modules.pagos.application.views import (
    AuditoriaPago,
    FilaAuditoriaPago,
    FormaPagado,
    TotalesPagos,
)
from app.shared.application.paginacion import Pagina


@dataclass(frozen=True)
class PagoRegistro:
    id: int
    numero: int
    estado: str


class PagosRepositorio(Protocol):
    async def proveedor_existe(self, tenant: ContextoTenant, proveedor_id: int) -> bool: ...

    async def formas_validas(self, tenant: ContextoTenant, ids: list[int]) -> dict[int, str]:
        """{forma_pago_id: codigo} de las formas activas, de compra y del punto."""
        ...

    async def cuentas_validas(self, tenant: ContextoTenant, ids: list[int]) -> set[int]: ...

    async def documentos_ocupados(self, tenant: ContextoTenant, documentos: list[str]) -> set[str]:
        """Números de documento ya usados por formas vigentes de la empresa."""
        ...

    async def bloquear_pago(self, tenant: ContextoTenant, pago_id: int) -> PagoRegistro | None: ...

    async def siguiente_numero(self, tenant: ContextoTenant) -> int:
        """Bloquea el punto de emisión y devuelve el siguiente número de pago."""
        ...

    async def insertar_pago(
        self,
        tenant: ContextoTenant,
        *,
        numero: int,
        proveedor_id: int,
        fecha: date,
        descripcion: str | None,
        total: Decimal,
        ahora: datetime,
    ) -> int: ...

    async def insertar_cuotas(self, tenant: ContextoTenant, pago_id: int, pares: list[tuple[int, Decimal]]) -> None: ...

    async def insertar_formas(
        self, tenant: ContextoTenant, pago_id: int, filas: list[tuple[int, int | None, str, Decimal]], ahora: datetime
    ) -> None: ...

    async def cuotas_del_pago(self, tenant: ContextoTenant, pago_id: int) -> list[tuple[int, Decimal]]: ...

    async def marcar_anulado(
        self, tenant: ContextoTenant, pago_id: int, motivo: str, ahora: datetime
    ) -> None: ...

    async def listar_base(
        self, tenant: ContextoTenant, filtros: FiltrosPagos, pagina: int, tamanio: int
    ) -> tuple[int, list[dict]]: ...

    async def todas_base(self, tenant: ContextoTenant, filtros: FiltrosPagos, limite: int) -> tuple[int, list[dict]]: ...

    async def totales(self, tenant: ContextoTenant, filtros: FiltrosPagos) -> TotalesPagos: ...

    async def detalle_base(self, tenant: ContextoTenant, pago_id: int) -> dict | None: ...

    async def formas_de_pagos(self, tenant: ContextoTenant, pago_ids: list[int]) -> dict[int, list[FormaPagado]]: ...

    async def cuotas_de_pagos(self, tenant: ContextoTenant, pago_ids: list[int]) -> dict[int, list[tuple[int, Decimal]]]: ...

    async def auditoria(
        self, tenant: ContextoTenant, pagina: int, tamanio: int, busqueda: str | None
    ) -> Pagina[FilaAuditoriaPago]: ...

    async def pagos_de_cuotas(self, tenant: ContextoTenant, cuota_ids: list[int]) -> list[dict]: ...

    async def datos_empresa(self, tenant: ContextoTenant) -> tuple[str, str | None, str | None, str | None]:
        """(nombre, ruc, direccion, ruta_logo)."""
        ...

    async def nombre_usuario(self, usuario_id: int) -> str | None: ...

    async def confirmar(self) -> None: ...

    async def revertir(self) -> None: ...


class CuentasPorPagarPort(Protocol):
    """Cuotas CxP. Lo implementa pagos/infrastructure sobre cuentas_por_pagar.public."""

    async def bloquear(self, tenant: ContextoTenant, ids: list[int]) -> list: ...

    async def consultar(self, tenant: ContextoTenant, ids: list[int]) -> list: ...

    async def abonar(self, tenant: ContextoTenant, asignaciones: list[tuple[int, Decimal]]) -> None: ...

    async def devolver(self, tenant: ContextoTenant, asignaciones: list[tuple[int, Decimal]]) -> None: ...

    async def pendientes(self, tenant: ContextoTenant, proveedor_id: int) -> list: ...


class RelojPort(Protocol):
    def hoy(self) -> date: ...

    def ahora(self) -> datetime: ...


__all__ = [
    "AuditoriaPago",
    "CuentasPorPagarPort",
    "PagoRegistro",
    "PagosRepositorio",
    "RelojPort",
]
