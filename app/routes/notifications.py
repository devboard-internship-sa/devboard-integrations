import uuid
from http import HTTPStatus
from typing import Optional

from flask import Blueprint, jsonify, request
from pydantic import ValidationError

from app.config.dependencies import get_service
from app.config.internal import verify_internal_service_key
from app.database.repositories.notification_repository import NotificationRepository
from app.services.notification_service import NotificationService

notifications_bp = Blueprint("notifications", __name__, url_prefix="/api/users")
notifications_bp.before_request(verify_internal_service_key)


def parse_bool_param(val: Optional[str]) -> Optional[bool]:
    """Safely parses string boolean query parameters."""
    if val is None or val.strip() == "":
        return None
    normalized = val.strip().lower()
    if normalized in ("true", "1", "yes", "t"):
        return True
    if normalized in ("false", "0", "no", "f"):
        return False
    return None


@notifications_bp.get("/<uuid:user_id>/notifications/")
def get_user_notifications(user_id: uuid.UUID):
    """Retrieve user notifications with optional is_read filtering."""
    raw_is_read = request.args.get("is_read")
    is_read = parse_bool_param(raw_is_read)

    try:
        service = get_service(NotificationService, NotificationRepository)
        response_data = service.list_user_notifications(
            user_id=user_id, is_read=is_read
        )

        if response_data is None:
            return (
                jsonify({"error": f"No notifications found for user {user_id}"}),
                HTTPStatus.NOT_FOUND,
            )

        return jsonify(response_data), HTTPStatus.OK

    except ValidationError as err:
        return jsonify({"errors": err.errors()}), HTTPStatus.UNPROCESSABLE_ENTITY


@notifications_bp.get("/<uuid:user_id>/notifications/unread-count/")
def get_user_unread_notifications_count(user_id: uuid.UUID):
    """Fetch the unread notification count for the specified user."""
    try:
        service = get_service(NotificationService, NotificationRepository)
        response_data = service.get_unread_count(user_id=user_id)
        return jsonify(response_data), HTTPStatus.OK

    except ValidationError as err:
        return jsonify({"errors": err.errors()}), HTTPStatus.UNPROCESSABLE_ENTITY


@notifications_bp.put("/<uuid:user_id>/notifications/<uuid:notification_id>/read/")
def mark_notification_as_read(user_id: uuid.UUID, notification_id: uuid.UUID):
    """Marks an individual notification as read."""
    try:
        service = get_service(NotificationService, NotificationRepository)
        response_data = service.mark_notification_read(
            notification_id=notification_id, user_id=user_id
        )

        if not response_data:
            return (
                jsonify(
                    {
                        "error": f"Notification {notification_id} not found for user {user_id}"
                    }
                ),
                HTTPStatus.NOT_FOUND,
            )

        return jsonify(response_data), HTTPStatus.OK

    except ValidationError as err:
        return jsonify({"errors": err.errors()}), HTTPStatus.UNPROCESSABLE_ENTITY


@notifications_bp.put("/<uuid:user_id>/notifications/read-all/")
def mark_all_notifications_as_read(user_id: uuid.UUID):
    """Marks all unread notifications as read for a user in bulk."""
    try:
        service = get_service(NotificationService, NotificationRepository)
        response_data = service.mark_all_notifications_read(user_id=user_id)
        return jsonify(response_data), HTTPStatus.OK

    except ValidationError as err:
        return jsonify({"errors": err.errors()}), HTTPStatus.UNPROCESSABLE_ENTITY


@notifications_bp.delete("/<uuid:user_id>/notifications/<uuid:notification_id>/")
def delete_notification(user_id: uuid.UUID, notification_id: uuid.UUID):
    """Delete a user notification by ID."""
    try:
        service = get_service(NotificationService, NotificationRepository)
        success = service.delete_notification(
            user_id=user_id, notification_id=notification_id
        )

        if not success:
            return (
                jsonify(
                    {
                        "error": f"Notification {notification_id} not found for user {user_id}"
                    }
                ),
                HTTPStatus.NOT_FOUND,
            )

        return "", HTTPStatus.NO_CONTENT

    except ValidationError as err:
        return jsonify({"errors": err.errors()}), HTTPStatus.UNPROCESSABLE_ENTITY
