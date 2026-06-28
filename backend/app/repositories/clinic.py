from sqlalchemy import select

from app.models.clinic import Clinic
from app.repositories.base import BaseRepository


class ClinicRepository(BaseRepository[Clinic]):
    model = Clinic

    async def get_by_slug(self, slug: str) -> Clinic | None:
        result = await self.session.execute(select(Clinic).where(Clinic.slug == slug))
        return result.scalar_one_or_none()

    async def get_by_city(self, city: str) -> list[Clinic]:
        result = await self.session.execute(
            select(Clinic).where(Clinic.city == city, Clinic.is_active.is_(True))
        )
        return list(result.scalars().all())
