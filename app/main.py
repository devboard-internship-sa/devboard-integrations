from http import HTTPStatus

from asgiref.wsgi import WsgiToAsgi
from flask import Flask, jsonify

from app.routes.notifications import notifications_bp


def create_app():
    app = Flask(__name__)

    app.register_blueprint(notifications_bp)

    @app.get("/health/")
    def health_check():
        return jsonify({"status": "ok"}), HTTPStatus.OK

    return app


asgi_app = WsgiToAsgi(create_app())
