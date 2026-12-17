from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalogos.public import obtener_nombres_grupos_proveedor


class SqlAlchemyGrupoProveedorReader:
    """Adaptador: lee nombres de grupos de proveedor a través de la API pública de catálogos."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def nombres_por_id(self, grupo_ids: list[int], empresa_id: int, punto_emision_id: int) -> dict[int, str]:
        return await obtener_nombres_grupos_proveedor(self.session, empresa_id, punto_emision_id, grupo_ids)
