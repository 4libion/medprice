from uuid import UUID

from sqlalchemy import select

from app.models.raw_service import RawService
from app.repositories.base import BaseRepository


class RawServiceRepository(BaseRepository[RawService]):
    model = RawService

    async def get_by_source(self, source_id: UUID) -> list[RawService]:
        result = await self.session.execute(
            select(RawService).where(RawService.source_id == source_id)
        )
        return list(result.scalars().all())

    async def get_unmatched(self, limit: int = 100) -> list[RawService]:
        """Услуги ещё не привязанные к справочнику."""
        result = await self.session.execute(
            select(RawService).where(RawService.catalog_service_id.is_(None)).limit(limit)
        )
        return list(result.scalars().all())

    async def exists(self, source_id: UUID, name_raw: str) -> bool:
        """Проверка дубликата перед вставкой — дедупликация."""
        result = await self.session.execute(
            select(RawService.id).where(
                RawService.source_id == source_id,
                RawService.name_raw == name_raw,
            )
        )
        return result.scalar_one_or_none() is not None
