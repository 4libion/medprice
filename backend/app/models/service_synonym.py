from uuid import UUID

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_model import BaseModel


class ServiceSynonym(BaseModel):
    __tablename__ = "service_synonyms"

    service_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("service_catalog.id", ondelete="CASCADE")
    )
    synonym: Mapped[str] = mapped_column(String(255), unique=True, index=True)

    service: Mapped["ServiceCatalog"] = relationship(back_populates="synonyms")
