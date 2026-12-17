from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.catalogos.infrastructure.persistence.models import TipoRetencionModel


class SqlAlchemyTipoRetencionReader:
    """Lee tipos de retención activos y no eliminados de la empresa (catálogo de catalogos)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def ids_validos(self, ids: list[int], empresa_id: int) -> set[int]:
        if not ids:
            return set()
        result = await self.session.execute(
            select(TipoRetencionModel.id).where(
                TipoRetencionModel.id.in_(set(ids)),
                TipoRetencionModel.empresa_id == empresa_id,
                TipoRetencionModel.activo.is_(True),
                TipoRetencionModel.eliminado_en.is_(None),
            )
        )
        return set(result.scalars().all())
