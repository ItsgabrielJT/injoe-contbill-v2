from datetime import date, datetime
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.acceso.presentation.api.dependencies import get_payload_autenticado
from app.modules.notas_venta_compra.application.dto import ContextoTenant
from app.modules.notas_venta_compra.application.ports.repositorios import (
    CuentasPorPagarPort,
    InventarioPort,
    PagosAplicadosPort,
    RelojPort,
)
from app.modules.notas_venta_compra.application.use_cases.notas import (
    ActualizarBorradorNotaUseCase,
    ActualizarDetallesNotaUseCase,
    AnularNotaUseCase,
    CatalogoItemsNotasUseCase,
    CrearBorradorNotaUseCase,
    EliminarBorradorNotaUseCase,
    ExportarNotasUseCase,
    IngresarStockNotaUseCase,
    ListarAuditoriaNotasUseCase,
    ListarNotasUseCase,
    ObtenerNotaUseCase,
    ProcesarNotaUseCase,
    VistaPreviaNotaUseCase,
)
from app.modules.notas_venta_compra.infrastructure.persistence.cuentas_por_pagar_adapter import AdaptadorCuentasPorPagar
from app.modules.notas_venta_compra.infrastructure.persistence.inventario_adapter import AdaptadorInventario
from app.modules.notas_venta_compra.infrastructure.persistence.pagos_adapter import AdaptadorPagos
from app.modules.notas_venta_compra.infrastructure.persistence.repositories import SqlAlchemyNotaRepository
from app.shared.domain.exceptions import SesionSinContexto
from app.shared.infrastructure.reloj import ahora as ahora_ecuador
from app.shared.infrastructure.reloj import hoy as hoy_ecuador


class RelojEcuador:
    """Adaptador del reloj de Ecuador para la aplicación (RelojPort)."""

    def hoy(self) -> date:
        return hoy_ecuador()

    def ahora(self) -> datetime:
        return ahora_ecuador()


def get_tenant(payload: Annotated[dict, Depends(get_payload_autenticado)]) -> ContextoTenant:
    empresa_id = payload.get("empresa_id")
    punto_emision_id = payload.get("punto_emision_id")
    usuario_id = payload.get("sub")
    if empresa_id is None or punto_emision_id is None or usuario_id is None:
        raise SesionSinContexto()
    return ContextoTenant(
        empresa_id=int(empresa_id), punto_emision_id=int(punto_emision_id), usuario_id=int(usuario_id)
    )


def get_reloj() -> RelojPort:
    return RelojEcuador()


async def get_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> SqlAlchemyNotaRepository:
    return SqlAlchemyNotaRepository(session)


async def get_cuentas(session: Annotated[AsyncSession, Depends(get_db_session)]) -> CuentasPorPagarPort:
    return AdaptadorCuentasPorPagar(session)


async def get_inventario(session: Annotated[AsyncSession, Depends(get_db_session)]) -> InventarioPort:
    return AdaptadorInventario(session)


async def get_pagos(session: Annotated[AsyncSession, Depends(get_db_session)]) -> PagosAplicadosPort:
    return AdaptadorPagos(session)


async def get_listar(repo: Annotated[SqlAlchemyNotaRepository, Depends(get_repo)]) -> ListarNotasUseCase:
    return ListarNotasUseCase(repo, get_reloj())


async def get_exportar(repo: Annotated[SqlAlchemyNotaRepository, Depends(get_repo)]) -> ExportarNotasUseCase:
    return ExportarNotasUseCase(repo, get_reloj())


async def get_auditoria(repo: Annotated[SqlAlchemyNotaRepository, Depends(get_repo)]) -> ListarAuditoriaNotasUseCase:
    return ListarAuditoriaNotasUseCase(repo, get_reloj())


async def get_catalogo_items(repo: Annotated[SqlAlchemyNotaRepository, Depends(get_repo)]) -> CatalogoItemsNotasUseCase:
    return CatalogoItemsNotasUseCase(repo, get_reloj())


async def get_obtener(
    repo: Annotated[SqlAlchemyNotaRepository, Depends(get_repo)],
    cuentas: Annotated[CuentasPorPagarPort, Depends(get_cuentas)],
    inventario: Annotated[InventarioPort, Depends(get_inventario)],
    pagos: Annotated[PagosAplicadosPort, Depends(get_pagos)],
) -> ObtenerNotaUseCase:
    return ObtenerNotaUseCase(repo, get_reloj(), cuentas, inventario, pagos)


async def get_crear(repo: Annotated[SqlAlchemyNotaRepository, Depends(get_repo)]) -> CrearBorradorNotaUseCase:
    return CrearBorradorNotaUseCase(repo, get_reloj())


async def get_actualizar(repo: Annotated[SqlAlchemyNotaRepository, Depends(get_repo)]) -> ActualizarBorradorNotaUseCase:
    return ActualizarBorradorNotaUseCase(repo, get_reloj())


async def get_eliminar(repo: Annotated[SqlAlchemyNotaRepository, Depends(get_repo)]) -> EliminarBorradorNotaUseCase:
    return EliminarBorradorNotaUseCase(repo, get_reloj())


async def get_vista_previa(repo: Annotated[SqlAlchemyNotaRepository, Depends(get_repo)]) -> VistaPreviaNotaUseCase:
    return VistaPreviaNotaUseCase(repo, get_reloj())


async def get_procesar(
    repo: Annotated[SqlAlchemyNotaRepository, Depends(get_repo)],
    cuentas: Annotated[CuentasPorPagarPort, Depends(get_cuentas)],
) -> ProcesarNotaUseCase:
    return ProcesarNotaUseCase(repo, get_reloj(), cuentas)


async def get_detalles(repo: Annotated[SqlAlchemyNotaRepository, Depends(get_repo)]) -> ActualizarDetallesNotaUseCase:
    return ActualizarDetallesNotaUseCase(repo, get_reloj())


async def get_ingresar(
    repo: Annotated[SqlAlchemyNotaRepository, Depends(get_repo)],
    inventario: Annotated[InventarioPort, Depends(get_inventario)],
) -> IngresarStockNotaUseCase:
    return IngresarStockNotaUseCase(repo, get_reloj(), inventario)


async def get_anular(
    repo: Annotated[SqlAlchemyNotaRepository, Depends(get_repo)],
    cuentas: Annotated[CuentasPorPagarPort, Depends(get_cuentas)],
    inventario: Annotated[InventarioPort, Depends(get_inventario)],
) -> AnularNotaUseCase:
    return AnularNotaUseCase(repo, get_reloj(), cuentas, inventario)
