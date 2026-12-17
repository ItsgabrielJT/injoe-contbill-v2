"""Casos de uso de lectura: listado, exportación, auditoría, detalle de factura e historial de cambios."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date

from app.modules.cuentas_por_cobrar.application.dto import ContextoTenant, FiltrosCuentas
from app.modules.cuentas_por_cobrar.application.ports.repositorios import (
    CobrosAplicadosPort,
    CuentasPorCobrarRepositorio,
)
from app.modules.cuentas_por_cobrar.application.views import (
    CambioFila,
    CuotaFila,
    DatosExportacion,
    DocumentoDetalle,
    FilaAuditoria,
    ListadoCuentas,
    TotalesCuotas,
)
from app.modules.cuentas_por_cobrar.domain import exceptions as errores
from app.modules.cuentas_por_cobrar.domain import reglas
from app.shared.application.paginacion import Pagina, normalizar_busqueda
from app.shared.domain.dinero import CERO, redondear

MAX_FILAS_EXPORTACION = 5000
FILAS_CAMBIOS_DETALLE = 50
FILAS_AUDITORIA_DETALLE = 100


def _totales(cuotas: list[CuotaFila]) -> TotalesCuotas:
    return TotalesCuotas(
        cuota=sum((c.monto for c in cuotas), CERO),
        pagado=sum((c.pagado for c in cuotas), CERO),
        retencion=redondear(0),
        saldo=sum((c.saldo for c in cuotas), CERO),
        pendiente=sum((c.pendiente for c in cuotas), CERO),
    )


class ListarCuentasPorCobrar:
    def __init__(self, repo: CuentasPorCobrarRepositorio, hoy: Callable[[], date]) -> None:
        self._repo = repo
        self._hoy = hoy

    async def execute(
        self, tenant: ContextoTenant, filtros: FiltrosCuentas, pagina: int, tamanio: int
    ) -> ListadoCuentas:
        normalizados = replace(filtros, busqueda=normalizar_busqueda(filtros.busqueda))
        hoy = self._hoy()
        resultado = await self._repo.listar(tenant, normalizados, hoy, pagina, tamanio)
        totales = await self._repo.totales(tenant, normalizados, hoy)
        return ListadoCuentas(pagina=resultado, totales=totales)


class ExportarCuentasPorCobrar:
    def __init__(self, repo: CuentasPorCobrarRepositorio, hoy: Callable[[], date]) -> None:
        self._repo = repo
        self._hoy = hoy

    async def execute(self, tenant: ContextoTenant, filtros: FiltrosCuentas) -> DatosExportacion:
        normalizados = replace(filtros, busqueda=normalizar_busqueda(filtros.busqueda))
        hoy = self._hoy()
        total, filas = await self._repo.listar_todas(tenant, normalizados, hoy, MAX_FILAS_EXPORTACION + 1)
        if total > MAX_FILAS_EXPORTACION:
            raise errores.ExportacionExcedeLimite(MAX_FILAS_EXPORTACION)
        totales = await self._repo.totales(tenant, normalizados, hoy)
        empresa, ruc, ruta_logo = await self._repo.encabezado_empresa(tenant)
        usuario = await self._repo.nombre_usuario(tenant.usuario_id)
        return DatosExportacion(
            filas=filas,
            totales=totales,
            empresa=empresa,
            ruc=ruc,
            ruta_logo=ruta_logo,
            usuario=usuario,
        )


class ListarAuditoriaCuentasPorCobrar:
    def __init__(self, repo: CuentasPorCobrarRepositorio) -> None:
        self._repo = repo

    async def execute(
        self, tenant: ContextoTenant, pagina: int, tamanio: int, busqueda: str | None
    ) -> Pagina[FilaAuditoria]:
        return await self._repo.auditoria(tenant, pagina, tamanio, normalizar_busqueda(busqueda))


class ObtenerDocumentoCuentasPorCobrar:
    """Detalle de una factura: cabecera, KPIs, cuotas, cobros aplicados, cambios y auditoría."""

    def __init__(
        self,
        repo: CuentasPorCobrarRepositorio,
        cobros: CobrosAplicadosPort,
        hoy: Callable[[], date],
    ) -> None:
        self._repo = repo
        self._cobros = cobros
        self._hoy = hoy

    async def execute(self, tenant: ContextoTenant, tipo_documento: str, documento_id: int) -> DocumentoDetalle:
        tipo = reglas.validar_tipo_documento(tipo_documento)
        cabecera = await self._repo.cabecera(tenant, tipo, documento_id)
        if cabecera is None:
            raise errores.DocumentoNoEncontrado()
        cuotas = await self._repo.cuotas_documento(tenant, tipo, documento_id, self._hoy())
        totales = _totales(cuotas)
        cobros = await self._cobros.de_cuotas(tenant, [c.id for c in cuotas]) if cuotas else []
        cambios = await self._repo.cambios(tenant, tipo, documento_id, 1, FILAS_CAMBIOS_DETALLE)
        auditoria = await self._repo.auditoria(
            tenant, 1, FILAS_AUDITORIA_DETALLE, None, documento=(tipo, documento_id)
        )
        anulado = cabecera.estado == reglas.ESTADO_FACTURA_CANCELADA
        return DocumentoDetalle(
            cabecera=cabecera,
            cuotas=cuotas,
            totales=totales,
            cuotas_vencidas=sum(1 for c in cuotas if c.dias is not None),
            cuotas_pagadas=sum(1 for c in cuotas if c.estado == reglas.ESTADO_PAGADA),
            estado_cartera=reglas.estado_cartera_documento(anulado, totales.saldo, totales.pagado, totales.pendiente),
            editable=not anulado and bool(cuotas),
            cobros_aplicados=cobros,
            cambios=cambios.elementos,
            auditoria=auditoria.elementos,
        )


class ListarCambiosDocumento:
    def __init__(self, repo: CuentasPorCobrarRepositorio) -> None:
        self._repo = repo

    async def execute(
        self, tenant: ContextoTenant, tipo_documento: str, documento_id: int, pagina: int, tamanio: int
    ) -> Pagina[CambioFila]:
        tipo = reglas.validar_tipo_documento(tipo_documento)
        if await self._repo.cabecera(tenant, tipo, documento_id) is None:
            raise errores.DocumentoNoEncontrado()
        return await self._repo.cambios(tenant, tipo, documento_id, pagina, tamanio)
