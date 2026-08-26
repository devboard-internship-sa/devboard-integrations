import uuid
from http import HTTPStatus

from flask import Blueprint, jsonify, request

from app.config.internal import verify_internal_service_key
from app.database.connection import get_db_session
from app.database.repositories.event_log_repository import EventAuditLogRepository
from app.services.event_service import EventAuditLogService

logs_bp = Blueprint("logs", __name__, url_prefix="/api/logs")
logs_bp.before_request(verify_internal_service_key)


def get_service() -> EventAuditLogService:
    session = get_db_session()
    repo = EventAuditLogRepository(db=session)
    return EventAuditLogService(repository=repo)


@logs_bp.get("/")
def list_logs():
    """List audit logs with optional filtering by project_id or event_type."""
    project_id = request.args.get("project_id", None)
    event_type = request.args.get("event_type", None)

    try:
        service = get_service()
        response_data = service.list_filtered_logs(
            project_id=project_id, event_type=event_type
        )
        return jsonify(response_data), HTTPStatus.OK
    except ValueError:
        return (
            jsonify({"error": "Invalid project_id UUID format"}),
            HTTPStatus.BAD_REQUEST,
        )


@logs_bp.get("/<uuid:log_id>")
def get_log(log_id: uuid.UUID):
    """Fetches raw event details and failure tracebacks."""
    service = get_service()
    response_data = service.get_log(log_id=log_id)
    if response_data is None:
        return jsonify({"error": "Log not found"}), HTTPStatus.NOT_FOUND

    return jsonify(response_data), HTTPStatus.OK
