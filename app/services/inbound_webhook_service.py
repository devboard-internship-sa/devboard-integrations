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
