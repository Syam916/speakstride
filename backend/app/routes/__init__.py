from backend.app.routes.health import bp as health_bp
from backend.app.routes.auth import bp as auth_bp
from backend.app.routes.users import bp as users_bp
from backend.app.routes.transcripts import bp as transcripts_bp
from backend.app.routes.sessions import bp as sessions_bp
from backend.app.routes.analytics import bp as analytics_bp
from backend.app.routes.mfa import bp as mfa_bp


def register_routes(app):
    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(mfa_bp, url_prefix="/api/auth/mfa")
    app.register_blueprint(users_bp, url_prefix="/api/users")
    app.register_blueprint(transcripts_bp, url_prefix="/api/transcripts")
    app.register_blueprint(sessions_bp, url_prefix="/api/sessions")
    app.register_blueprint(analytics_bp, url_prefix="/api/analytics")
