from http import HTTPStatus

from flask import Blueprint, current_app, jsonify, request
from pydantic import ValidationError

from app.config.settings import settings
from app.database.connection import get_db_session
from app.database.repositories.event_log_repository import EventAuditLogRepository
from app.infrastructure.redis_client import RedisService
from app.services.event_service import EventAuditLogService

events_bp = Blueprint("events", __name__, url_prefix="/api")


def get_service() -> EventAuditLogService:
    session = get_db_session()
    repo = EventAuditLogRepository(db=session)
    redis_service = RedisService(current_app.redis_client)
    return EventAuditLogService(repository=repo, redis_service=redis_service)


@events_bp.post("/events/")
def publish_event():
    """Ingests an event, records audit log and pushes to Redis stream"""
    body = request.get_json()

    if body is None:
        return (
            jsonify({"error": "JSON request body is required"}),
            HTTPStatus.BAD_REQUEST,
        )

    try:
        service = get_service()
        response_data = service.ingest_event(
            raw_data=body, stream_name=settings.STREAM_EVENTS_CORE
        )

        return (
            jsonify(response_data),
            HTTPStatus.ACCEPTED,
        )
    except ValidationError as err:
        return jsonify({"errors": err.errors()}), HTTPStatus.UNPROCESSABLE_ENTITY
