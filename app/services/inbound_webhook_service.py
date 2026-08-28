import hashlib
import hmac
import re
import secrets
import uuid
from typing import Any, Dict, List, Optional, Union

from app.config.logging import logger
from app.config.settings import settings
from app.database.models.event_audit_log import EventStatusEnum
from app.database.models.inbound_webhook import WebhookProviderEnum
from app.database.repositories.inbound_webhook_repository import (
    InboundWebhookRepository,
)
from app.infrastructure.redis_client import RedisService
from app.schemas.event import StreamEventPayload
from app.schemas.inbound_webhook import (
    InboundWebhookCreate,
    InboundWebhookResponse,
    InboundWebhookUpdate,
)
from app.schemas.inbound_webhook_event import (
    GitHubWebhookPayload,
    GitLabWebhookPayload,
    GitWebhookResponse,
)


class InboundWebhookService:
    def __init__(
        self,
        repository: InboundWebhookRepository,
        redis_service: Optional[RedisService] = None,
    ):
        self.repository = repository
        self.redis_service = redis_service
        self.base_api_url = settings.DEVBOARD_INTEGRATIONS_URL.rstrip("/")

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

    def delete_webhook(self, project_id: uuid.UUID, webhook_id: uuid.UUID) -> bool:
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
            response.secret_token = f"whsec_****{updated_webhook.secret_token[-4:]}"

        response.webhook_url = self._format_webhook_url(
            updated_webhook.provider.value, project_id
        )
        return response.model_dump(mode="json")

    @staticmethod
    def verify_github_signature(
        raw_body: bytes, secret: str, signature_header: str | None
    ) -> bool:
        """Validates Github HMAC-SHA256 signature"""
        if not signature_header or not signature_header.startswith("sha256="):
            return False

        computed = (
            "sha256="
            + hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
        )

        return hmac.compare_digest(computed, signature_header)

    @staticmethod
    def verify_gitlab_token(token_header: Optional[str], secret: str) -> bool:
        """Validates GitLab X-Gitlab-Token header using constant-time string comparison."""
        if not token_header or not secret:
            return False
        return hmac.compare_digest(token_header.strip(), secret.strip())

    @staticmethod
    def extract_ticket_keys(
        payload: Union[GitHubWebhookPayload, GitLabWebhookPayload],
    ) -> List[str]:
        """
        Extracts unique ticket keys (e.g. DEV-42) from Git commits,
        PR/MR title and body/description, and branch refs across both GitHub and GitLab.
        """
        TICKET_KEY_REGEX = re.compile(r"\b[A-Z]{2,10}-\d+\b")
        text = []

        # Branch or tag ref
        if payload.ref:
            text.append(payload.ref)

        # Push commits
        for commit in payload.commits:
            if commit.message:
                text.append(commit.message)

        if isinstance(payload, GitHubWebhookPayload):
            # If commits list is empty, check head_commit
            if (
                not payload.commits
                and payload.head_commit
                and payload.head_commit.message
            ):
                text.append(payload.head_commit.message)

            # Pull requests title and description
            if payload.pull_request:
                if payload.pull_request.title:
                    text.append(payload.pull_request.title)
                if payload.pull_request.body:
                    text.append(payload.pull_request.body)

        elif isinstance(payload, GitLabWebhookPayload):
            # Merge requests title and description
            if payload.object_attributes:
                if payload.object_attributes.title:
                    text.append(payload.object_attributes.title)
                if payload.object_attributes.description:
                    text.append(payload.object_attributes.description)

        if not text:
            return []

        combined_text = " ".join(text)
        matches = TICKET_KEY_REGEX.findall(combined_text)

        return sorted(list(set(matches)))

    def process_git_event(
        self,
        project_id: uuid.UUID,
        provider: WebhookProviderEnum,
        event_type_header: str,
        delivery_header: Optional[str],
        payload: Union[GitHubWebhookPayload, GitLabWebhookPayload],
        stream_name: str = "stream:events:core",
    ) -> Optional[GitWebhookResponse]:
        """
        Parses Git webhook events (GitHub/GitLab), extracts ticket keys,
        and publishes a normalized event to the Redis stream if ticket keys exist.
        """
        ticket_keys: List[str] = self.extract_ticket_keys(payload)

        if not ticket_keys:
            logger.info(f"No ticket keys found in {provider.value} event. Skipping.")
            return None

        if provider == WebhookProviderEnum.GITLAB and isinstance(
            payload, GitLabWebhookPayload
        ):
            event_name = payload.object_kind or event_type_header.lower().replace(
                " hook", ""
            ).replace(" ", "_")
        else:
            event_name = event_type_header.lower().strip()

        normalized_event_type = f"{provider.value}.{event_name}"

        event_id = uuid.uuid4()
        event_payload = StreamEventPayload(
            id=event_id,
            event_type=normalized_event_type,
            project_id=project_id,
            actor_id=None,
            recipient_ids=[],
            source=provider.value,
            payload={
                "delivery_id": delivery_header,
                "ticket_keys": ticket_keys,
            },
        )

        try:
            stream_id = self.redis_service.add_to_stream(
                stream_name=stream_name,
                payload=event_payload.model_dump(mode="json"),
            )
        except Exception as err:
            logger.warning(
                f"Failed to publish event {event_id} to stream '{stream_name}': {err}"
            )
            raise err

        return GitWebhookResponse(
            status=EventStatusEnum.QUEUED.value,
            event_id=event_id,
            tickets_detected=ticket_keys,
            stream_id=str(stream_id) if stream_id else None,
        )
