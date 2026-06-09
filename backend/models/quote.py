import uuid
from datetime import datetime
from sqlalchemy import String, Text, DateTime, Numeric, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID, JSONB
from database import Base


class Quote(Base):
    __tablename__ = "quotes"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    client_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("clients.id")
    )
    quote_number: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String, default="draft")  # draft, sent, accepted, refused
    items: Mapped[dict] = mapped_column(JSONB, nullable=False)
    total_ht: Mapped[float | None] = mapped_column(Numeric(10, 2))
    tva: Mapped[float] = mapped_column(Numeric(5, 2), default=20)
    total_ttc: Mapped[float | None] = mapped_column(Numeric(10, 2))
    pdf_drive_url: Mapped[str | None] = mapped_column(String)
    prompt_origin: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )
