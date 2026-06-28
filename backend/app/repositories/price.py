from uuid import UUID

from sqlalchemy import select

from app.models.price import Price
from app.repositories.base import BaseRepository


class PriceRepository(BaseRepository[Price]):
    model = Price

    async def get_current_prices(self, catalog_service_id: UUID) -> list[Price]:
        """Актуальные цены по всем клиникам для одной услуги."""
        result = await self.session.execute(
            select(Price).where(
                Price.catalog_service_id == catalog_service_id,
                Price.is_current.is_(True),
            )
        )
        return list(result.scalars().all())

    async def deactivate_clinic_service_price(
        self, clinic_id: UUID, catalog_service_id: UUID
    ) -> None:
        """Помечаем старую цену неактуальной перед вставкой новой."""
        result = await self.session.execute(
            select(Price).where(
                Price.clinic_id == clinic_id,
                Price.catalog_service_id == catalog_service_id,
                Price.is_current.is_(True),
            )
        )
        for price in result.scalars().all():
            price.is_current = False
            self.session.add(price)
        await self.session.flush()
