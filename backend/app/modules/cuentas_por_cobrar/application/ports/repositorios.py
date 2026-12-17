"""Puertos que necesitan los casos de uso de cuentas por cobrar. Describen capacidades, no tecnología."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from typing import Protocol

from app.modules.cuentas_por_cobrar.application.dto import ContextoTenant, FiltrosCuentas
from app.modules.cuentas_por_cobrar.application.views import (
    CabeceraDocumento,
    CambioFila,
    CobroAplicado,
    CuotaEdicion,
    CuotaEditada,
    CuotaFila,
    FilaAuditoria,
    RegistroCambio,
    TotalesCuotas,
)
from app.shared.application.paginacion import Pagina


class CuentasPorCobrarRepositorio(Protocol):
    async def listar(
        self, tenant: ContextoTenant, filtros: FiltrosCuentas, hoy: date, pagina: int, tamanio: int
    ) -> Pagina[CuotaFila]: ...

    async def listar_todas(
        self, tenant: ContextoTenant, filtros: FiltrosCuentas, hoy: date, limite: int
    ) -> tuple[int, list[CuotaFila]]:
        """Total filtrado y hasta `limite` filas (para exportar)."""
        ...

    async def totales(self, tenant: ContextoTenant, filtros: FiltrosCuentas, hoy: date) -> TotalesCuotas:
        """Totales sobre TODO lo filtrado, no solo sobre la página."""
        ...

    async def cabecera(
        self, tenant: ContextoTenant, tipo_documento: str, documento_id: int
    ) -> CabeceraDocumento | None: ...

    async def cuotas_documento(
        self, tenant: ContextoTenant, tipo_documento: str, documento_id: int, hoy: date
    ) -> list[CuotaFila]: ...

    async def cambios(
        self, tenant: ContextoTenant, tipo_documento: str, documento_id: int, pagina: int, tamanio: int
    ) -> Pagina[CambioFila]: ...

    async def auditoria(
        self,
        tenant: ContextoTenant,
        pagina: int,
        tamanio: int,
        busqueda: str | None,
        documento: tuple[str, int] | None = None,
    ) -> Pagina[FilaAuditoria]: ...

    async def encabezado_empresa(self, tenant: ContextoTenant) -> tuple[str, str | None, str | None]:
        """(nombre, ruc, ruta_logo) de la empresa."""
        ...

    async def nombre_usuario(self, usuario_id: int) -> str | None: ...

    async def bloquear_cuotas_documento(
        self, tenant: ContextoTenant, tipo_documento: str, documento_id: int
    ) -> list[CuotaEdicion]: ...

    async def aplicar_cronograma(
        self,
        tenant: ContextoTenant,
        tipo_documento: str,
        documento_id: int,
        editadas: Sequence[CuotaEditada],
        cambios: Sequence[RegistroCambio],
        usuario_id: int,
        ahora: datetime,
    ) -> None: ...


class UnidadDeTrabajo(Protocol):
    async def commit(self) -> None: ...


class CobrosAplicadosPort(Protocol):
    """Cobros que afectan a cuotas. Lo implementa cuentas_por_cobrar/infrastructure/cobros_aplicados.py sobre cobros.public."""

    async def de_cuotas(self, tenant: ContextoTenant, cuota_ids: Sequence[int]) -> list[CobroAplicado]: ...

    async def tiene_cobros_vigentes(self, tenant: ContextoTenant, cuota_ids: Sequence[int]) -> bool: ...
