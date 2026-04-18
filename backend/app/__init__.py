"""
Flask application factory for the AI Communication Improvement Platform backend.
"""
from flask import Flask
from flask_cors import CORS

from backend.config import config_by_name


def create_app(config_name=None):
    config_name = config_name or "default"
    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])

    # Allow credentials so HttpOnly cookies are sent cross-origin.
    # Origins are restricted to CORS_ORIGINS (defaults to localhost:5173).
    allowed_origins = app.config.get("CORS_ORIGINS") or ["http://localhost:5173"]
    CORS(
        app,
        resources={r"/api/*": {"origins": allowed_origins}},
        supports_credentials=True,
    )

    from backend.app.routes import register_routes
    register_routes(app)

    return app
