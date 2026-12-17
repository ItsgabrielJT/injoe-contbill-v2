from dataclasses import replace

from app.modules.proveedores.application.dto import (
    ActualizarProveedorCommand,
    ContextoTenant,
    ListarProveedoresQuery,
    CrearProveedorCommand,
)
from app.modules.proveedores.application.ports.repositorios import GrupoProveedorReader, ProveedorRepository
from app.modules.proveedores.domain.entities import Proveedor, identificacion_valida, nombre_valido
from app.shared.application.exportacion import (
    LIMITE_FILAS_EXPORTACION,
    DatosListadoExportacion,
    ExportacionDemasiadasFilas,
)
from app.modules.proveedores.domain.exceptions import (
    GrupoProveedorInvalido,
    IdentificacionDuplicada,
    IdentificacionInvalida,
    IdentificacionRequerida,
    NombreRequerido,
    ProveedorNoEncontrado,
    RecursoEnUso,
)


async def _validar_grupo(grupos: GrupoProveedorReader | None, grupo_id: int | None, tenant: ContextoTenant) -> None:
    """Falla cerrado: si llega un grupo y no hay lector, o el grupo no es del tenant, se rechaza."""
    if grupo_id is None:
        return
    if grupos is None:
        raise GrupoProveedorInvalido()
    nombres = await grupos.nombres_por_id([grupo_id], tenant.empresa_id, tenant.punto_emision_id)
    if grupo_id not in nombres:
        raise GrupoProveedorInvalido()


async def _completar_nombres_grupo(
    grupos: GrupoProveedorReader | None, proveedores: list[Proveedor], tenant: ContextoTenant
) -> None:
    if grupos is None:
        return
    ids = sorted({item.grupo_proveedor_id for item in proveedores if item.grupo_proveedor_id is not None})
    if not ids:
        return
    nombres = await grupos.nombres_por_id(ids, tenant.empresa_id, tenant.punto_emision_id)
    for item in proveedores:
        item.grupo_proveedor_nombre = nombres.get(item.grupo_proveedor_id) if item.grupo_proveedor_id else None


class CrearProveedorUseCase:
    def __init__(self, repository: ProveedorRepository, grupos: GrupoProveedorReader | None = None) -> None:
        self.repository = repository
        self.grupos = grupos

    async def execute(self, command: CrearProveedorCommand, tenant: ContextoTenant) -> Proveedor:
        identificacion = command.identificacion.strip()
        nombres = command.nombres.strip()
        if not identificacion:
            raise IdentificacionRequerida()
        if not identificacion_valida(identificacion):
            raise IdentificacionInvalida()
        if not nombre_valido(nombres):
            raise NombreRequerido()
        existente = await self.repository.obtener_por_identificacion(
            identificacion, tenant.empresa_id, tenant.punto_emision_id
        )
        if existente:
            raise IdentificacionDuplicada()
        await _validar_grupo(self.grupos, command.grupo_proveedor_id, tenant)
        guardado = await self.repository.guardar(
            Proveedor(
                id=None,
                empresa_id=tenant.empresa_id,
                punto_emision_id=tenant.punto_emision_id,
                identificacion=identificacion,
                nombres=nombres,
                tipo_persona=command.tipo_persona,
                razon_social=command.razon_social.strip() if command.razon_social else None,
                direccion=command.direccion.strip() if command.direccion else None,
                telefono=command.telefono.strip() if command.telefono else None,
                correo=command.correo.strip() if command.correo else None,
                direccion_fiscal=command.direccion_fiscal.strip() if command.direccion_fiscal else None,
                telefono_fiscal=command.telefono_fiscal.strip() if command.telefono_fiscal else None,
                correo_fiscal=command.correo_fiscal.strip() if command.correo_fiscal else None,
                notas=command.notas.strip() if command.notas else None,
                activo=command.activo,
                grupo_proveedor_id=command.grupo_proveedor_id,
            )
        )
        await _completar_nombres_grupo(self.grupos, [guardado], tenant)
        return guardado


class ActualizarProveedorUseCase:
    def __init__(self, repository: ProveedorRepository, grupos: GrupoProveedorReader | None = None) -> None:
        self.repository = repository
        self.grupos = grupos

    async def execute(self, command: ActualizarProveedorCommand, tenant: ContextoTenant) -> Proveedor:
        proveedor = await self.repository.obtener_por_id(command.proveedor_id, tenant.empresa_id, tenant.punto_emision_id)
        if proveedor is None:
            raise ProveedorNoEncontrado()
        if command.identificacion is not None:
            identificacion = command.identificacion.strip()
            if not identificacion_valida(identificacion):
                raise IdentificacionInvalida()
            duplicado = await self.repository.obtener_por_identificacion(
                identificacion, tenant.empresa_id, tenant.punto_emision_id
            )
            if duplicado and duplicado.id != proveedor.id:
                raise IdentificacionDuplicada()
            proveedor.identificacion = identificacion
        if command.nombres is not None:
            if not nombre_valido(command.nombres):
                raise NombreRequerido()
            proveedor.nombres = command.nombres.strip()
        if command.tipo_persona is not None:
            proveedor.tipo_persona = command.tipo_persona
        if command.razon_social is not None:
            proveedor.razon_social = command.razon_social.strip() or None
        if command.direccion is not None:
            proveedor.direccion = command.direccion.strip() or None
        if command.telefono is not None:
            proveedor.telefono = command.telefono.strip() or None
        if command.correo is not None:
            proveedor.correo = command.correo.strip() or None
        if command.direccion_fiscal is not None:
            proveedor.direccion_fiscal = command.direccion_fiscal.strip() or None
        if command.telefono_fiscal is not None:
            proveedor.telefono_fiscal = command.telefono_fiscal.strip() or None
        if command.correo_fiscal is not None:
            proveedor.correo_fiscal = command.correo_fiscal.strip() or None
        if command.notas is not None:
            proveedor.notas = command.notas.strip() or None
        if command.activo is not None:
            proveedor.activo = command.activo
        if command.cambiar_grupo:
            await _validar_grupo(self.grupos, command.grupo_proveedor_id, tenant)
            proveedor.grupo_proveedor_id = command.grupo_proveedor_id
        guardado = await self.repository.guardar(proveedor)
        await _completar_nombres_grupo(self.grupos, [guardado], tenant)
        return guardado


class ObtenerProveedorUseCase:
    def __init__(self, repository: ProveedorRepository, grupos: GrupoProveedorReader | None = None) -> None:
        self.repository = repository
        self.grupos = grupos

    async def execute(self, proveedor_id: int, tenant: ContextoTenant) -> Proveedor:
        proveedor = await self.repository.obtener_por_id(proveedor_id, tenant.empresa_id, tenant.punto_emision_id)
        if proveedor is None:
            raise ProveedorNoEncontrado()
        await _completar_nombres_grupo(self.grupos, [proveedor], tenant)
        return proveedor


class ListarProveedoresUseCase:
    def __init__(self, repository: ProveedorRepository, grupos: GrupoProveedorReader | None = None) -> None:
        self.repository = repository
        self.grupos = grupos

    async def execute(self, query: ListarProveedoresQuery, tenant: ContextoTenant) -> tuple[list[Proveedor], int]:
        proveedores, total = await self.repository.listar(tenant.empresa_id, tenant.punto_emision_id, query)
        await _completar_nombres_grupo(self.grupos, proveedores, tenant)
        return proveedores, total


def fila_proveedor(proveedor: Proveedor) -> dict:
    return {
        "identificacion": proveedor.identificacion,
        "nombres": proveedor.nombres,
        "tipo_persona": getattr(proveedor.tipo_persona, "value", proveedor.tipo_persona),
        "razon_social": proveedor.razon_social,
        "correo": proveedor.correo,
        "telefono": proveedor.telefono,
        "direccion": proveedor.direccion,
        "grupo": proveedor.grupo_proveedor_nombre,
        "activo": proveedor.activo,
        "creado_en": proveedor.creado_en,
    }


class ExportarProveedoresUseCase:
    """Mismas condiciones, orden y alcance de tenant que el listado; sin paginar, con tope de filas."""

    def __init__(self, repository: ProveedorRepository, grupos: GrupoProveedorReader | None = None) -> None:
        self.repository = repository
        self.grupos = grupos

    async def execute(
        self, query: ListarProveedoresQuery, tenant: ContextoTenant, usuario_id: int | None
    ) -> DatosListadoExportacion:
        pagina = replace(query, page=1, size=LIMITE_FILAS_EXPORTACION + 1)
        proveedores, total = await self.repository.listar(tenant.empresa_id, tenant.punto_emision_id, pagina)
        if total > LIMITE_FILAS_EXPORTACION:
            raise ExportacionDemasiadasFilas(total)
        await _completar_nombres_grupo(self.grupos, proveedores, tenant)
        empresa, ruc, usuario = await self.repository.datos_encabezado(tenant.empresa_id, usuario_id)
        return DatosListadoExportacion(
            filas=[fila_proveedor(proveedor) for proveedor in proveedores], empresa=empresa, ruc=ruc, usuario=usuario
        )


class EliminarProveedorUseCase:
    def __init__(self, repository: ProveedorRepository) -> None:
        self.repository = repository

    async def execute(self, proveedor_id: int, tenant: ContextoTenant) -> None:
        proveedor = await self.repository.obtener_por_id(proveedor_id, tenant.empresa_id, tenant.punto_emision_id)
        if proveedor is None:
            raise ProveedorNoEncontrado()
        if await self.repository.esta_en_uso(proveedor_id):
            raise RecursoEnUso()
        await self.repository.eliminar(proveedor_id, tenant.empresa_id, tenant.punto_emision_id)


class CambiarEstadoProveedorUseCase:
    def __init__(self, repository: ProveedorRepository, grupos: GrupoProveedorReader | None = None) -> None:
        self.repository = repository
        self.grupos = grupos

    async def execute(self, proveedor_id: int, activo: bool, tenant: ContextoTenant) -> Proveedor:
        proveedor = await self.repository.obtener_por_id(proveedor_id, tenant.empresa_id, tenant.punto_emision_id)
        if proveedor is None:
            raise ProveedorNoEncontrado()
        proveedor.activo = activo
        guardado = await self.repository.guardar(proveedor)
        await _completar_nombres_grupo(self.grupos, [guardado], tenant)
        return guardado
