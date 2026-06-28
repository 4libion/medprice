from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_model import BaseModel


class ParseSource(BaseModel):
    __tablename__ = "parse_sources"

    clinic_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("clinics.id", ondelete="CASCADE")
    )
    url: Mapped[str] = mapped_column(String(500))
    parser_key: Mapped[str] = mapped_column(String(100))  # "kdl", "invitro", "helix"
    format: Mapped[str] = mapped_column(String(20))  # "html", "pdf", "excel"
    is_active: Mapped[bool] = mapped_column(default=True)
    last_parsed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    clinic: Mapped["Clinic"] = relationship(back_populates="sources")
    raw_services: Mapped[list["RawService"]] = relationship(back_populates="source")
