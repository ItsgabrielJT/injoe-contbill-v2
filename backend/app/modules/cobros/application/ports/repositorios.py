"""Puertos de cobros: lo que los casos de uso necesitan de la persistencia y de cuentas por cobrar."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol

from app.modules.cobros.application.dto import ContextoTenant, FiltrosCobros
from app.modules.cobros.application.views import (
    AuditoriaCobro,
    FilaAuditoriaCobro,
    FormaCobrado,
    TotalesCobros,
)
from app.shared.application.paginacion import Pagina


@dataclass(frozen=True)
class CobroRegistro:
    id: int
    numero: int
    estado: str


class CobrosRepositorio(Protocol):
    async def cliente_existe(self, tenant: ContextoTenant, cliente_id: int) -> bool: ...

    async def formas_validas(self, tenant: ContextoTenant, ids: list[int]) -> dict[int, str]:
        """{forma_pago_id: codigo} de las formas activas, de venta y del punto."""
        ...

    async def cuentas_validas(self, tenant: ContextoTenant, ids: list[int]) -> set[int]: ...

    async def documentos_ocupados(self, tenant: ContextoTenant, documentos: list[str]) -> set[str]:
        """Números de documento ya usados por formas vigentes de la empresa."""
        ...

    async def bloquear_cobro(self, tenant: ContextoTenant, cobro_id: int) -> CobroRegistro | None: ...

    async def siguiente_numero(self, tenant: ContextoTenant) -> int:
        """Bloquea el punto de emisión y devuelve el siguiente número de cobro."""
        ...

    async def insertar_cobro(
        self,
        tenant: ContextoTenant,
        *,
        numero: int,
        cliente_id: int,
        fecha: date,
        descripcion: str | None,
        total: Decimal,
        ahora: datetime,
    ) -> int: ...

    async def insertar_cuotas(self, tenant: ContextoTenant, cobro_id: int, pares: list[tuple[int, Decimal]]) -> None: ...

    async def insertar_formas(
        self, tenant: ContextoTenant, cobro_id: int, filas: list[tuple[int, int | None, str, Decimal]], ahora: datetime
    ) -> None: ...

    async def cuotas_del_cobro(self, tenant: ContextoTenant, cobro_id: int) -> list[tuple[int, Decimal]]: ...

    async def marcar_anulado(
        self, tenant: ContextoTenant, cobro_id: int, motivo: str, ahora: datetime
    ) -> None: ...

    async def listar_base(
        self, tenant: ContextoTenant, filtros: FiltrosCobros, pagina: int, tamanio: int
    ) -> tuple[int, list[dict]]: ...

    async def todas_base(self, tenant: ContextoTenant, filtros: FiltrosCobros, limite: int) -> tuple[int, list[dict]]: ...

    async def totales(self, tenant: ContextoTenant, filtros: FiltrosCobros) -> TotalesCobros: ...

    async def detalle_base(self, tenant: ContextoTenant, cobro_id: int) -> dict | None: ...

    async def formas_de_cobros(self, tenant: ContextoTenant, cobro_ids: list[int]) -> dict[int, list[FormaCobrado]]: ...

    async def cuotas_de_cobros(
        self, tenant: ContextoTenant, cobro_ids: list[int]
    ) -> dict[int, list[tuple[int, Decimal]]]: ...

    async def auditoria(
        self, tenant: ContextoTenant, pagina: int, tamanio: int, busqueda: str | None
    ) -> Pagina[FilaAuditoriaCobro]: ...

    async def cobros_de_cuotas(self, tenant: ContextoTenant, cuota_ids: list[int]) -> list[dict]: ...

    async def tiene_cobros_vigentes(self, tenant: ContextoTenant, cuota_ids: list[int]) -> bool: ...

    async def datos_empresa(self, tenant: ContextoTenant) -> tuple[str, str | None, str | None, str | None]:
        """(nombre, ruc, direccion, ruta_logo)."""
        ...

    async def nombre_usuario(self, usuario_id: int) -> str | None: ...

    async def confirmar(self) -> None: ...

    async def revertir(self) -> None: ...


class CuentasPorCobrarPort(Protocol):
    """Cuotas CxC. Lo implementa cobros/infrastructure sobre cuentas_por_cobrar.public."""

    async def bloquear(self, tenant: ContextoTenant, ids: list[int]) -> list: ...

    async def consultar(self, tenant: ContextoTenant, ids: list[int]) -> list: ...

    async def abonar(self, tenant: ContextoTenant, asignaciones: list[tuple[int, Decimal]]) -> None: ...

    async def devolver(self, tenant: ContextoTenant, asignaciones: list[tuple[int, Decimal]]) -> None: ...

    async def pendientes(self, tenant: ContextoTenant, cliente_id: int) -> list: ...


class RelojPort(Protocol):
    def hoy(self) -> date: ...

    def ahora(self) -> datetime: ...


__all__ = [
    "AuditoriaCobro",
    "CobroRegistro",
    "CobrosRepositorio",
    "CuentasPorCobrarPort",
    "RelojPort",
]
