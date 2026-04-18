from flask import Blueprint, jsonify

from backend.app.rbac import require_roles

bp = Blueprint("health", __name__)


@bp.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "speakstride-backend"})


@bp.route("/admin/ping", methods=["GET"])
@require_roles("admin")
def admin_ping():
    """Example RBAC-protected route (admin only)."""
    return jsonify({"ok": True, "scope": "admin"}), 200
