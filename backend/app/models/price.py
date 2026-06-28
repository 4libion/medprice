from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_model import BaseModel


class Price(BaseModel):
    __tablename__ = "prices"

    clinic_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("clinics.id", ondelete="CASCADE")
    )
    catalog_service_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("service_catalog.id")
    )
    raw_service_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("raw_services.id")
    )

    price_kzt: Mapped[float] = mapped_column(Numeric(12, 2))
    parsed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    clinic: Mapped["Clinic"] = relationship(back_populates="prices")
    catalog_service: Mapped["ServiceCatalog"] = relationship(back_populates="prices")
