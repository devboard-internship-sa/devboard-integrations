import uuid
from http import HTTPStatus

from flask import Blueprint, current_app, jsonify, request
from pydantic import ValidationError

from app.config.settings import settings
from app.database.connection import get_db_session
from app.database.models.inbound_webhook import WebhookProviderEnum
from app.database.repositories.inbound_webhook_repository import (
    InboundWebhookRepository,
)
from app.infrastructure.redis_client import RedisService
from app.schemas.inbound_webhook_event import GitHubWebhookPayload
from app.services.inbound_webhook_service import InboundWebhookService

webhooks_bp = Blueprint("webhooks", __name__, url_prefix="/api/webhooks")


def get_service() -> InboundWebhookService:
    session = get_db_session()
    repo = InboundWebhookRepository(db=session)
    redis_service = RedisService(current_app.redis_client)
    return InboundWebhookService(repository=repo, redis_service=redis_service)


@webhooks_bp.post("/github/")
def handle_github_webhooks():
    """
    Ingest GitHub webhook events: Validates the HMAC-SHA256 signature against the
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
        project_id=project_id, provider=WebhookProviderEnum.GITHUB, is_active=True
    )

    if not active_webhooks:
        return jsonify({"error": "No active webhook found"}), HTTPStatus.UNAUTHORIZED

    raw_body = request.get_data()
    sig_header = request.headers.get("X-Hub-Signature-256")
    if not service.verify_github_signature(
        raw_body, active_webhooks[0].secret_token, sig_header
    ):
        return jsonify({"error": "Invalid signature"}), HTTPStatus.UNAUTHORIZED

    # Extract GitHub headers & validate raw JSON
    event_type = request.headers.get("X-GitHub-Event", "push")
    delivery_id = request.headers.get("X-GitHub-Delivery")

    if event_type == "ping":
        return jsonify({"message": "pong"}), HTTPStatus.OK

    try:
        body = request.get_json() or {}
        validated_payload = GitHubWebhookPayload.model_validate(body)
    except ValidationError as err:
        return jsonify({"errors": err.errors()}), HTTPStatus.UNPROCESSABLE_ENTITY

    result = service.process_github_event(
        project_id=project_id,
        event_type_header=event_type,
        delivery_header=delivery_id,
        payload=validated_payload,
        stream_name=settings.STREAM_EVENTS_CORE,
    )

    return jsonify(result.model_dump(mode="json")), HTTPStatus.ACCEPTED
