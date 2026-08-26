from http import HTTPStatus

import redis
from asgiref.wsgi import WsgiToAsgi
from flask import Flask, jsonify

from app.config.settings import settings
from app.database.connection import db_session
from app.routes.channels import channels_bp
from app.routes.events import events_bp
from app.routes.logs import logs_bp


def create_app():
    app = Flask(__name__)

    redis_pool = redis.ConnectionPool.from_url(
        settings.REDIS_URL, decode_responses=True
    )
    app.redis_client = redis.Redis(connection_pool=redis_pool)

    app.register_blueprint(events_bp)
    app.register_blueprint(channels_bp)
    app.register_blueprint(logs_bp)

    @app.teardown_appcontext
    def shutdown_session(exception=None):
        db_session.remove()

    @app.get("/health/")
    def health_check():
        return jsonify({"status": "ok"}), HTTPStatus.OK

    return app


asgi_app = WsgiToAsgi(create_app())
