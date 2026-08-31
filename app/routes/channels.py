import uuid
from http import HTTPStatus

from flask import Blueprint, jsonify, request
from pydantic import ValidationError

from app.config.dependencies import get_service
from app.config.internal import verify_internal_service_key
from app.database.repositories.channel_repository import ChannelConfigRepository
from app.services.channel_service import ChannelConfigService
from app.utils.parse_bool_param import parse_bool_param

channels_bp = Blueprint("channels", __name__, url_prefix="/api/channels")
channels_bp.before_request(verify_internal_service_key)


def _get_project_id_from_request() -> uuid.UUID:
    """Helper to extract and validate project_id from query parameters."""
    project_id = request.args.get("project_id")
    if not project_id:
        raise ValueError("Query param 'project_id' is required")
    try:
        return uuid.UUID(project_id)
    except (ValueError, TypeError):
        raise ValueError("Invalid project_id UUID format")


@channels_bp.get("/")
def list_channels():
    """Lists notification channels for a project, optionally filtered by is_active."""
    try:
        project_id = _get_project_id_from_request()
    except ValueError as err:
        return jsonify({"error": str(err)}), HTTPStatus.BAD_REQUEST

    raw_is_active = request.args.get("is_active")

    try:
        is_active = parse_bool_param(raw_is_active)
    except ValueError as err:
        return jsonify({"error": str(err)}), HTTPStatus.BAD_REQUEST

    service = get_service(ChannelConfigService, ChannelConfigRepository)
    response_data = service.list_channels_by_project(
        project_id=project_id, is_active=is_active
    )
    return jsonify(response_data), HTTPStatus.OK


@channels_bp.post("/")
def create_channel():
    """Register a new Slack/Discord/Email channel configuration."""
    body = request.get_json(silent=True)
    if body is None:
        return (
            jsonify({"error": "JSON request body is required"}),
            HTTPStatus.BAD_REQUEST,
        )

    try:
        service = get_service(ChannelConfigService, ChannelConfigRepository)
        response_data = service.create_channel(body)
        return jsonify(response_data), HTTPStatus.CREATED
    except ValidationError as err:
        return jsonify({"errors": err.errors()}), HTTPStatus.UNPROCESSABLE_ENTITY


@channels_bp.put("/<uuid:channel_id>/")
def update_channel(channel_id: uuid.UUID):
    """Updates channel configuration with tenant ownership verification."""
    try:
        project_id = _get_project_id_from_request()
    except ValueError as err:
        return jsonify({"error": str(err)}), HTTPStatus.BAD_REQUEST

    body = request.get_json(silent=True)
    if body is None:
        return (
            jsonify({"error": "JSON request body is required"}),
            HTTPStatus.BAD_REQUEST,
        )

    try:
        service = get_service(ChannelConfigService, ChannelConfigRepository)
        response_data = service.update_channel(
            channel_id=channel_id, project_id=project_id, raw_data=body
        )
        if response_data is None:
            return jsonify({"error": "Channel not found"}), HTTPStatus.NOT_FOUND

        return jsonify(response_data), HTTPStatus.OK
    except ValidationError as err:
        return jsonify({"errors": err.errors()}), HTTPStatus.UNPROCESSABLE_ENTITY


@channels_bp.delete("/<uuid:channel_id>/")
def delete_channel(channel_id: uuid.UUID):
    """Removes a channel configuration with tenant ownership verification."""
    try:
        project_id = _get_project_id_from_request()
    except ValueError as err:
        return jsonify({"error": str(err)}), HTTPStatus.BAD_REQUEST

    service = get_service(ChannelConfigService, ChannelConfigRepository)
    deleted = service.delete_channel(
        channel_id=channel_id,
        project_id=project_id,
    )
    if not deleted:
        return jsonify({"error": "Channel not found"}), HTTPStatus.NOT_FOUND

    return "", HTTPStatus.NO_CONTENT
