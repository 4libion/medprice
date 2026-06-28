from uuid import UUID

from sqlalchemy import ForeignKey, Integer, Numeric, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_model import BaseModel


class RawService(BaseModel):
    __tablename__ = "raw_services"

    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("parse_sources.id", ondelete="CASCADE")
    )
    catalog_service_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("service_catalog.id")
    )

    name_raw: Mapped[str] = mapped_column(String(500))
    price_raw: Mapped[str | None] = mapped_column(String(100))  # "1 500 тг" — как на сайте
    price_kzt: Mapped[float | None] = mapped_column(Numeric(12, 2))
    duration_days: Mapped[int | None] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(default=True)

    source: Mapped["ParseSource"] = relationship(back_populates="raw_services")
    catalog_service: Mapped["ServiceCatalog | None"] = relationship(back_populates="raw_services")
