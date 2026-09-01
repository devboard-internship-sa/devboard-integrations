import json
import uuid
from http import HTTPStatus

from flask import Blueprint, request
from pydantic import ValidationError

from app.config.dependencies import get_service
from app.config.internal import verify_internal_service_key
from app.database.repositories.channel_repository import ChannelConfigRepository
from app.database.repositories.inbound_webhook_repository import (
    InboundWebhookRepository,
)
from app.services.channel_service import ChannelConfigService
from app.services.inbound_webhook_service import InboundWebhookService

cleanup_bp = Blueprint("cleanup", __name__, url_prefix="/api/internal")
cleanup_bp.before_request(verify_internal_service_key)


@cleanup_bp.post("/projects/cleanup")
def bulk_cleanup_projects():
    """Bulk delete all integrations resources (channels and webhooks) for multiple projects."""
    data = request.get_json(silent=True) or {}
    raw_project_ids = data.get("project_ids", [])

    try:
        project_ids = [
            uuid.UUID(str(pid)) for pid in raw_project_ids if pid is not None
        ]
    except (ValueError, TypeError):
        return {"error": "Invalid UUID format in project_ids"}, HTTPStatus.BAD_REQUEST

    if not project_ids:
        return "", HTTPStatus.NO_CONTENT

    channel_service = get_service(ChannelConfigService, ChannelConfigRepository)
    channel_service.delete_all_channels_by_project_ids(project_ids=project_ids)

    webhook_service = get_service(InboundWebhookService, InboundWebhookRepository)
    webhook_service.delete_all_webhooks_by_project_ids(project_ids=project_ids)

    return "", HTTPStatus.NO_CONTENT


@cleanup_bp.post("/projects/<uuid:project_id>/cleanup")
def cleanup_project(project_id: uuid.UUID):
    """Delete all integrations resources (channels and webhooks) for the given project."""
    try:
        webhook_service = get_service(InboundWebhookService, InboundWebhookRepository)
        webhook_service.delete_all_webhooks_by_project_ids([project_id])

        channel_service = get_service(ChannelConfigService, ChannelConfigRepository)
        channel_service.delete_all_channels_by_project_ids([project_id])
        return "", HTTPStatus.NO_CONTENT
    except ValidationError as err:
        return json.loads(err.json()), HTTPStatus.UNPROCESSABLE_ENTITY
