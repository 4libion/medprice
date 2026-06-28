from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.parse_source import ParseSource
from app.repositories.raw_service import RawServiceRepository
from app.services.normalization_service import NormalizationService
from app.services.price_service import PriceService


class ParserService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.raw_repo = RawServiceRepository(session)
        self.normalization_svc = NormalizationService(session)
        self.price_svc = PriceService(session)

    async def process_parsed_item(
        self,
        source: ParseSource,
        name_raw: str,
        price_kzt: float | None,
        price_raw: str | None = None,
        duration_days: int | None = None,
    ) -> None:
        """
        Вызывается парсером для каждой спарсенной строки прайса.
        1. Дедупликация
        2. Сохранение raw
        3. Нормализация
        4. Если нормализовано — сохранение цены с историей
        """
        # Дедупликация
        already_exists = await self.raw_repo.exists(source.id, name_raw)
        if already_exists:
            return

        # Сохраняем raw
        raw_service = await self.raw_repo.create(
            source_id=source.id,
            name_raw=name_raw,
            price_raw=price_raw,
            price_kzt=price_kzt,
            duration_days=duration_days,
        )
        await self.session.commit()

        # Нормализация
        matched = await self.normalization_svc.match(raw_service.id, name_raw)

        # Если нашли соответствие и есть цена — сохраняем в prices
        if matched and price_kzt is not None:
            raw_service = await self.raw_repo.get_by_id(raw_service.id)
            await self.price_svc.save_price(
                clinic_id=source.clinic_id,
                catalog_service_id=raw_service.catalog_service_id,
                raw_service_id=raw_service.id,
                price_kzt=price_kzt,
            )

    async def mark_source_parsed(self, source: ParseSource) -> None:
        """Обновляем last_parsed_at после успешного прохода."""
        source.last_parsed_at = datetime.now(UTC)
        self.session.add(source)
        await self.session.commit()
