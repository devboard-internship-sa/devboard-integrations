import json
import uuid
from http import HTTPStatus

from flask import Blueprint, jsonify, request
from pydantic import ValidationError

from app.config.dependencies import get_service
from app.config.internal import verify_internal_service_key
from app.database.repositories.inbound_webhook_repository import (
    InboundWebhookRepository,
)
from app.schemas.base import PaginationQuery
from app.services.inbound_webhook_service import InboundWebhookService

inbound_config_bp = Blueprint(
    "inbound_webhook_config",
    __name__,
    url_prefix="/api/projects/<uuid:project_id>/webhooks/inbound",
)
inbound_config_bp.before_request(verify_internal_service_key)


@inbound_config_bp.post("")
def create_webhook(project_id: uuid.UUID):
    """Create a new inbound webhook integration and generate a secret token."""
    body = request.get_json() or {}
    try:
        service = get_service(InboundWebhookService, InboundWebhookRepository)
        response_data = service.create_webhook(project_id=project_id, raw_data=body)
        return jsonify(response_data), HTTPStatus.CREATED

    except ValidationError as err:
        return json.loads(err.json()), HTTPStatus.UNPROCESSABLE_ENTITY

    except ValueError as err:
        return jsonify({"error": str(err)}), HTTPStatus.CONFLICT


@inbound_config_bp.get("")
def list_webhooks(project_id: uuid.UUID):
    """List paginated inbound webhook configurations for a project."""
    try:
        query = PaginationQuery(
            limit=request.args.get("limit", 20),
            offset=request.args.get("offset", 0),
        )
    except ValidationError as err:
        return json.loads(err.json()), HTTPStatus.UNPROCESSABLE_ENTITY

    try:
        service = get_service(InboundWebhookService, InboundWebhookRepository)
        response_data = service.list_project_webhooks(
            project_id=project_id,
            limit=query.limit,
            offset=query.offset,
        )
        return jsonify(response_data), HTTPStatus.OK
    except ValidationError as err:
        return json.loads(err.json()), HTTPStatus.UNPROCESSABLE_ENTITY


@inbound_config_bp.get("/<uuid:webhook_id>")
def get_webhook(project_id: uuid.UUID, webhook_id: uuid.UUID):
    """Get details of a specific inbound webhook configuration."""
    try:
        service = get_service(InboundWebhookService, InboundWebhookRepository)
        response_data = service.get_webhook(
            project_id=project_id, webhook_id=webhook_id
        )
        if not response_data:
            return jsonify(
                {"error": "Webhook configuration not found"}
            ), HTTPStatus.NOT_FOUND

        return jsonify(response_data), HTTPStatus.OK
    except ValidationError as err:
        return json.loads(err.json()), HTTPStatus.UNPROCESSABLE_ENTITY


@inbound_config_bp.put("/<uuid:webhook_id>")
def update_webhook(project_id: uuid.UUID, webhook_id: uuid.UUID):
    """Update active status or rotate secret token."""
    body = request.get_json() or {}
    try:
        service = get_service(InboundWebhookService, InboundWebhookRepository)
        response_data = service.update_webhook(
            project_id=project_id, webhook_id=webhook_id, raw_data=body
        )
        if not response_data:
            return jsonify(
                {"error": "Webhook configuration not found"}
            ), HTTPStatus.NOT_FOUND

        return jsonify(response_data), HTTPStatus.OK

    except ValidationError as err:
        return json.loads(err.json()), HTTPStatus.UNPROCESSABLE_ENTITY


@inbound_config_bp.delete("/<uuid:webhook_id>")
def delete_webhook(project_id: uuid.UUID, webhook_id: uuid.UUID):
    """Delete an inbound webhook configuration."""
    service = get_service(InboundWebhookService, InboundWebhookRepository)
    success = service.delete_webhook(
        webhook_id=webhook_id,
        project_id=project_id,
    )
    if not success:
        return jsonify(
            {"error": "Webhook configuration not found"}
        ), HTTPStatus.NOT_FOUND

    return "", HTTPStatus.NO_CONTENT
