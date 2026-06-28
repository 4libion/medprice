from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.clinic import ClinicRepository
from app.repositories.price import PriceRepository
from app.repositories.raw_service import RawServiceRepository


class PriceService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.price_repo = PriceRepository(session)
        self.raw_repo = RawServiceRepository(session)
        self.clinic_repo = ClinicRepository(session)

    async def save_price(
        self,
        clinic_id: UUID,
        catalog_service_id: UUID,
        raw_service_id: UUID,
        price_kzt: float,
    ) -> None:
        """
        Сохраняет новую цену с историей:
        1. Старая актуальная цена → is_current=False
        2. Новая запись → is_current=True
        """
        await self.price_repo.deactivate_clinic_service_price(clinic_id, catalog_service_id)
        await self.price_repo.create(
            clinic_id=clinic_id,
            catalog_service_id=catalog_service_id,
            raw_service_id=raw_service_id,
            price_kzt=price_kzt,
            parsed_at=datetime.now(UTC),
            is_current=True,
        )
        await self.session.commit()

    async def get_prices_for_service(self, catalog_service_id: UUID) -> list[dict]:
        """Актуальные цены на услугу по всем клиникам — для выдачи в UI."""
        prices = await self.price_repo.get_current_prices(catalog_service_id)
        result = []
        for price in prices:
            clinic = await self.clinic_repo.get_by_id(price.clinic_id)
            result.append(
                {
                    "clinic_id": price.clinic_id,
                    "clinic_name": clinic.name if clinic else None,
                    "city": clinic.city if clinic else None,
                    "price_kzt": float(price.price_kzt),
                    "parsed_at": price.parsed_at.isoformat(),
                }
            )
        # Сортировка по цене
        return sorted(result, key=lambda x: x["price_kzt"])
