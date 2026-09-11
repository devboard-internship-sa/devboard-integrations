import enum
import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Enum, Index, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class WebhookProviderEnum(str, enum.Enum):
    GITHUB = "github"
    GITLAB = "gitlab"


class InboundWebhook(Base):
    __tablename__ = "inbound_webhooks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    team_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), nullable=True, index=True
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, index=True
    )

    provider: Mapped[WebhookProviderEnum] = mapped_column(
        Enum(WebhookProviderEnum), default=WebhookProviderEnum.GITHUB, nullable=False
    )

    secret_token: Mapped[str] = mapped_column(String(255), nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        Index(
            "uq_inbound_webhooks_project_provider_active",
            "project_id",
            "provider",
            unique=True,
            postgresql_where=(is_active.is_(True)),
        ),
    )
