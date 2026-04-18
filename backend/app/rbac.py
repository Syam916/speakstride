"""Role checks for JWT-authenticated routes."""
from functools import wraps

from flask import jsonify

from backend.app.jwt_util import get_access_payload


def require_roles(*allowed_roles: str):
    """Return 403 if the access token role is not in ``allowed_roles``."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            payload = get_access_payload()
            if not payload:
                return jsonify({"message": "Authentication required"}), 401
            role = payload.get("role") or "users"
            if role in ("learner", "trainer", "user"):
                role = "users"
            if role not in allowed_roles:
                return jsonify({"message": "Forbidden"}), 403
            return view_func(*args, **kwargs)

        return wrapped

    return decorator
