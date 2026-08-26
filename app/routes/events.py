from http import HTTPStatus

import redis
from flask import Blueprint, current_app, jsonify, request
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.config.internal import verify_internal_service_key
from app.config.logging import logger
from app.config.settings import settings
from app.database.connection import get_db_session
from app.database.repositories.event_log_repository import EventAuditLogRepository
from app.infrastructure.redis_client import RedisService
from app.services.event_service import EventAuditLogService

events_bp = Blueprint("events", __name__, url_prefix="/api")
events_bp.before_request(verify_internal_service_key)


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

    except (redis.exceptions.RedisError, SQLAlchemyError) as infra_err:
        logger.error(
            f"Infrastructure failure during event ingest: {infra_err}",
            exc_info=True,
        )
        return (
            jsonify(
                {
                    "error": "Service temporarily unavailable",
                    "message": "Failed to persist or queue event due to an infrastructure outage.",
                }
            ),
            HTTPStatus.SERVICE_UNAVAILABLE,
        )

    except Exception as err:
        logger.error(f"Unexpected error during event ingest: {err}", exc_info=True)
        return (
            jsonify({"error": "Internal server error"}),
            HTTPStatus.INTERNAL_SERVER_ERROR,
        )
