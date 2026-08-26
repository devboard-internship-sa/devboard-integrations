import secrets
from http import HTTPStatus

from flask import jsonify, request

from app.config.settings import settings


def verify_internal_service_key():
    """Validates the X-Internal-Service-Key header synchronously for Flask."""
    provided_key = request.headers.get("X-Internal-Service-Key")

    expected_key = settings.INTERNAL_SERVICE_SECRET.get_secret_value()

    if not provided_key or not secrets.compare_digest(provided_key, expected_key):
        return (
            jsonify({"error": "Invalid or missing internal service key"}),
            HTTPStatus.UNAUTHORIZED,
        )
