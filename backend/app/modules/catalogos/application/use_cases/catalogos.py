from dataclasses import replace
from typing import Any

from app.modules.catalogos.application.dto import ContextoTenant, DatosExportacion, ListarCatalogoQuery
from app.modules.catalogos.application.ports.repositorios import CatalogoRepository, SustentoRepository
from app.modules.catalogos.domain import reglas
from app.modules.catalogos.domain.entities import Catalogo, RegistroCatalogo, SustentoTributario
from app.modules.catalogos.domain.exceptions import (
    DatosInvalidos,
    RegistroDuplicado,
    RegistroEnUso,
    RegistroNoEncontrado,
    ReferenciaInvalida,
)


async def _validar_referencias(
    repository: CatalogoRepository, catalogo: Catalogo, valores: dict[str, Any], tenant: ContextoTenant
) -> None:
    if catalogo is Catalogo.CUENTAS_BANCARIAS:
        banco = await repository.obtener(Catalogo.BANCOS, valores["banco_id"], tenant)
        if banco is None:
            raise ReferenciaInvalida("El banco no existe en este punto de emisión")
    if catalogo is Catalogo.FORMAS_PAGO:
        if not await repository.forma_pago_sri_activa(valores["forma_pago_sri_id"]):
            raise ReferenciaInvalida("La forma de pago SRI no existe")


async def _validar_unicidad(
    repository: CatalogoRepository,
    catalogo: Catalogo,
    valores: dict[str, Any],
    tenant: ContextoTenant,
    excluir_id: int | None,
) -> None:
    clave = reglas.clave_unica(catalogo, valores)
    if clave and await repository.existe_clave(catalogo, clave, tenant, excluir_id):
        raise RegistroDuplicado()


async def _obtener_o_fallar(
    repository: CatalogoRepository, catalogo: Catalogo, registro_id: int, tenant: ContextoTenant
) -> RegistroCatalogo:
    registro = await repository.obtener(catalogo, registro_id, tenant)
    if registro is None:
        raise RegistroNoEncontrado()
    return registro


class ListarCatalogoUseCase:
    def __init__(self, repository: CatalogoRepository) -> None:
        self.repository = repository

    async def execute(
        self, catalogo: Catalogo, query: ListarCatalogoQuery, tenant: ContextoTenant
    ) -> tuple[list[RegistroCatalogo], int]:
        return await self.repository.listar(catalogo, tenant, query)


MAX_FILAS_EXPORTACION = 5000


class ExportarCatalogoUseCase:
    """Filas del listado con los mismos filtros y orden, con tope de filas y datos del encabezado."""

    def __init__(self, repository: CatalogoRepository) -> None:
        self.repository = repository

    async def execute(self, catalogo: Catalogo, query: ListarCatalogoQuery, tenant: ContextoTenant) -> DatosExportacion:
        pagina = replace(query, page=1, size=MAX_FILAS_EXPORTACION + 1)
        registros, total = await self.repository.listar(catalogo, tenant, pagina)
        if total > MAX_FILAS_EXPORTACION:
            raise DatosInvalidos(
                f"Demasiadas filas para exportar ({total}): el máximo es {MAX_FILAS_EXPORTACION}. Aplique filtros."
            )
        empresa, ruc, usuario, logo = await self.repository.datos_encabezado(tenant)
        return DatosExportacion(registros=registros, empresa=empresa, ruc=ruc, usuario=usuario, logo=logo)


class ListarAuditoriaCatalogoUseCase:
    def __init__(self, repository: CatalogoRepository) -> None:
        self.repository = repository

    async def execute(
        self, catalogo: Catalogo, query: ListarCatalogoQuery, tenant: ContextoTenant
    ) -> tuple[list[RegistroCatalogo], int]:
        return await self.repository.listar(catalogo, tenant, query, incluir_eliminados=True)


class ObtenerCatalogoUseCase:
    def __init__(self, repository: CatalogoRepository) -> None:
        self.repository = repository

    async def execute(self, catalogo: Catalogo, registro_id: int, tenant: ContextoTenant) -> RegistroCatalogo:
        return await _obtener_o_fallar(self.repository, catalogo, registro_id, tenant)


class CrearCatalogoUseCase:
    def __init__(self, repository: CatalogoRepository) -> None:
        self.repository = repository

    async def execute(self, catalogo: Catalogo, datos: dict[str, Any], tenant: ContextoTenant) -> RegistroCatalogo:
        activo = datos.get("activo")
        activo = True if activo is None else bool(activo)
        valores = reglas.normalizar(catalogo, datos)
        await _validar_referencias(self.repository, catalogo, valores, tenant)
        await _validar_unicidad(self.repository, catalogo, valores, tenant, None)
        return await self.repository.crear(catalogo, tenant, valores, activo)


class ActualizarCatalogoUseCase:
    def __init__(self, repository: CatalogoRepository) -> None:
        self.repository = repository

    async def execute(
        self, catalogo: Catalogo, registro_id: int, datos: dict[str, Any], tenant: ContextoTenant
    ) -> RegistroCatalogo:
        actual = await _obtener_o_fallar(self.repository, catalogo, registro_id, tenant)
        editables = reglas.CAMPOS_EDITABLES[catalogo]
        base = {campo: actual.valores[campo] for campo in editables}
        cambios = {campo: valor for campo, valor in datos.items() if campo in editables and valor is not None}
        valores = reglas.normalizar(catalogo, {**base, **cambios})
        if (
            catalogo is Catalogo.FORMAS_PAGO
            and actual.valores["es_sistema"]
            and reglas.cambia_campos_protegidos_forma_sistema(actual.valores, valores)
        ):
            raise DatosInvalidos("Forma de pago del sistema: solo se puede editar el nombre y la descripción")
        await _validar_referencias(self.repository, catalogo, valores, tenant)
        await _validar_unicidad(self.repository, catalogo, valores, tenant, registro_id)
        return await self.repository.actualizar(catalogo, registro_id, tenant, valores)


class CambiarEstadoCatalogoUseCase:
    def __init__(self, repository: CatalogoRepository) -> None:
        self.repository = repository

    async def execute(
        self, catalogo: Catalogo, registro_id: int, activo: bool, tenant: ContextoTenant
    ) -> RegistroCatalogo:
        actual = await _obtener_o_fallar(self.repository, catalogo, registro_id, tenant)
        if catalogo is Catalogo.FORMAS_PAGO and actual.valores["es_sistema"] and not activo:
            raise DatosInvalidos("Forma de pago del sistema: no se puede desactivar")
        return await self.repository.cambiar_activo(catalogo, registro_id, tenant, activo)


class EliminarCatalogoUseCase:
    def __init__(self, repository: CatalogoRepository) -> None:
        self.repository = repository

    async def execute(self, catalogo: Catalogo, registro_id: int, tenant: ContextoTenant) -> None:
        actual = await _obtener_o_fallar(self.repository, catalogo, registro_id, tenant)
        if catalogo is Catalogo.FORMAS_PAGO and actual.valores["es_sistema"]:
            raise DatosInvalidos("Forma de pago del sistema: no se puede eliminar")
        if await self.repository.en_uso(catalogo, registro_id, tenant):
            raise RegistroEnUso()
        await self.repository.eliminar(catalogo, registro_id, tenant)


class ListarSustentosUseCase:
    def __init__(self, repository: SustentoRepository) -> None:
        self.repository = repository

    async def execute(self, query: ListarCatalogoQuery) -> tuple[list[SustentoTributario], int]:
        return await self.repository.listar_sustentos(query)


class ObtenerSustentoUseCase:
    def __init__(self, repository: SustentoRepository) -> None:
        self.repository = repository

    async def execute(self, sustento_id: int) -> SustentoTributario:
        sustento = await self.repository.obtener_sustento(sustento_id)
        if sustento is None:
            raise RegistroNoEncontrado("Sustento tributario no encontrado")
        return sustento
