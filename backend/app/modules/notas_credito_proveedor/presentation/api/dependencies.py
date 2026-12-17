from datetime import date, datetime
from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db_session
from app.modules.acceso.presentation.api.dependencies import get_payload_autenticado
from app.modules.notas_credito_proveedor.application.dto import ContextoTenant
from app.modules.notas_credito_proveedor.application.ports.repositorios import (
    ComprasPort,
    CuentasPorPagarPort,
    InventarioPort,
    RelojPort,
)
from app.modules.notas_credito_proveedor.application.use_cases.notas_credito import (
    AnularNcUseCase,
    ActualizarBorradorNcUseCase,
    CrearBorradorNcUseCase,
    EliminarBorradorNcUseCase,
    ExportarNcUseCase,
    ListarAuditoriaNcUseCase,
    ListarNcUseCase,
    ObtenerNcUseCase,
    ProcesarNcUseCase,
    ReasignarNcUseCase,
)
from app.modules.notas_credito_proveedor.infrastructure.persistence.compras_adapter import AdaptadorCompras
from app.modules.notas_credito_proveedor.infrastructure.persistence.cuentas_por_pagar_adapter import AdaptadorCuentasPorPagar
from app.modules.notas_credito_proveedor.infrastructure.persistence.inventario_adapter import AdaptadorInventario
from app.modules.notas_credito_proveedor.infrastructure.persistence.repositories import SqlAlchemyNcRepository
from app.shared.domain.exceptions import SesionSinContexto
from app.shared.infrastructure.reloj import ahora as ahora_ecuador
from app.shared.infrastructure.reloj import hoy as hoy_ecuador


class RelojEcuador:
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


async def get_repo(session: Annotated[AsyncSession, Depends(get_db_session)]) -> SqlAlchemyNcRepository:
    return SqlAlchemyNcRepository(session)


async def get_compras(session: Annotated[AsyncSession, Depends(get_db_session)]) -> ComprasPort:
    return AdaptadorCompras(session)


async def get_cuentas(session: Annotated[AsyncSession, Depends(get_db_session)]) -> CuentasPorPagarPort:
    return AdaptadorCuentasPorPagar(session)


async def get_inventario(session: Annotated[AsyncSession, Depends(get_db_session)]) -> InventarioPort:
    return AdaptadorInventario(session)


async def get_listar(repo: Annotated[SqlAlchemyNcRepository, Depends(get_repo)]) -> ListarNcUseCase:
    return ListarNcUseCase(repo, get_reloj())


async def get_exportar(repo: Annotated[SqlAlchemyNcRepository, Depends(get_repo)]) -> ExportarNcUseCase:
    return ExportarNcUseCase(repo, get_reloj())


async def get_auditoria(repo: Annotated[SqlAlchemyNcRepository, Depends(get_repo)]) -> ListarAuditoriaNcUseCase:
    return ListarAuditoriaNcUseCase(repo, get_reloj())


async def get_obtener(
    repo: Annotated[SqlAlchemyNcRepository, Depends(get_repo)],
    cuentas: Annotated[CuentasPorPagarPort, Depends(get_cuentas)],
    inventario: Annotated[InventarioPort, Depends(get_inventario)],
    compras: Annotated[ComprasPort, Depends(get_compras)],
) -> ObtenerNcUseCase:
    return ObtenerNcUseCase(repo, get_reloj(), cuentas, inventario, compras)


async def get_crear(
    repo: Annotated[SqlAlchemyNcRepository, Depends(get_repo)],
    compras: Annotated[ComprasPort, Depends(get_compras)],
) -> CrearBorradorNcUseCase:
    return CrearBorradorNcUseCase(repo, get_reloj(), compras)


async def get_actualizar(
    repo: Annotated[SqlAlchemyNcRepository, Depends(get_repo)],
    compras: Annotated[ComprasPort, Depends(get_compras)],
) -> ActualizarBorradorNcUseCase:
    return ActualizarBorradorNcUseCase(repo, get_reloj(), compras)


async def get_eliminar(repo: Annotated[SqlAlchemyNcRepository, Depends(get_repo)]) -> EliminarBorradorNcUseCase:
    return EliminarBorradorNcUseCase(repo, get_reloj())


async def get_procesar(
    repo: Annotated[SqlAlchemyNcRepository, Depends(get_repo)],
    compras: Annotated[ComprasPort, Depends(get_compras)],
    cuentas: Annotated[CuentasPorPagarPort, Depends(get_cuentas)],
    inventario: Annotated[InventarioPort, Depends(get_inventario)],
) -> ProcesarNcUseCase:
    return ProcesarNcUseCase(repo, get_reloj(), compras, cuentas, inventario)


async def get_anular(
    repo: Annotated[SqlAlchemyNcRepository, Depends(get_repo)],
    compras: Annotated[ComprasPort, Depends(get_compras)],
    cuentas: Annotated[CuentasPorPagarPort, Depends(get_cuentas)],
    inventario: Annotated[InventarioPort, Depends(get_inventario)],
) -> AnularNcUseCase:
    return AnularNcUseCase(repo, get_reloj(), compras, cuentas, inventario)


async def get_reasignar(
    repo: Annotated[SqlAlchemyNcRepository, Depends(get_repo)],
    compras: Annotated[ComprasPort, Depends(get_compras)],
    cuentas: Annotated[CuentasPorPagarPort, Depends(get_cuentas)],
) -> ReasignarNcUseCase:
    return ReasignarNcUseCase(repo, get_reloj(), compras, cuentas)
