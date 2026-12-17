from dataclasses import replace

from app.modules.clientes.application.dto import ContextoTenant, ListarClientesQuery
from app.modules.clientes.application.ports.repositorios import ClienteRepository
from app.modules.clientes.domain.entities import Cliente
from app.shared.application.exportacion import (
    LIMITE_FILAS_EXPORTACION,
    DatosListadoExportacion,
    ExportacionDemasiadasFilas,
)


class ListarClientesUseCase:
    def __init__(self, cliente_repository: ClienteRepository) -> None:
        self.cliente_repository = cliente_repository

    async def execute(
        self,
        query: ListarClientesQuery,
        tenant: ContextoTenant,
    ) -> tuple[list[Cliente], int]:
        return await self.cliente_repository.listar(
            tenant.empresa_id,
            tenant.punto_emision_id,
            query,
        )


def _principal(valores: list[str], indice: int | None) -> str | None:
    if not valores:
        return None
    posicion = indice if indice is not None and 0 <= indice < len(valores) else 0
    return valores[posicion]


def fila_cliente(cliente: Cliente) -> dict:
    return {
        "identificacion": cliente.identificacion,
        "tipo_cliente": getattr(cliente.tipo_cliente, "value", cliente.tipo_cliente),
        "nombres": cliente.nombres,
        "razon_social": cliente.razon_social,
        "correo": cliente.correo_principal,
        "telefono": _principal(cliente.telefonos, cliente.indice_telefono_principal),
        "direccion": _principal(cliente.direcciones, cliente.indice_direccion_principal),
        "provincia": cliente.provincia,
        "canton": cliente.canton,
        "parroquia": cliente.parroquia,
        "activo": cliente.activo,
        "creado_en": cliente.creado_en,
    }


class ExportarClientesUseCase:
    """Mismas condiciones, orden y alcance de tenant que el listado; sin paginar, con tope de filas."""

    def __init__(self, cliente_repository: ClienteRepository) -> None:
        self.cliente_repository = cliente_repository

    async def execute(
        self, query: ListarClientesQuery, tenant: ContextoTenant, usuario_id: int | None
    ) -> DatosListadoExportacion:
        pagina = replace(query, page=1, size=LIMITE_FILAS_EXPORTACION + 1)
        clientes, total = await self.cliente_repository.listar(tenant.empresa_id, tenant.punto_emision_id, pagina)
        if total > LIMITE_FILAS_EXPORTACION:
            raise ExportacionDemasiadasFilas(total)
        empresa, ruc, usuario = await self.cliente_repository.datos_encabezado(tenant.empresa_id, usuario_id)
        return DatosListadoExportacion(
            filas=[fila_cliente(cliente) for cliente in clientes], empresa=empresa, ruc=ruc, usuario=usuario
        )
