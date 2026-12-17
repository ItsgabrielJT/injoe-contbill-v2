from collections.abc import Sequence
from dataclasses import replace

from app.modules.proveedores.application.dto import (
    ActualizarProveedorCommand,
    ContextoTenant,
    ListarProveedoresQuery,
    CrearProveedorCommand,
)
from app.modules.proveedores.application.ports.repositorios import (
    GeoCatalogo,
    GrupoProveedorReader,
    ProveedorRepository,
    TipoRetencionReader,
)
from app.modules.proveedores.domain.contacto import normalizar_correo, normalizar_telefono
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
    TiposRetencionExcedidos,
    TiposRetencionInvalidos,
    UbicacionInvalida,
)

MAX_TIPOS_RETENCION_PROVEEDOR = 20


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


def _limpiar_codigo(valor: str | None) -> str | None:
    if valor is None:
        return None
    return valor.strip() or None


async def _validar_ubicacion(
    geo: GeoCatalogo | None,
    provincia: str | None,
    canton: str | None,
    parroquia: str | None,
) -> None:
    """Cascada DPA: provincia existe; cantón pertenece a la provincia; parroquia pertenece al cantón."""
    if provincia is None and canton is None and parroquia is None:
        return
    if geo is None:
        raise UbicacionInvalida()
    if provincia is not None and geo.provincia(provincia) is None:
        raise UbicacionInvalida("La provincia no existe")
    if canton is not None:
        if provincia is None:
            raise UbicacionInvalida("El cantón requiere una provincia")
        encontrado = geo.canton(canton)
        if encontrado is None:
            raise UbicacionInvalida("El cantón no existe")
        if encontrado[1] != provincia:
            raise UbicacionInvalida("El cantón no pertenece a la provincia seleccionada")
    if parroquia is not None:
        if canton is None:
            raise UbicacionInvalida("La parroquia requiere un cantón")
        encontrado = geo.parroquia(parroquia)
        if encontrado is None:
            raise UbicacionInvalida("La parroquia no existe")
        if encontrado[1] != canton:
            raise UbicacionInvalida("La parroquia no pertenece al cantón seleccionado")


async def _validar_retenciones(
    reader: TipoRetencionReader | None, ids: Sequence[int], tenant: ContextoTenant
) -> list[int]:
    """Máximo 20 elementos (antes de quitar duplicados); todos deben ser tipos activos de la empresa."""
    if len(ids) > MAX_TIPOS_RETENCION_PROVEEDOR:
        raise TiposRetencionExcedidos()
    unicos = list(dict.fromkeys(ids))
    if not unicos:
        return []
    if reader is None:
        raise TiposRetencionInvalidos()
    validos = await reader.ids_validos(unicos, tenant.empresa_id)
    if any(tipo_id not in validos for tipo_id in unicos):
        raise TiposRetencionInvalidos()
    return unicos


async def _completar_nombres_ubicacion(geo: GeoCatalogo | None, proveedores: list[Proveedor]) -> None:
    if geo is None:
        return
    for item in proveedores:
        provincia = geo.provincia(item.provincia_codigo) if item.provincia_codigo else None
        canton = geo.canton(item.canton_codigo) if item.canton_codigo else None
        parroquia = geo.parroquia(item.parroquia_codigo) if item.parroquia_codigo else None
        item.provincia_nombre = provincia.nombre if provincia else None
        item.canton_nombre = canton[0].nombre if canton else None
        item.parroquia_nombre = parroquia[0].nombre if parroquia else None


class CrearProveedorUseCase:
    def __init__(
        self,
        repository: ProveedorRepository,
        grupos: GrupoProveedorReader | None = None,
        geo: GeoCatalogo | None = None,
        tipos_retencion: TipoRetencionReader | None = None,
    ) -> None:
        self.repository = repository
        self.grupos = grupos
        self.geo = geo
        self.tipos_retencion = tipos_retencion

    async def execute(self, command: CrearProveedorCommand, tenant: ContextoTenant) -> Proveedor:
        identificacion = command.identificacion.strip()
        nombres = command.nombres.strip()
        if not identificacion:
            raise IdentificacionRequerida()
        if not identificacion_valida(identificacion):
            raise IdentificacionInvalida()
        if not nombre_valido(nombres):
            raise NombreRequerido()
        telefono = normalizar_telefono(command.telefono)
        correo = normalizar_correo(command.correo)
        provincia = _limpiar_codigo(command.provincia_codigo)
        canton = _limpiar_codigo(command.canton_codigo)
        parroquia = _limpiar_codigo(command.parroquia_codigo)
        await _validar_ubicacion(self.geo, provincia, canton, parroquia)
        retenciones = await _validar_retenciones(self.tipos_retencion, command.tipos_retencion_ids, tenant)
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
                direccion=command.direccion.strip().upper() if command.direccion else None,
                telefono=telefono,
                correo=correo,
                notas=command.notas.strip() if command.notas else None,
                activo=command.activo,
                grupo_proveedor_id=command.grupo_proveedor_id,
                provincia_codigo=provincia,
                canton_codigo=canton,
                parroquia_codigo=parroquia,
                tipos_retencion_ids=retenciones,
            )
        )
        await _completar_nombres_grupo(self.grupos, [guardado], tenant)
        await _completar_nombres_ubicacion(self.geo, [guardado])
        return guardado


class ActualizarProveedorUseCase:
    def __init__(
        self,
        repository: ProveedorRepository,
        grupos: GrupoProveedorReader | None = None,
        geo: GeoCatalogo | None = None,
        tipos_retencion: TipoRetencionReader | None = None,
    ) -> None:
        self.repository = repository
        self.grupos = grupos
        self.geo = geo
        self.tipos_retencion = tipos_retencion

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
            proveedor.direccion = command.direccion.strip().upper() or None
        if command.telefono is not None:
            proveedor.telefono = normalizar_telefono(command.telefono)
        if command.correo is not None:
            proveedor.correo = normalizar_correo(command.correo)
        if command.notas is not None:
            proveedor.notas = command.notas.strip() or None
        if command.activo is not None:
            proveedor.activo = command.activo
        if command.cambiar_grupo:
            await _validar_grupo(self.grupos, command.grupo_proveedor_id, tenant)
            proveedor.grupo_proveedor_id = command.grupo_proveedor_id
        # La ubicación se valida en cascada con los valores efectivos (enviados o los ya guardados).
        enviada = command.ubicacion_enviada
        provincia = _limpiar_codigo(command.provincia_codigo) if "provincia_codigo" in enviada else proveedor.provincia_codigo
        canton = _limpiar_codigo(command.canton_codigo) if "canton_codigo" in enviada else proveedor.canton_codigo
        parroquia = _limpiar_codigo(command.parroquia_codigo) if "parroquia_codigo" in enviada else proveedor.parroquia_codigo
        if enviada:
            await _validar_ubicacion(self.geo, provincia, canton, parroquia)
            proveedor.provincia_codigo = provincia
            proveedor.canton_codigo = canton
            proveedor.parroquia_codigo = parroquia
        if command.tipos_retencion_ids is not None:
            proveedor.tipos_retencion_ids = await _validar_retenciones(
                self.tipos_retencion, command.tipos_retencion_ids, tenant
            )
        guardado = await self.repository.guardar(proveedor)
        await _completar_nombres_grupo(self.grupos, [guardado], tenant)
        await _completar_nombres_ubicacion(self.geo, [guardado])
        return guardado


class ObtenerProveedorUseCase:
    def __init__(self, repository: ProveedorRepository, grupos: GrupoProveedorReader | None = None, geo: GeoCatalogo | None = None) -> None:
        self.repository = repository
        self.grupos = grupos
        self.geo = geo

    async def execute(self, proveedor_id: int, tenant: ContextoTenant) -> Proveedor:
        proveedor = await self.repository.obtener_por_id(proveedor_id, tenant.empresa_id, tenant.punto_emision_id)
        if proveedor is None:
            raise ProveedorNoEncontrado()
        await _completar_nombres_grupo(self.grupos, [proveedor], tenant)
        await _completar_nombres_ubicacion(self.geo, [proveedor])
        return proveedor


class ListarProveedoresUseCase:
    def __init__(self, repository: ProveedorRepository, grupos: GrupoProveedorReader | None = None, geo: GeoCatalogo | None = None) -> None:
        self.repository = repository
        self.grupos = grupos
        self.geo = geo

    async def execute(self, query: ListarProveedoresQuery, tenant: ContextoTenant) -> tuple[list[Proveedor], int]:
        proveedores, total = await self.repository.listar(tenant.empresa_id, tenant.punto_emision_id, query)
        await _completar_nombres_grupo(self.grupos, proveedores, tenant)
        await _completar_nombres_ubicacion(self.geo, proveedores)
        return proveedores, total


def _resumen_retenciones(proveedor: Proveedor) -> str | None:
    if not proveedor.tipos_retencion:
        return None
    return ", ".join(f"[{item.tipo} {item.codigo_sri}] {item.porcentaje}%" for item in proveedor.tipos_retencion)


def fila_proveedor(proveedor: Proveedor) -> dict:
    return {
        "identificacion": proveedor.identificacion,
        "nombres": proveedor.nombres,
        "tipo_persona": getattr(proveedor.tipo_persona, "value", proveedor.tipo_persona),
        "razon_social": proveedor.razon_social,
        "correo": proveedor.correo,
        "telefono": proveedor.telefono,
        "direccion": proveedor.direccion,
        "provincia": proveedor.provincia_nombre,
        "canton": proveedor.canton_nombre,
        "parroquia": proveedor.parroquia_nombre,
        "retenciones": _resumen_retenciones(proveedor),
        "grupo": proveedor.grupo_proveedor_nombre,
        "activo": proveedor.activo,
        "creado_en": proveedor.creado_en,
    }


class ExportarProveedoresUseCase:
    """Mismas condiciones, orden y alcance de tenant que el listado; sin paginar, con tope de filas."""

    def __init__(self, repository: ProveedorRepository, grupos: GrupoProveedorReader | None = None, geo: GeoCatalogo | None = None) -> None:
        self.repository = repository
        self.grupos = grupos
        self.geo = geo

    async def execute(
        self, query: ListarProveedoresQuery, tenant: ContextoTenant, usuario_id: int | None
    ) -> DatosListadoExportacion:
        pagina = replace(query, page=1, size=LIMITE_FILAS_EXPORTACION + 1)
        proveedores, total = await self.repository.listar(tenant.empresa_id, tenant.punto_emision_id, pagina)
        if total > LIMITE_FILAS_EXPORTACION:
            raise ExportacionDemasiadasFilas(total)
        await _completar_nombres_grupo(self.grupos, proveedores, tenant)
        await _completar_nombres_ubicacion(self.geo, proveedores)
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
    def __init__(self, repository: ProveedorRepository, grupos: GrupoProveedorReader | None = None, geo: GeoCatalogo | None = None) -> None:
        self.repository = repository
        self.grupos = grupos
        self.geo = geo

    async def execute(self, proveedor_id: int, activo: bool, tenant: ContextoTenant) -> Proveedor:
        proveedor = await self.repository.obtener_por_id(proveedor_id, tenant.empresa_id, tenant.punto_emision_id)
        if proveedor is None:
            raise ProveedorNoEncontrado()
        proveedor.activo = activo
        guardado = await self.repository.guardar(proveedor)
        await _completar_nombres_grupo(self.grupos, [guardado], tenant)
        await _completar_nombres_ubicacion(self.geo, [guardado])
        return guardado
