from uuid import UUID

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_model import BaseModel


class ServiceCatalog(BaseModel):
    __tablename__ = "service_catalog"

    name: Mapped[str] = mapped_column(String(255), unique=True)
    slug: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    category_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("service_categories.id")
    )
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True)

    category: Mapped["ServiceCategory"] = relationship(back_populates="services")
    synonyms: Mapped[list["ServiceSynonym"]] = relationship(back_populates="service")
    raw_services: Mapped[list["RawService"]] = relationship(back_populates="catalog_service")
    prices: Mapped[list["Price"]] = relationship(back_populates="catalog_service")
