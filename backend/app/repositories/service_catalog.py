from sqlalchemy import select

from app.models.service_catalog import ServiceCatalog
from app.models.service_synonym import ServiceSynonym
from app.repositories.base import BaseRepository


class ServiceCatalogRepository(BaseRepository[ServiceCatalog]):
    model = ServiceCatalog

    async def get_by_slug(self, slug: str) -> ServiceCatalog | None:
        result = await self.session.execute(
            select(ServiceCatalog).where(ServiceCatalog.slug == slug)
        )
        return result.scalar_one_or_none()

    async def search_by_name(self, query: str, limit: int = 10) -> list[ServiceCatalog]:
        """Поиск по названию — для автодополнения в UI."""
        result = await self.session.execute(
            select(ServiceCatalog)
            .where(
                ServiceCatalog.name.ilike(f"%{query}%"),
                ServiceCatalog.is_active.is_(True),
            )
            .limit(limit)
        )
        return list(result.scalars().all())

    async def find_by_synonym(self, synonym: str) -> ServiceCatalog | None:
        """Поиск нормализованной услуги по синониму — для матчинга при парсинге."""
        result = await self.session.execute(
            select(ServiceCatalog)
            .join(ServiceSynonym, ServiceSynonym.service_id == ServiceCatalog.id)
            .where(ServiceSynonym.synonym.ilike(synonym))
        )
        return result.scalar_one_or_none()
