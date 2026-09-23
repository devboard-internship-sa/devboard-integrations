import json
import uuid
from http import HTTPStatus

from flask import Blueprint, jsonify, request
from pydantic import ValidationError

from app.config.dependencies import get_service
from app.config.internal import verify_internal_service_key
from app.database.repositories.event_log_repository import EventAuditLogRepository
from app.schemas.event import LogListQuery
from app.services.event_service import EventAuditLogService

logs_bp = Blueprint("logs", __name__, url_prefix="/api/logs")
logs_bp.before_request(verify_internal_service_key)


@logs_bp.get("")
def list_logs():
    """List paginated audit logs with optional filtering by project_id or event_type."""
    try:
        query = LogListQuery(
            limit=request.args.get("limit", 20),
            offset=request.args.get("offset", 0),
            project_id=request.args.get("project_id"),
            event_type=request.args.get("event_type"),
        )
    except ValidationError as err:
        return json.loads(err.json()), HTTPStatus.UNPROCESSABLE_ENTITY

    try:
        service = get_service(EventAuditLogService, EventAuditLogRepository)
        response_data = service.list_filtered_logs(
            project_id=query.project_id,
            event_type=query.event_type,
            limit=query.limit,
            offset=query.offset,
        )
        return jsonify(response_data), HTTPStatus.OK
    except ValueError:
        return jsonify(
            {"error": "Invalid project_id UUID format"}
        ), HTTPStatus.BAD_REQUEST


@logs_bp.get("/<uuid:log_id>")
def get_log(log_id: uuid.UUID):
    """Fetches raw event details and failure tracebacks."""
    service = get_service(EventAuditLogService, EventAuditLogRepository)
    response_data = service.get_log(log_id=log_id)
    if response_data is None:
        return jsonify({"error": "Log not found"}), HTTPStatus.NOT_FOUND

    return jsonify(response_data), HTTPStatus.OK
