from http import HTTPStatus
from flask import Blueprint, current_app, jsonify, request

from app.infrastructure.redis.client import RedisService

notifications_bp = Blueprint("notifications", __name__, url_prefix="/api")


@notifications_bp.post("/notify/")
def publish_notification():
    body = request.get_json() or {}

    redis_service = RedisService(current_app.redis_client)
    stream_id = redis_service.add_to_stream(
        stream_name="stream:notifications:outgoing", payload=body
    )
    return (
        jsonify({"status": "queued", "stream_id": stream_id}),
        HTTPStatus.ACCEPTED,
    )


@notifications_bp.get("/notify/<message_id>/")
def get_notification(message_id: str):
    redis_service = RedisService(current_app.redis_client)
    message = redis_service.read_single_message(
        stream_name="stream:notifications:outgoing", message_id=message_id
    )
    if not message:
        return (
            jsonify({"error": f"Message with ID '{message_id}' not found"}),
            HTTPStatus.NOT_FOUND,
        )

    return jsonify(message), HTTPStatus.OK
