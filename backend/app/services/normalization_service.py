from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.service_catalog import ServiceCatalog
from app.models.service_synonym import ServiceSynonym
from app.models.unmatched_service import UnmatchedService
from app.repositories.raw_service import RawServiceRepository
from app.repositories.service_catalog import ServiceCatalogRepository


class NormalizationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.catalog_repo = ServiceCatalogRepository(session)
        self.raw_repo = RawServiceRepository(session)

    async def match(self, raw_service_id, name_raw: str) -> bool:
        """
        Привязывает raw_service к справочнику.
        Стратегии (по порядку):
        1. Точное совпадение по синониму
        2. name_raw содержит синоним (substring)
        3. Синоним содержится в name_raw (reverse substring)
        Если ничего — в unmatched queue.
        """
        raw_service = await self.raw_repo.get_by_id(raw_service_id)
        if not raw_service:
            return False

        catalog_service = await self._match_exact(name_raw) or await self._match_substring(name_raw)

        if catalog_service:
            raw_service.catalog_service_id = catalog_service.id
            self.session.add(raw_service)
            await self.session.flush()
            await self.session.commit()
            return True

        await self._add_to_unmatched(raw_service_id, reason="No synonym match")
        return False

    async def _match_exact(self, name_raw: str):
        """Точное совпадение синонима (case-insensitive)."""
        result = await self.session.execute(
            select(ServiceCatalog)
            .join(ServiceSynonym, ServiceSynonym.service_id == ServiceCatalog.id)
            .where(ServiceSynonym.synonym.ilike(name_raw))
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def _match_substring(self, name_raw: str):
        """
        Ищем синоним который ВХОДИТ в name_raw.
        Например: name_raw = 'Общий анализ крови (ОАК без СОЭ)'
        синоним = 'ОАК' → совпадение.

        Берём синоним с наибольшей длиной (самый специфичный).
        """
        name_lower = name_raw.lower()

        # Загружаем все синонимы с их service_id
        # Фильтруем на Python — синонимов ~200, это быстро
        result = await self.session.execute(
            select(ServiceSynonym.synonym, ServiceSynonym.service_id)
        )
        rows = result.all()

        best = None
        best_len = 0
        for syn, svc_id in rows:
            if not syn or len(syn) < 3:
                continue
            syn_lower = syn.lower()
            # Синоним входит в название raw
            if syn_lower in name_lower:
                if len(syn) > best_len:
                    best_len = len(syn)
                    best = svc_id

        if not best:
            return None

        result = await self.session.execute(select(ServiceCatalog).where(ServiceCatalog.id == best))
        return result.scalar_one_or_none()

    async def _add_to_unmatched(self, raw_service_id, reason: str) -> None:
        result = await self.session.execute(
            select(UnmatchedService).where(UnmatchedService.raw_service_id == raw_service_id)
        )
        if result.scalar_one_or_none():
            return

        unmatched = UnmatchedService(
            raw_service_id=raw_service_id,
            reason=reason,
            is_resolved=False,
        )
        self.session.add(unmatched)
        await self.session.flush()
        await self.session.commit()
