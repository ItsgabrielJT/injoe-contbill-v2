from dataclasses import replace

from app.modules.servicios.application.dto import ContextoTenant, ListarServiciosQuery
from app.modules.servicios.application.ports.repositorios import ServicioRepository
from app.modules.servicios.domain.entities import Servicio
from app.shared.application.exportacion import (
    LIMITE_FILAS_EXPORTACION,
    DatosListadoExportacion,
    ExportacionDemasiadasFilas,
)


class ListarServiciosUseCase:
    def __init__(self, servicio_repository: ServicioRepository) -> None:
        self.servicio_repository = servicio_repository

    async def execute(
        self,
        query: ListarServiciosQuery,
        tenant: ContextoTenant,
    ) -> tuple[list[Servicio], int]:
        return await self.servicio_repository.listar(
            tenant.empresa_id,
            tenant.punto_emision_id,
            query,
        )


def fila_servicio(servicio: Servicio) -> dict:
    return {
        "codigo": servicio.codigo,
        "nombre": servicio.nombre,
        "descripcion": servicio.descripcion,
        "categoria": getattr(servicio.categoria, "value", servicio.categoria),
        "tipo_impuesto": getattr(servicio.tipo_impuesto, "value", servicio.tipo_impuesto),
        "precio_venta": servicio.precio_venta,
        "aplica_iva": servicio.aplica_iva,
        "peso": servicio.peso,
        "activo": servicio.activo,
        "creado_en": servicio.creado_en,
    }


class ExportarServiciosUseCase:
    """Mismas condiciones, orden y alcance de tenant que el listado; sin paginar, con tope de filas."""

    def __init__(self, servicio_repository: ServicioRepository) -> None:
        self.servicio_repository = servicio_repository

    async def execute(
        self, query: ListarServiciosQuery, tenant: ContextoTenant, usuario_id: int | None
    ) -> DatosListadoExportacion:
        pagina = replace(query, page=1, size=LIMITE_FILAS_EXPORTACION + 1)
        servicios, total = await self.servicio_repository.listar(tenant.empresa_id, tenant.punto_emision_id, pagina)
        if total > LIMITE_FILAS_EXPORTACION:
            raise ExportacionDemasiadasFilas(total)
        empresa, ruc, usuario = await self.servicio_repository.datos_encabezado(tenant.empresa_id, usuario_id)
        return DatosListadoExportacion(
            filas=[fila_servicio(servicio) for servicio in servicios], empresa=empresa, ruc=ruc, usuario=usuario
        )
