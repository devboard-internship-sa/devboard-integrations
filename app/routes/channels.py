import uuid
from http import HTTPStatus

from flask import Blueprint, jsonify, request
from pydantic import ValidationError

from app.database.connection import get_db_session
from app.database.repositories.channel_repository import ChannelConfigRepository
from app.services.channel_service import ChannelConfigService

channels_bp = Blueprint("channels", __name__, url_prefix="/api/channels")


def get_service() -> ChannelConfigService:
    session = get_db_session()
    repo = ChannelConfigRepository(db=session)
    return ChannelConfigService(repository=repo)


@channels_bp.get("/")
def list_channels():
    """Lists all active notification channels for a project."""
    project_id = request.args.get("project_id")
    if not project_id:
        return (
            jsonify({"error": "Query param 'project_id' is required"}),
            HTTPStatus.BAD_REQUEST,
        )

    try:
        service = get_service()
        response_data = service.list_channels_by_project(project_id_str=project_id)
        return jsonify(response_data), HTTPStatus.OK
    except ValueError:
        return (
            jsonify({"error": "Invalid project_id UUID format"}),
            HTTPStatus.BAD_REQUEST,
        )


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
        service = get_service()
        response_data = service.create_channel(body)
        return jsonify(response_data), HTTPStatus.CREATED
    except ValidationError as err:
        return jsonify({"errors": err.errors()}), HTTPStatus.UNPROCESSABLE_ENTITY


@channels_bp.put("/<uuid:channel_id>/")
def update_channel(channel_id: uuid.UUID):
    """Updates channel webhook URLs, active events, or toggles active status."""
    body = request.get_json(silent=True)
    if body is None:
        return (
            jsonify({"error": "JSON request body is required"}),
            HTTPStatus.BAD_REQUEST,
        )

    try:
        service = get_service()
        response_data = service.update_channel(channel_id=channel_id, raw_data=body)
        if response_data is None:
            return jsonify({"error": "Channel not found"}), HTTPStatus.NOT_FOUND

        return jsonify(response_data), HTTPStatus.OK
    except ValidationError as err:
        return jsonify({"errors": err.errors()}), HTTPStatus.UNPROCESSABLE_ENTITY


@channels_bp.delete("/<uuid:channel_id>/")
def delete_channel(channel_id: uuid.UUID):
    """Removes a channel configuration."""
    service = get_service()
    deleted = service.delete_channel(channel_id=channel_id)
    if not deleted:
        return jsonify({"error": "Channel not found"}), HTTPStatus.NOT_FOUND

    return "", HTTPStatus.NO_CONTENT
