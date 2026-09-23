import uuid
from http import HTTPStatus

from flask import Blueprint, json, jsonify, request
from pydantic import ValidationError

from app.config.dependencies import get_service
from app.config.internal import verify_internal_service_key
from app.database.repositories.channel_repository import ChannelConfigRepository
from app.schemas.channel import ChannelListQuery
from app.services.channel_service import ChannelConfigService

channels_bp = Blueprint("channels", __name__, url_prefix="/api/projects")
channels_bp.before_request(verify_internal_service_key)


@channels_bp.get("/<uuid:project_id>/channels")
def list_channels(project_id: uuid.UUID):
    """Lists paginated notification channels for a project, optionally filtered by is_active."""
    try:
        query = ChannelListQuery(
            limit=request.args.get("limit", 20),
            offset=request.args.get("offset", 0),
            is_active=request.args.get("is_active"),
        )
    except ValidationError as err:
        return json.loads(err.json()), HTTPStatus.UNPROCESSABLE_ENTITY

    service = get_service(ChannelConfigService, ChannelConfigRepository)
    response_data = service.list_channels_by_project(
        project_id=project_id,
        is_active=query.is_active,
        limit=query.limit,
        offset=query.offset,
    )
    return jsonify(response_data), HTTPStatus.OK


@channels_bp.post("/<uuid:project_id>/channels")
def create_channel(project_id: uuid.UUID):
    """Register a new Slack/Discord channel configuration for a project."""
    body = request.get_json(silent=True)
    if body is None:
        return (
            jsonify({"error": "JSON request body is required"}),
            HTTPStatus.BAD_REQUEST,
        )

    try:
        service = get_service(ChannelConfigService, ChannelConfigRepository)
        response_data = service.create_channel(project_id=project_id, raw_data=body)
        return jsonify(response_data), HTTPStatus.CREATED
    except ValidationError as err:
        return json.loads(err.json()), HTTPStatus.UNPROCESSABLE_ENTITY


@channels_bp.put("/<uuid:project_id>/channels/<uuid:channel_id>")
def update_channel(project_id: uuid.UUID, channel_id: uuid.UUID):
    """Updates channel configuration with tenant ownership verification."""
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
            return (
                jsonify({"error": "Channel not found"}),
                HTTPStatus.NOT_FOUND,
            )

        return jsonify(response_data), HTTPStatus.OK
    except ValidationError as err:
        return json.loads(err.json()), HTTPStatus.UNPROCESSABLE_ENTITY


@channels_bp.delete("/<uuid:project_id>/channels/<uuid:channel_id>")
def delete_channel(project_id: uuid.UUID, channel_id: uuid.UUID):
    """Removes a channel configuration with tenant ownership verification."""
    service = get_service(ChannelConfigService, ChannelConfigRepository)
    deleted = service.delete_channel(
        channel_id=channel_id,
        project_id=project_id,
    )
    if not deleted:
        return jsonify({"error": "Channel not found"}), HTTPStatus.NOT_FOUND

    return "", HTTPStatus.NO_CONTENT
