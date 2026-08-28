import uuid
from http import HTTPStatus
from typing import Callable, Type, Union

from flask import Blueprint, current_app, jsonify, request
from pydantic import ValidationError

from app.config.settings import settings
from app.database.connection import get_db_session
from app.database.models.inbound_webhook import WebhookProviderEnum
from app.database.repositories.inbound_webhook_repository import (
    InboundWebhookRepository,
)
from app.infrastructure.redis_client import RedisService
from app.schemas.inbound_webhook_event import GitHubWebhookPayload, GitLabWebhookPayload
from app.services.inbound_webhook_service import InboundWebhookService

webhooks_bp = Blueprint("webhooks", __name__, url_prefix="/api/webhooks")


def get_service() -> InboundWebhookService:
    session = get_db_session()
    repo = InboundWebhookRepository(db=session)
    redis_service = RedisService(current_app.redis_client)
    return InboundWebhookService(repository=repo, redis_service=redis_service)


def _handle_git_webhook(
    provider: WebhookProviderEnum,
    payload_schema: Type[Union[GitHubWebhookPayload, GitLabWebhookPayload]],
    auth_validator: Callable[[InboundWebhookService, str], bool],
    event_type: str,
    delivery_id: str | None = None,
):
    """
    Universal controller for Git provider webhooks. Validates the signature against the
    project secret, extracts detected ticket keys from push/PR payloads, and publishes
    the event to Redis.
    """
    project_id_str = request.args.get("project_id")
    if not project_id_str:
        return jsonify(
            {"error": "Missing project_id query parameter"}
        ), HTTPStatus.BAD_REQUEST

    try:
        project_id = uuid.UUID(project_id_str.strip())
    except ValueError:
        return jsonify({"error": "Invalid project_id format"}), HTTPStatus.BAD_REQUEST

    # Fetch active webhook config & verify signature
    service = get_service()
    active_webhooks = service.repository.get_filtered_webhooks(
        project_id=project_id, provider=provider, is_active=True
    )

    if not active_webhooks:
        return jsonify({"error": "No active webhook found"}), HTTPStatus.UNAUTHORIZED

    secret_token = active_webhooks[0].secret_token
    if not auth_validator(service, secret_token):
        return (
            jsonify({"error": "Invalid authentication token/signature"}),
            HTTPStatus.UNAUTHORIZED,
        )

    if event_type.lower() in ("ping", "test"):
        return jsonify({"message": "pong"}), HTTPStatus.OK

    try:
        body = request.get_json() or {}
        validated_payload = payload_schema.model_validate(body)
    except ValidationError as err:
        return jsonify({"errors": err.errors()}), HTTPStatus.UNPROCESSABLE_ENTITY

    result = service.process_git_event(
        project_id=project_id,
        provider=provider,
        event_type_header=event_type,
        delivery_header=delivery_id,
        payload=validated_payload,
        stream_name=settings.STREAM_EVENTS_CORE,
    )

    if not result:
        return "", HTTPStatus.NO_CONTENT

    return jsonify(result.model_dump(mode="json")), HTTPStatus.ACCEPTED


@webhooks_bp.post("/github/")
def handle_github_webhooks():
    """Ingest GitHub webhook events."""
    raw_body = request.get_data()
    sig_header = request.headers.get("X-Hub-Signature-256")

    event_type = request.headers.get("X-GitHub-Event", "push")
    delivery_id = request.headers.get("X-GitHub-Delivery")

    return _handle_git_webhook(
        provider=WebhookProviderEnum.GITHUB,
        payload_schema=GitHubWebhookPayload,
        auth_validator=lambda service, secret: service.verify_github_signature(
            raw_body, secret, sig_header
        ),
        event_type=event_type,
        delivery_id=delivery_id,
    )


@webhooks_bp.post("/gitlab/")
def handle_gitlab_webhooks():
    """Ingest GitLab webhook events."""
    token_header = request.headers.get("X-Gitlab-Token")

    return _handle_git_webhook(
        provider=WebhookProviderEnum.GITLAB,
        payload_schema=GitLabWebhookPayload,
        auth_validator=lambda service, secret: service.verify_gitlab_token(
            token_header, secret
        ),
        event_type=request.headers.get("X-Gitlab-Event", "Push Hook"),
        delivery_id=None,
    )
