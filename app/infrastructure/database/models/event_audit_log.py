import enum
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import DateTime, Enum, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.database.connection import Base


class EventSourceEnum(str, enum.Enum):
    CORE = "core"
    GITHUB = "github"
    GITLAB = "gitlab"
    AUTH = "auth"


class EventStatusEnum(str, enum.Enum):
    QUEUED = "queued"
    PROCESSED = "processed"
    DISPATCHED = "dispatched"
    FAILED = "failed"


class EventAuditLog(Base):
    __tablename__ = "event_audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    event_type: Mapped[str] = mapped_column(String(100), nullable=False, index=True)

    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    team_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )

    source: Mapped[EventSourceEnum] = mapped_column(
        Enum(EventSourceEnum),
        default=EventSourceEnum.CORE,
        nullable=False,
    )

    payload: Mapped[Dict[str, Any]] = mapped_column(JSONB, default=dict, nullable=False)

    status: Mapped[EventStatusEnum] = mapped_column(
        Enum(EventStatusEnum),
        default=EventStatusEnum.QUEUED,
        nullable=False,
        index=True,
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
