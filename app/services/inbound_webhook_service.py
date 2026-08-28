import secrets
import uuid
from typing import Any, Dict, List, Optional

from app.config.settings import settings
from app.database.repositories.inbound_webhook_repository import (
    InboundWebhookRepository,
)
from app.schemas.inbound_webhook import (
    InboundWebhookCreate,
    InboundWebhookResponse,
    InboundWebhookUpdate,
)


class InboundWebhookService:
    def __init__(
        self,
        repository: InboundWebhookRepository,
        base_api_url: str = settings.DEVBOARD_INTEGRATIONS_URL,
    ):
        self.repository = repository
        self.base_api_url = base_api_url.rstrip("/")

    def _format_webhook_url(self, provider: str, project_id: uuid.UUID) -> str:
        return f"{self.base_api_url}/api/webhooks/{provider}/?project_id={project_id}"

    def create_webhook(
        self, project_id: uuid.UUID, raw_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Creates a webhook integration and generates a cryptographically secure secret token."""
        payload = InboundWebhookCreate.model_validate(raw_data)

        existing = self.repository.get_filtered_webhooks(
            project_id=project_id, provider=payload.provider
        )
        if existing:
            raise ValueError(
                f"Webhook integration for provider '{payload.provider.value}' already exists for this project."
            )

        raw_secret = secrets.token_hex(32)
        webhook = self.repository.create(
            project_id=project_id, provider=payload.provider, secret_token=raw_secret
        )

        response = InboundWebhookResponse.model_validate(webhook)
        response.secret_token = raw_secret
        response.webhook_url = self._format_webhook_url(
            webhook.provider.value, webhook.project_id
        )
        return response.model_dump(mode="json")

    def get_webhook(
        self, project_id: uuid.UUID, webhook_id: uuid.UUID
    ) -> Optional[Dict[str, Any]]:
        """Fetch single webhook config with masked secret."""
        webhook = self.repository.get_by_id(webhook_id=webhook_id)
        if not webhook or webhook.project_id != project_id:
            return None

        response = InboundWebhookResponse.model_validate(webhook)

        response.secret_token = f"whsec_****{webhook.secret_token[-4:]}"
        response.webhook_url = self._format_webhook_url(
            webhook.provider.value, project_id
        )
        return response.model_dump(mode="json")

    def list_project_webhooks(self, project_id: uuid.UUID) -> List[Dict[str, Any]]:
        """List all webhooks for a project with masked secrets."""
        webhooks = self.repository.get_filtered_webhooks(project_id=project_id)
        result = []
        for wh in webhooks:
            item = InboundWebhookResponse.model_validate(wh)
            item.secret_token = f"whsec_****{wh.secret_token[-4:]}"
            item.webhook_url = self._format_webhook_url(wh.provider.value, project_id)
            result.append(item.model_dump(mode="json"))
        return result

    def delete_webhhok(self, project_id: uuid.UUID, webhook_id: uuid.UUID) -> bool:
        """Delete a webhook config."""
        return self.repository.delete(project_id=project_id, webhook_id=webhook_id)

    def update_webhook(
        self, project_id: uuid.UUID, webhook_id: uuid.UUID, raw_data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Update active status or rotate the secret token."""
        payload = InboundWebhookUpdate.model_validate(raw_data)
        webhook = self.repository.get_by_id(webhook_id=webhook_id)
        if not webhook or webhook.project_id != project_id:
            return None

        new_secret = secrets.token_hex(32) if payload.regenerate_secret else None

        updated_webhook = self.repository.update(
            webhook=webhook, is_active=payload.is_active, new_secret_token=new_secret
        )

        response = InboundWebhookResponse.model_validate(updated_webhook)
        if new_secret:
            response.secret_token = new_secret
        else:
            response.secret_token = response.secret_token = (
                f"whsec_****{updated_webhook.secret_token[-4:]}"
            )

        response.webhook_url = self._format_webhook_url(
            updated_webhook.provider.value, project_id
        )
        return response.model_dump(mode="json")
