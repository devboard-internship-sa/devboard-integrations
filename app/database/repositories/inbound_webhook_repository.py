import uuid
from datetime import datetime, timezone
from typing import List, Optional, Tuple

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.database.models import InboundWebhook, WebhookProviderEnum


class InboundWebhookRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, webhook_id: uuid.UUID) -> Optional[InboundWebhook]:
        """Fetch a webhook configuration by its primary key ID."""
        query = select(InboundWebhook).where(InboundWebhook.id == webhook_id)
        return self.db.execute(query).scalars().first()

    def get_filtered_webhooks(
        self,
        project_id: Optional[uuid.UUID] = None,
        team_id: Optional[uuid.UUID] = None,
        provider: Optional[WebhookProviderEnum] = None,
        is_active: Optional[bool] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[List[InboundWebhook], int]:
        """Fetch paginated webhook configurations with optional filtering."""
        query = select(InboundWebhook)
        if project_id is not None:
            query = query.where(InboundWebhook.project_id == project_id)
        if team_id is not None:
            query = query.where(InboundWebhook.team_id == team_id)
        if provider is not None:
            query = query.where(InboundWebhook.provider == provider)
        if is_active is not None:
            query = query.where(InboundWebhook.is_active.is_(is_active))

        total = self.db.execute(
            select(func.count()).select_from(query.subquery())
        ).scalar_one()

        webhooks = self.db.execute(query.limit(limit).offset(offset)).scalars().all()
        return list(webhooks), total

    def get_active_webhook(
        self, project_id: uuid.UUID, provider: WebhookProviderEnum
    ) -> Optional[InboundWebhook]:
        """Fetches the single active webhook configuration for a given project and provider."""
        query = select(InboundWebhook).where(
            InboundWebhook.project_id == project_id,
            InboundWebhook.provider == provider,
            InboundWebhook.is_active.is_(True),
        )
        return self.db.execute(query).scalar_one_or_none()

    def create(
        self,
        project_id: uuid.UUID,
        provider: WebhookProviderEnum,
        secret_token: str,
        team_id: Optional[uuid.UUID] = None,
        is_active: bool = True,
    ) -> InboundWebhook:
        """Create and persist a new inbound webhook configuration."""
        webhook = InboundWebhook(
            team_id=team_id,
            project_id=project_id,
            provider=provider,
            secret_token=secret_token,
            is_active=is_active,
            created_at=datetime.now(timezone.utc),
        )
        self.db.add(webhook)
        self.db.commit()
        self.db.refresh(webhook)
        return webhook

    def update(
        self,
        webhook: InboundWebhook,
        is_active: Optional[bool] = None,
        new_secret_token: Optional[str] = None,
    ) -> InboundWebhook:
        """Update active status or secret token for an inbound webhook."""
        if is_active is not None:
            webhook.is_active = is_active
        if new_secret_token is not None:
            webhook.secret_token = new_secret_token

        self.db.commit()
        self.db.refresh(webhook)
        return webhook

    def delete(self, webhook_id: uuid.UUID, project_id: uuid.UUID) -> bool:
        """Delete an inbound webhook configuration."""
        webhook = self.get_by_id(webhook_id=webhook_id)
        if not webhook or webhook.project_id != project_id:
            return False

        self.db.delete(webhook)
        self.db.commit()
        return True

    def delete_by_project_ids(self, project_ids: List[uuid.UUID]) -> int:
        """Bulk delete inbound webhooks belonging to any of the provided project IDs."""
        if not project_ids:
            return 0
        query = delete(InboundWebhook).where(InboundWebhook.project_id.in_(project_ids))
        result = self.db.execute(query)
        self.db.commit()
        return result.rowcount
