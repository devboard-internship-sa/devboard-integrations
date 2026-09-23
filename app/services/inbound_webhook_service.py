import hashlib
import hmac
import re
import secrets
import uuid
from datetime import datetime, timezone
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
    PaginatedInboundWebhookResponse,
)
from app.schemas.inbound_webhook_event import (
    GitHubWebhookPayload,
    GitLabWebhookPayload,
    GitWebhookResponse,
    TicketContext,
    TicketLocationType,
)

TICKET_KEY_REGEX = re.compile(r"\b[A-Z]{2,10}-\d+\b")


def find_ticket_keys(text: Optional[str]) -> List[str]:
    """Extracts sorted, unique ticket keys matching the regex pattern from a text string."""
    if not text:
        return []
    return sorted(list(set(TICKET_KEY_REGEX.findall(text))))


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

        existing = self.repository.get_active_webhook(
            project_id=project_id, provider=payload.provider
        )

        if existing:
            raise ValueError(
                f"Webhook integration for provider '{payload.provider.value}' already exists for this project."
            )

        raw_secret = secrets.token_hex(32)
        webhook = self.repository.create(
            team_id=payload.team_id,
            project_id=project_id,
            provider=payload.provider,
            secret_token=raw_secret,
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

    def list_project_webhooks(
        self,
        project_id: uuid.UUID,
        limit: int = 20,
        offset: int = 0,
    ) -> Dict[str, Any]:
        """List paginated webhooks for a project with masked secrets."""
        webhooks, total = self.repository.get_filtered_webhooks(
            project_id=project_id, limit=limit, offset=offset
        )

        items = []
        for wh in webhooks:
            item = InboundWebhookResponse.model_validate(wh)
            item.secret_token = f"whsec_****{wh.secret_token[-4:]}"
            item.webhook_url = self._format_webhook_url(wh.provider.value, project_id)
            items.append(item.model_dump(mode="json"))

        return PaginatedInboundWebhookResponse(
            items=items, total=total, limit=limit, offset=offset
        ).model_dump(mode="json")

    def delete_webhook(self, project_id: uuid.UUID, webhook_id: uuid.UUID) -> bool:
        """Delete a webhook config."""
        return self.repository.delete(project_id=project_id, webhook_id=webhook_id)

    def delete_all_webhooks_by_project_ids(self, project_ids: List[uuid.UUID]) -> bool:
        """Delete all webhook config for the specific project."""
        return self.repository.delete_by_project_ids(project_ids)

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
        if (
            not signature_header
            or not signature_header.startswith("sha256=")
            or not secret
            or not raw_body
        ):
            return False

        signature = signature_header.removeprefix("sha256=").strip().lower()
        if len(signature) != 64:
            return False

        computed = hmac.new(
            secret.encode("utf-8"), raw_body, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(computed.lower(), signature)

    @staticmethod
    def verify_gitlab_token(token_header: Optional[str], secret: str) -> bool:
        """Validates GitLab token using fixed-length SHA-256 digests."""
        if not token_header or not secret:
            return False

        token_header_hash = hashlib.sha256(
            token_header.strip().encode("utf-8")
        ).digest()
        secret_hash = hashlib.sha256(secret.strip().encode("utf-8")).digest()
        return hmac.compare_digest(token_header_hash, secret_hash)

    @staticmethod
    def extract_ticket_contexts(
        payload: Union[GitHubWebhookPayload, GitLabWebhookPayload],
    ) -> List[TicketContext]:
        """
        Extracts unique ticket keys (e.g. DEV-42) with rich context from Git commits,
        PR/MR title and body/description, and branch refs across both GitHub and GitLab.
        """
        contexts = []

        # Push commits
        commits = list(payload.commits)
        if (
            isinstance(payload, GitHubWebhookPayload)
            and not commits
            and payload.head_commit
        ):
            commits.append(payload.head_commit)

        for commit in commits:
            if commit.message:
                for key in find_ticket_keys(commit.message):
                    contexts.append(
                        TicketContext(
                            ticket_key=key,
                            location=TicketLocationType.COMMIT,
                            message=commit.message.strip(),
                            url=commit.url,
                            commit_sha=commit.id[:8] if commit.id else None,
                            timestamp=commit.timestamp,
                        )
                    )

        # GitHub Pull Request
        if (
            isinstance(payload, GitHubWebhookPayload)
            and payload.pull_request is not None
        ):
            pr = payload.pull_request
            combined_pr_text = f"{pr.title or ''} {pr.body or ''}"
            for key in find_ticket_keys(combined_pr_text):
                contexts.append(
                    TicketContext(
                        ticket_key=key,
                        location=TicketLocationType.PULL_REQUEST,
                        message=pr.title,
                        url=pr.html_url,
                        timestamp=pr.updated_at or pr.created_at,
                    )
                )

        # GitLab Merge Request
        elif (
            isinstance(payload, GitLabWebhookPayload)
            and payload.object_attributes is not None
        ):
            mr = payload.object_attributes
            combined_mr_text = f"{mr.title or ''} {mr.description or ''}"
            for key in find_ticket_keys(combined_mr_text):
                contexts.append(
                    TicketContext(
                        ticket_key=key,
                        location=TicketLocationType.MERGE_REQUEST,
                        message=mr.title,
                        url=mr.url,
                        timestamp=mr.updated_at or mr.created_at,
                    )
                )

        return contexts

    def process_git_event(
        self,
        team_id: Optional[uuid.UUID],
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
        ticket_contexts = self.extract_ticket_contexts(payload)

        if not ticket_contexts:
            logger.info(f"No ticket keys found in {provider.value} event. Skipping.")
            return None

        unique_ticket_keys = sorted(list(set(tc.ticket_key for tc in ticket_contexts)))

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
        valid_timestamps = [tc.timestamp for tc in ticket_contexts if tc.timestamp]
        occurred_at = (
            max(valid_timestamps).isoformat()
            if valid_timestamps
            else datetime.now(timezone.utc).isoformat()
        )
        event_payload = StreamEventPayload(
            id=event_id,
            event_type=normalized_event_type,
            team_id=team_id,
            project_id=project_id,
            actor_id=None,
            recipient_ids=[],
            source=provider.value,
            payload={
                "delivery_id": delivery_header,
                "ticket_keys": unique_ticket_keys,
                "ticket_contexts": [
                    tc.model_dump(mode="json") for tc in ticket_contexts
                ],
                "created_at": occurred_at,
            },
            occurred_at=datetime.now(timezone.utc),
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
            tickets_detected=unique_ticket_keys,
            stream_id=str(stream_id) if stream_id else None,
        )
