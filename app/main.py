from http import HTTPStatus

import redis
from asgiref.wsgi import WsgiToAsgi
from flask import Flask, jsonify
from sqlalchemy import text

from app.config.internal import verify_internal_service_key
from app.config.logging import logger
from app.config.settings import settings
from app.database.connection import db_session
from app.routes.channels import channels_bp
from app.routes.cleanup import cleanup_bp
from app.routes.events import events_bp
from app.routes.inbound_webhooks import inbound_config_bp
from app.routes.logs import logs_bp
from app.routes.notifications import notifications_bp
from app.routes.webhooks import webhooks_bp


def create_app():
    app = Flask(__name__)

    redis_pool = redis.ConnectionPool.from_url(
        settings.REDIS_URL, decode_responses=True
    )
    app.redis_client = redis.Redis(connection_pool=redis_pool)

    app.register_blueprint(events_bp)
    app.register_blueprint(channels_bp)
    app.register_blueprint(logs_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(inbound_config_bp)
    app.register_blueprint(webhooks_bp)
    app.register_blueprint(cleanup_bp)

    @app.teardown_appcontext
    def shutdown_session(exception=None):
        db_session.remove()

    @app.get("/api/health/")
    def health_check():
        """
        Health check verifying database and Redis connectivity.
        Returns 200 if both are reachable, 503 if either backend fails.
        """
        auth_error = verify_internal_service_key()
        if auth_error:
            return auth_error

        services_status = {
            "database": "unhealthy",
            "redis": "unhealthy",
        }
        is_healthy = True

        try:
            db_session.execute(text("SELECT 1"))
            services_status["database"] = "healthy"
        except Exception as err:
            logger.error(f"Health check: PostgreSQL unreachable: {err}", exc_info=True)
            services_status["database"] = "unhealthy"
            is_healthy = False

        try:
            if app.redis_client.ping():
                services_status["redis"] = "healthy"
            else:
                logger.error("Health check: Redis ping returned False")
                services_status["redis"] = "unhealthy"
                is_healthy = False
        except Exception as err:
            logger.error(f"Health check: Redis unreachable: {err}", exc_info=True)
            services_status["redis"] = "unhealthy"
            is_healthy = False

        response_payload = {
            "status": "healthy" if is_healthy else "unhealthy",
            "services": services_status,
        }

        status_code = HTTPStatus.OK if is_healthy else HTTPStatus.SERVICE_UNAVAILABLE
        return jsonify(response_payload), status_code

    return app


asgi_app = WsgiToAsgi(create_app())
