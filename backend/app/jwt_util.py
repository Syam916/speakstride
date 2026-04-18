"""Decode JWT access tokens from the Authorization header OR HttpOnly cookie.

Priority: Authorization: Bearer <token>  →  speakstride_access cookie
This ensures backward-compat with existing localStorage-based clients while
also supporting the new HttpOnly cookie flow.
"""
import jwt
from flask import current_app, request


def get_access_payload() -> dict | None:
    # 1. Try Authorization: Bearer header (existing clients / API tools)
    auth_header = (request.headers.get("Authorization") or "").strip()
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
    else:
        # 2. Fall back to HttpOnly cookie (new secure flow)
        token = (request.cookies.get("speakstride_access") or "").strip()

    if not token:
        return None
    try:
        payload = jwt.decode(
            token, current_app.config["JWT_SECRET_KEY"], algorithms=["HS256"]
        )
        if payload.get("type") and payload.get("type") != "access":
            return None
        return payload
    except Exception:
        return None


def get_bearer_user_id() -> int | None:
    payload = get_access_payload()
    if not payload:
        return None
    sub = payload.get("sub")
    if sub is None:
        return None
    try:
        return int(sub)
    except (TypeError, ValueError):
        return None
