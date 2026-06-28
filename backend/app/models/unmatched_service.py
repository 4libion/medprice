from uuid import UUID

from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_model import BaseModel


class UnmatchedService(BaseModel):
    __tablename__ = "unmatched_services"

    raw_service_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("raw_services.id", ondelete="CASCADE"),
        unique=True,
    )
    reason: Mapped[str | None] = mapped_column(Text)
    is_resolved: Mapped[bool] = mapped_column(default=False)
    resolved_to_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("service_catalog.id")
    )

    raw_service: Mapped["RawService"] = relationship()
