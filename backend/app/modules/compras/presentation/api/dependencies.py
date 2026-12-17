from datetime import date, datetime
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.acceso.presentation.api.dependencies import get_payload_autenticado
from app.modules.compras.application.dto import ContextoTenant
from app.modules.compras.application.ports.repositorios import (
    CuentasPorPagarPort,
    InventarioPort,
    NotasCreditoPort,
    PagosAplicadosPort,
    RelojPort,
)
from app.modules.compras.application.use_cases.compras import (
    ActualizarBorradorCompraUseCase,
    ActualizarDetallesCompraUseCase,
    AnularCompraUseCase,
    CatalogoItemsUseCase,
    CrearBorradorCompraUseCase,
    DefaultsProveedorCompraUseCase,
    EliminarBorradorCompraUseCase,
    ExportarComprasUseCase,
    IngresarStockCompraUseCase,
    ListarAuditoriaUseCase,
    ListarComprasUseCase,
    ObtenerCompraUseCase,
    ProcesarCompraUseCase,
    VistaPreviaCompraUseCase,
)
from app.modules.compras.infrastructure.persistence.cuentas_por_pagar_adapter import AdaptadorCuentasPorPagar
from app.modules.compras.infrastructure.persistence.notas_credito_adapter import AdaptadorNotasCredito
from app.modules.compras.infrastructure.persistence.inventario_adapter import AdaptadorInventario
from app.modules.compras.infrastructure.persistence.pagos_adapter import AdaptadorPagos
from app.modules.compras.infrastructure.persistence.repositories import SqlAlchemyCompraRepository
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


async def get_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> SqlAlchemyCompraRepository:
    return SqlAlchemyCompraRepository(session)


async def get_cuentas(session: Annotated[AsyncSession, Depends(get_db_session)]) -> CuentasPorPagarPort:
    return AdaptadorCuentasPorPagar(session)


async def get_notas_credito(session: Annotated[AsyncSession, Depends(get_db_session)]) -> NotasCreditoPort:
    return AdaptadorNotasCredito(session)


async def get_inventario(session: Annotated[AsyncSession, Depends(get_db_session)]) -> InventarioPort:
    return AdaptadorInventario(session)


async def get_listar(repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)]) -> ListarComprasUseCase:
    return ListarComprasUseCase(repo, get_reloj())


async def get_exportar(repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)]) -> ExportarComprasUseCase:
    return ExportarComprasUseCase(repo, get_reloj())


async def get_auditoria(repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)]) -> ListarAuditoriaUseCase:
    return ListarAuditoriaUseCase(repo, get_reloj())


async def get_catalogo_items(repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)]) -> CatalogoItemsUseCase:
    return CatalogoItemsUseCase(repo, get_reloj())


async def get_pagos(session: Annotated[AsyncSession, Depends(get_db_session)]) -> PagosAplicadosPort:
    return AdaptadorPagos(session)


async def get_obtener(
    repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)],
    cuentas: Annotated[CuentasPorPagarPort, Depends(get_cuentas)],
    inventario: Annotated[InventarioPort, Depends(get_inventario)],
    pagos: Annotated[PagosAplicadosPort, Depends(get_pagos)],
    notas: Annotated[NotasCreditoPort, Depends(get_notas_credito)],
) -> ObtenerCompraUseCase:
    return ObtenerCompraUseCase(repo, get_reloj(), cuentas, inventario, pagos, notas)


async def get_crear(repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)]) -> CrearBorradorCompraUseCase:
    return CrearBorradorCompraUseCase(repo, get_reloj())


async def get_actualizar(repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)]) -> ActualizarBorradorCompraUseCase:
    return ActualizarBorradorCompraUseCase(repo, get_reloj())


async def get_eliminar(repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)]) -> EliminarBorradorCompraUseCase:
    return EliminarBorradorCompraUseCase(repo, get_reloj())


async def get_defaults(repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)]) -> DefaultsProveedorCompraUseCase:
    return DefaultsProveedorCompraUseCase(repo, get_reloj())


async def get_vista_previa(repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)]) -> VistaPreviaCompraUseCase:
    return VistaPreviaCompraUseCase(repo, get_reloj())


async def get_procesar(
    repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)],
    cuentas: Annotated[CuentasPorPagarPort, Depends(get_cuentas)],
) -> ProcesarCompraUseCase:
    return ProcesarCompraUseCase(repo, get_reloj(), cuentas)


async def get_detalles(
    repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)],
    cuentas: Annotated[CuentasPorPagarPort, Depends(get_cuentas)],
) -> ActualizarDetallesCompraUseCase:
    return ActualizarDetallesCompraUseCase(repo, get_reloj(), cuentas)


async def get_ingresar(
    repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)],
    inventario: Annotated[InventarioPort, Depends(get_inventario)],
) -> IngresarStockCompraUseCase:
    return IngresarStockCompraUseCase(repo, get_reloj(), inventario)


async def get_anular(
    repo: Annotated[SqlAlchemyCompraRepository, Depends(get_repo)],
    cuentas: Annotated[CuentasPorPagarPort, Depends(get_cuentas)],
    inventario: Annotated[InventarioPort, Depends(get_inventario)],
    notas: Annotated[NotasCreditoPort, Depends(get_notas_credito)],
) -> AnularCompraUseCase:
    return AnularCompraUseCase(repo, get_reloj(), cuentas, inventario, notas)
