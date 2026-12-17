from typing import Any, Protocol

from app.modules.catalogos.application.dto import ContextoTenant, ListarCatalogoQuery
from app.modules.catalogos.domain.entities import Catalogo, RegistroCatalogo, SustentoTributario


class CatalogoRepository(Protocol):
    async def listar(
        self,
        catalogo: Catalogo,
        tenant: ContextoTenant,
        query: ListarCatalogoQuery,
        incluir_eliminados: bool = False,
    ) -> tuple[list[RegistroCatalogo], int]: ...

    async def obtener(
        self,
        catalogo: Catalogo,
        registro_id: int,
        tenant: ContextoTenant,
        incluir_eliminados: bool = False,
    ) -> RegistroCatalogo | None: ...

    async def existe_clave(
        self,
        catalogo: Catalogo,
        clave: dict[str, Any],
        tenant: ContextoTenant,
        excluir_id: int | None,
    ) -> bool: ...

    async def forma_pago_sri_activa(self, forma_pago_sri_id: int) -> bool: ...

    async def en_uso(self, catalogo: Catalogo, registro_id: int, tenant: ContextoTenant) -> bool: ...

    async def crear(
        self,
        catalogo: Catalogo,
        tenant: ContextoTenant,
        valores: dict[str, Any],
        activo: bool,
    ) -> RegistroCatalogo: ...

    async def actualizar(
        self,
        catalogo: Catalogo,
        registro_id: int,
        tenant: ContextoTenant,
        valores: dict[str, Any],
    ) -> RegistroCatalogo: ...

    async def cambiar_activo(
        self,
        catalogo: Catalogo,
        registro_id: int,
        tenant: ContextoTenant,
        activo: bool,
    ) -> RegistroCatalogo: ...

    async def eliminar(self, catalogo: Catalogo, registro_id: int, tenant: ContextoTenant) -> None: ...

    async def nombres(self, catalogo: Catalogo, ids: list[int], tenant: ContextoTenant) -> dict[int, str]: ...

    async def datos_encabezado(self, tenant: ContextoTenant) -> tuple[str, str | None, str | None, bytes | None]: ...


class SustentoRepository(Protocol):
    async def listar_sustentos(self, query: ListarCatalogoQuery) -> tuple[list[SustentoTributario], int]: ...

    async def obtener_sustento(self, sustento_id: int) -> SustentoTributario | None: ...
