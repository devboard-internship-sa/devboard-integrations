from http import HTTPStatus

from flask import Blueprint, jsonify, request

from app.infrastructure.redis.client import RedisClient

notifications_bp = Blueprint("notifications", __name__, url_prefix="/api")


@notifications_bp.post("/notify/")
def publish_notification():
    body = request.get_json() or {}
    stream_id = RedisClient.add_to_stream(
        stream_name="stream:notifications:outgoing", payload=body
    )
    return (
        jsonify({"status": "queued", "stream_id": stream_id}),
        HTTPStatus.ACCEPTED,
    )


@notifications_bp.get("/notify/<message_id>/")
def get_notification(message_id: str):
    message = RedisClient.read_single_message(
        stream_name="stream:notifications:outgoing", message_id=message_id
    )

    if not message:
        return (
            jsonify({"error": f"Message with ID '{message_id}' not found"}),
            HTTPStatus.NOT_FOUND,
        )

    return jsonify(message), HTTPStatus.OK
