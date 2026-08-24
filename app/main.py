from http import HTTPStatus

import redis
from asgiref.wsgi import WsgiToAsgi
from flask import Flask, jsonify

from app.config import settings
from app.routes.notifications import notifications_bp


def create_app():
    app = Flask(__name__)

    redis_pool = redis.ConnectionPool.from_url(
        settings.REDIS_URL, decode_responses=True
    )
    app.redis_client = redis.Redis(connection_pool=redis_pool)

    app.register_blueprint(notifications_bp)

    @app.get("/health/")
    def health_check():
        return jsonify({"status": "ok"}), HTTPStatus.OK

    return app


asgi_app = WsgiToAsgi(create_app())
