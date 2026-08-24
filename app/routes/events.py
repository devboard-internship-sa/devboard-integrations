from http import HTTPStatus

from flask import Blueprint, current_app, jsonify, request

from app.infrastructure.database.models.event_audit_log import EventStatusEnum
from app.infrastructure.redis.client import RedisService

events_bp = Blueprint("events", __name__, url_prefix="/api")


@events_bp.post("/events/")
def publish_event():
    body = request.get_json() or {}

    redis_service = RedisService(current_app.redis_client)
    stream_id = redis_service.add_to_stream(
        stream_name="stream:events:core", payload=body
    )
    return (
        jsonify({"status": EventStatusEnum.QUEUED, "stream_id": stream_id}),
        HTTPStatus.ACCEPTED,
    )
