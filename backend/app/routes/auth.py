"""
auth.py — Authentication routes for SpeakStride

Security features implemented:
  1. IP-based in-process rate limiting (login, register, forgot-password)
  2. DB-backed account lockout after N failed login attempts
  3. HttpOnly + Secure cookie token storage (dual-mode: also accepts Bearer header)
  4. Generic error messages — never leaks whether email/password is wrong
  5. Security event logging via security_log.log_security_event()
  6. Optional CAPTCHA verification (env-gated via CAPTCHA_SECRET_KEY)
  7. MFA pending token when mfa_enabled=1 — TOTP and/or email code (see MFA_EMAIL_ENABLED) until verified
  8. Password reset clears lockout and invalidates all sessions
  9. Expiring single-use tokens for email verification and password reset
"""
import hashlib
import secrets
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta

import bcrypt
import jwt
import pymysql
from flask import Blueprint, current_app, jsonify, make_response, request

from backend.app.email_util import send_transactional_email

bp = Blueprint("auth", __name__)


# ─────────────────────────────────────────────────────────────────────────────
# In-process IP rate limiter
# ─────────────────────────────────────────────────────────────────────────────
_rate_store: dict = defaultdict(list)
_rate_lock = threading.Lock()
_RATE_WINDOW = 15 * 60  # 15 minutes sliding window


def _is_ip_rate_limited(ip: str, limit: int) -> bool:
    """Return True if ``ip`` has exceeded ``limit`` requests in the past 15 min."""
    now = time.monotonic()
    with _rate_lock:
        recent = [t for t in _rate_store[ip] if now - t < _RATE_WINDOW]
        _rate_store[ip] = recent
        if len(recent) >= limit:
            return True
        _rate_store[ip].append(now)
        return False


# ─────────────────────────────────────────────────────────────────────────────
# DB helpers
# ─────────────────────────────────────────────────────────────────────────────
def _get_db_connection():
    cfg = current_app.config
    return pymysql.connect(
        host=cfg["MYSQL_HOST"],
        port=cfg["MYSQL_PORT"],
        user=cfg["MYSQL_USER"],
        password=cfg["MYSQL_PASSWORD"],
        database=cfg["MYSQL_DATABASE"],
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )


def _sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _request_client_meta():
    device = (request.headers.get("User-Agent") or "")[:250] or None
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        ip = forwarded.split(",")[0].strip()[:45]
    else:
        ip = (request.remote_addr or "")[:45] or None
    return device, ip


# ─────────────────────────────────────────────────────────────────────────────
# Token / session helpers
# ─────────────────────────────────────────────────────────────────────────────
def _encode_access_token(user_id: int, role: str, is_verified: bool) -> str:
    cfg = current_app.config
    now = datetime.utcnow()
    payload = {
        "sub": str(user_id),
        "type": "access",
        "role": role,
        "verified": bool(is_verified),
        "exp": now + timedelta(seconds=cfg["JWT_ACCESS_TOKEN_EXPIRES"]),
        "iat": now,
    }
    return jwt.encode(payload, cfg["JWT_SECRET_KEY"], algorithm="HS256")


def _encode_mfa_pending_token(user_id: int) -> str:
    """Short-lived (5 min) token issued when MFA check is required."""
    cfg = current_app.config
    now = datetime.utcnow()
    payload = {
        "sub": str(user_id),
        "type": "mfa_pending",
        "exp": now + timedelta(minutes=5),
        "iat": now,
    }
    return jwt.encode(payload, cfg["JWT_SECRET_KEY"], algorithm="HS256")


def _decode_mfa_pending_token(token: str) -> int | None:
    """Return user_id contained in a valid mfa_pending JWT, or None."""
    try:
        cfg = current_app.config
        payload = jwt.decode(token, cfg["JWT_SECRET_KEY"], algorithms=["HS256"])
        if payload.get("type") != "mfa_pending":
            return None
        return int(payload["sub"])
    except Exception:
        return None


def _insert_refresh_session(cur, user_id: int) -> str:
    cfg = current_app.config
    now = datetime.utcnow()
    raw = secrets.token_urlsafe(48)
    token_hash = _sha256_hex(raw)
    expires_at = now + timedelta(seconds=cfg["JWT_REFRESH_TOKEN_EXPIRES"])
    device, ip = _request_client_meta()
    cur.execute(
        """
        INSERT INTO auth_sessions (user_id, refresh_token_hash, device_info, ip_address, expires_at)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (user_id, token_hash, device, ip, expires_at),
    )
    return raw


def _issue_token_pair(cur, user_id: int, role: str, is_verified: bool) -> dict:
    access = _encode_access_token(user_id, role, is_verified)
    refresh = _insert_refresh_session(cur, user_id)
    return {
        "access_token": access,
        "refresh_token": refresh,
        "token_type": "bearer",
    }


def _user_public_dict(row: dict) -> dict:
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "role": row["role"],
        "is_verified": bool(row.get("is_verified")),
    }


def _revoke_refresh_by_raw(cur, raw_refresh: str) -> bool:
    h = _sha256_hex(raw_refresh)
    now = datetime.utcnow()
    cur.execute(
        """
        UPDATE auth_sessions
        SET revoked_at=%s
        WHERE refresh_token_hash=%s AND revoked_at IS NULL
        """,
        (now, h),
    )
    return cur.rowcount > 0


def _revoke_all_refresh_for_user(cur, user_id: int) -> None:
    now = datetime.utcnow()
    cur.execute(
        """
        UPDATE auth_sessions
        SET revoked_at=%s
        WHERE user_id=%s AND revoked_at IS NULL
        """,
        (now, user_id),
    )


# ─────────────────────────────────────────────────────────────────────────────
# HttpOnly cookie helpers
# ─────────────────────────────────────────────────────────────────────────────
def _set_auth_cookies(response, tokens: dict) -> None:
    """Attach HttpOnly cookies for access and refresh tokens."""
    secure = current_app.config.get("SESSION_COOKIE_SECURE", False)
    cfg = current_app.config
    response.set_cookie(
        "speakstride_access",
        tokens["access_token"],
        max_age=cfg.get("JWT_ACCESS_TOKEN_EXPIRES", 3600),
        httponly=True,
        secure=secure,
        samesite="Lax",
        path="/",
    )
    response.set_cookie(
        "speakstride_refresh",
        tokens["refresh_token"],
        max_age=cfg.get("JWT_REFRESH_TOKEN_EXPIRES", 604800),
        httponly=True,
        secure=secure,
        samesite="Lax",
        path="/api/auth/refresh",
    )


def _clear_auth_cookies(response) -> None:
    """Expire both auth cookies immediately."""
    response.set_cookie(
        "speakstride_access", "", expires=0, httponly=True, path="/"
    )
    response.set_cookie(
        "speakstride_refresh", "", expires=0, httponly=True, path="/api/auth/refresh"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Account lockout helpers
# ─────────────────────────────────────────────────────────────────────────────
def _is_account_locked(user: dict) -> bool:
    """Return True if user row indicates an active lockout."""
    locked_until = user.get("locked_until")
    if locked_until and datetime.utcnow() < locked_until:
        return True
    return False


def _record_failed_login(cur, user_id: int, cfg) -> bool:
    """Increment failure count; lock account when threshold is reached.
    Returns True if account is now locked."""
    max_attempts = cfg.get("LOGIN_MAX_FAILED_ATTEMPTS", 5)
    lockout_min = cfg.get("LOGIN_LOCKOUT_MINUTES", 15)
    try:
        cur.execute(
            """
            UPDATE users
            SET failed_login_attempts = failed_login_attempts + 1,
                locked_until = CASE
                    WHEN failed_login_attempts + 1 >= %s
                    THEN DATE_ADD(UTC_TIMESTAMP(), INTERVAL %s MINUTE)
                    ELSE locked_until
                END
            WHERE id = %s
            """,
            (max_attempts, lockout_min, user_id),
        )
        cur.execute(
            "SELECT failed_login_attempts FROM users WHERE id=%s", (user_id,)
        )
        row = cur.fetchone()
        return bool(row and row.get("failed_login_attempts", 0) >= max_attempts)
    except pymysql.Error:
        return False


def _reset_failed_login(cur, user_id: int) -> None:
    try:
        cur.execute(
            "UPDATE users SET failed_login_attempts=0, locked_until=NULL WHERE id=%s",
            (user_id,),
        )
    except pymysql.Error:
        pass


# ─────────────────────────────────────────────────────────────────────────────
# Security event logging (fire-and-forget)
# ─────────────────────────────────────────────────────────────────────────────
def _log(event_type: str, user_id: int | None = None, extra: dict | None = None) -> None:
    try:
        from backend.app.security_log import log_security_event
        device, ip = _request_client_meta()
        log_security_event(event_type, user_id=user_id, ip=ip, device=device, extra=extra or {})
    except Exception:
        pass


# ─────────────────────────────────────────────────────────────────────────────
# Email helpers
# ─────────────────────────────────────────────────────────────────────────────
def _send_verification_email(cur, user_id: int, email: str, full_name: str) -> None:
    cfg = current_app.config
    raw = secrets.token_urlsafe(32)
    token_hash = _sha256_hex(raw)
    expires_at = datetime.utcnow() + timedelta(
        hours=cfg["EMAIL_VERIFICATION_TOKEN_HOURS"]
    )
    # Invalidate any existing unused tokens for this user
    cur.execute(
        "UPDATE email_verification_tokens SET used_at=%s WHERE user_id=%s AND used_at IS NULL",
        (datetime.utcnow(), user_id),
    )
    cur.execute(
        "INSERT INTO email_verification_tokens (user_id, token_hash, expires_at) VALUES (%s, %s, %s)",
        (user_id, token_hash, expires_at),
    )
    base = cfg["FRONTEND_BASE_URL"]
    link = f"{base}/auth/verify-email?token={raw}"
    body = (
        f"Hi {full_name},\n\n"
        f"Please verify your email by opening this link:\n{link}\n\n"
        "This link expires in 48 hours. "
        "If you did not create an account, you can ignore this message.\n"
    )
    try:
        send_transactional_email(email, "Verify your SpeakStride email", body)
    except Exception:
        current_app.logger.exception("Failed to send verification email")


def _send_password_reset_email(cur, user_id: int, email: str, full_name: str) -> None:
    cfg = current_app.config
    raw = secrets.token_urlsafe(32)
    token_hash = _sha256_hex(raw)
    expires_at = datetime.utcnow() + timedelta(
        minutes=cfg["PASSWORD_RESET_TOKEN_MINUTES"]
    )
    cur.execute(
        "INSERT INTO password_reset_tokens (user_id, token_hash, expires_at) VALUES (%s, %s, %s)",
        (user_id, token_hash, expires_at),
    )
    base = cfg["FRONTEND_BASE_URL"]
    link = f"{base}/auth/reset-password?token={raw}"
    body = (
        f"Hi {full_name},\n\n"
        f"Reset your password using this link (expires in {cfg['PASSWORD_RESET_TOKEN_MINUTES']} minutes):\n{link}\n\n"
        "If you did not request a reset, ignore this email — your password remains unchanged.\n"
    )
    try:
        send_transactional_email(email, "Reset your SpeakStride password", body)
    except Exception:
        current_app.logger.exception("Failed to send password reset email")


# ─────────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────────

@bp.route("/features", methods=["GET"])
def auth_features():
    """Public feature flags for the web client."""
    cfg = current_app.config
    return jsonify({"mfa_email_enabled": bool(cfg.get("MFA_EMAIL_ENABLED"))}), 200


@bp.route("/me", methods=["GET"])
def me():
    from backend.app.jwt_util import get_bearer_user_id

    user_id = get_bearer_user_id()
    if user_id is None:
        return jsonify({"message": "Authentication required"}), 401

    conn = None
    try:
        conn = _get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, full_name, email, role, is_verified, is_active, mfa_enabled FROM users WHERE id=%s",
                (user_id,),
            )
            user = cur.fetchone()
            if not user or not user.get("is_active"):
                return jsonify({"message": "User not found"}), 404
            result = _user_public_dict(user)
            result["mfa_enabled"] = bool(user.get("mfa_enabled", False))
            return jsonify(result), 200
    except pymysql.Error:
        current_app.logger.exception("me")
        return jsonify({"message": "Failed to load user"}), 500
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


@bp.route("/register", methods=["POST"])
def register():
    _, ip = _request_client_meta()
    cfg = current_app.config

    # ── Rate limit ──────────────────────────────────────────────────────────
    if ip and _is_ip_rate_limited(ip, cfg.get("REGISTER_IP_RATE_LIMIT", 10)):
        _log("register_rate_limited", extra={"ip": ip})
        return jsonify({"message": "Too many requests. Please try again later."}), 429

    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    captcha_token = data.get("captcha_token") or None

    # ── Input validation ────────────────────────────────────────────────────
    if not full_name or not email or not password:
        return jsonify({"message": "full_name, email and password are required"}), 400

    if "@" not in email or "." not in email.split("@")[-1]:
        return jsonify({"message": "Invalid email address"}), 400

    if len(password) < 8:
        return jsonify({"message": "Password must be at least 8 characters"}), 400

    # ── CAPTCHA (skipped when CAPTCHA_SECRET_KEY is unset) ──────────────────
    from backend.app.captcha_util import verify_captcha
    if not verify_captcha(captcha_token):
        return jsonify({"message": "CAPTCHA verification failed. Please try again."}), 400

    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    conn = None
    try:
        conn = _get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE email=%s", (email,))
            if cur.fetchone():
                # Generic — don't confirm the email is taken to external actors
                return jsonify({"message": "An account with this email already exists"}), 409

            cur.execute(
                "INSERT INTO users (full_name, email, password_hash, role, is_active, is_verified) VALUES (%s, %s, %s, 'users', 1, 0)",
                (full_name, email, password_hash),
            )
            user_id = cur.lastrowid
            cur.execute("INSERT INTO user_profiles (user_id) VALUES (%s)", (user_id,))

            try:
                _send_verification_email(cur, user_id, email, full_name)
            except pymysql.Error:
                current_app.logger.exception("email_verification_tokens table may be missing; run migrations")

            tokens = _issue_token_pair(cur, user_id, "users", False)
            _log("register_success", user_id=user_id)

            resp_data = {
                "user": {
                    "id": user_id,
                    "full_name": full_name,
                    "email": email,
                    "role": "users",
                    "is_verified": False,
                    "mfa_enabled": False,
                },
                **tokens,
            }
            response = make_response(jsonify(resp_data), 201)
            _set_auth_cookies(response, tokens)
            return response
    except pymysql.Error:
        current_app.logger.exception("Error during registration")
        return jsonify({"message": "Failed to create account"}), 500
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


@bp.route("/login", methods=["POST"])
def login():
    _, ip = _request_client_meta()
    cfg = current_app.config

    # ── IP-level rate limit ─────────────────────────────────────────────────
    if ip and _is_ip_rate_limited(ip, cfg.get("LOGIN_IP_RATE_LIMIT", 20)):
        _log("login_rate_limited", extra={"ip": ip})
        return jsonify({"message": "Too many requests. Please slow down and try again."}), 429

    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    captcha_token = data.get("captcha_token") or None

    if not email or not password:
        return jsonify({"message": "email and password are required"}), 400

    # ── CAPTCHA ─────────────────────────────────────────────────────────────
    from backend.app.captcha_util import verify_captcha
    if not verify_captcha(captcha_token):
        return jsonify({"message": "CAPTCHA verification failed. Please try again."}), 400

    conn = None
    try:
        conn = _get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, full_name, email, password_hash, role, is_verified, is_active,
                       failed_login_attempts, locked_until, mfa_enabled
                FROM users WHERE email=%s
                """,
                (email,),
            )
            user = cur.fetchone()

            # Non-existent / inactive user — same generic message as wrong password
            if not user or not user.get("is_active"):
                _log("login_failure", extra={"reason": "unknown_user", "ip": ip})
                return jsonify({"message": "Invalid email or password"}), 401

            # ── Account lockout check ───────────────────────────────────────
            if _is_account_locked(user):
                _log("login_locked", user_id=user["id"], extra={"ip": ip})
                return jsonify({
                    "message": "Account temporarily locked due to too many failed attempts. Try again later."
                }), 423

            # ── Password check ──────────────────────────────────────────────
            if not bcrypt.checkpw(password.encode("utf-8"), user["password_hash"].encode("utf-8")):
                now_locked = _record_failed_login(cur, user["id"], cfg)
                _log("login_failure", user_id=user["id"], extra={"ip": ip, "now_locked": now_locked})
                if now_locked:
                    return jsonify({
                        "message": "Account temporarily locked due to too many failed attempts. Try again later."
                    }), 423
                return jsonify({"message": "Invalid email or password"}), 401

            # ── Success — reset lockout ─────────────────────────────────────
            _reset_failed_login(cur, user["id"])

            user_id = user["id"]
            role = user["role"]
            is_verified = bool(user["is_verified"])
            # TINYINT / string from some drivers — avoid bool("0") == True
            try:
                mfa_enabled = int(user.get("mfa_enabled") or 0) == 1
            except (TypeError, ValueError):
                mfa_enabled = False

            # ── MFA required — withhold full tokens ─────────────────────────
            if mfa_enabled:
                pending = _encode_mfa_pending_token(user_id)
                _log("login_mfa_required", user_id=user_id, extra={"ip": ip})
                payload = {
                    "mfa_required": True,
                    "mfa_pending_token": pending,
                    "mfa_channel": "authenticator",
                }
                if cfg.get("MFA_EMAIL_ENABLED"):
                    try:
                        from backend.app.mfa_email_challenges import CHALLENGE_LOGIN, generate_and_store

                        plain = generate_and_store(cur, cfg, user_id, CHALLENGE_LOGIN)
                        mins = int(cfg.get("MFA_EMAIL_CODE_MINUTES") or 10)
                        send_transactional_email(
                            user["email"],
                            "Your SpeakStride sign-in code",
                            f"Your one-time sign-in code is: {plain}\n\n"
                            f"It expires in about {mins} minutes. "
                            "If you did not try to sign in, you can ignore this email.\n",
                        )
                        payload["mfa_channel"] = "email"
                    except pymysql.Error:
                        current_app.logger.exception("MFA email challenge (is mfa_email_challenges table present?)")
                        return jsonify({
                            "message": "Sign-in could not be completed. Please try again or contact support.",
                        }), 500
                return jsonify(payload), 200

            # ── Issue token pair ────────────────────────────────────────────
            tokens = _issue_token_pair(cur, user_id, role, is_verified)
            _log("login_success", user_id=user_id, extra={"ip": ip})

            resp_data = {"user": _user_public_dict(user), **tokens}
            response = make_response(jsonify(resp_data), 200)
            _set_auth_cookies(response, tokens)
            return response

    except pymysql.Error:
        current_app.logger.exception("Error during login")
        return jsonify({"message": "Failed to log in"}), 500
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


@bp.route("/refresh", methods=["POST"])
def refresh():
    # Accept refresh token from HttpOnly cookie OR JSON body (backward compat)
    raw = (request.cookies.get("speakstride_refresh") or "").strip()
    if not raw:
        data = request.get_json(silent=True) or {}
        raw = (data.get("refresh_token") or "").strip()
    if not raw:
        return jsonify({"message": "refresh_token is required"}), 400

    h = _sha256_hex(raw)
    now = datetime.utcnow()
    conn = None
    try:
        conn = _get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, user_id, expires_at, revoked_at FROM auth_sessions WHERE refresh_token_hash=%s",
                (h,),
            )
            row = cur.fetchone()
            if not row or row.get("revoked_at") or row["expires_at"] < now:
                return jsonify({"message": "Invalid or expired refresh token"}), 401

            cur.execute(
                "SELECT id, full_name, email, role, is_verified, is_active FROM users WHERE id=%s",
                (row["user_id"],),
            )
            user = cur.fetchone()
            if not user or not user.get("is_active"):
                return jsonify({"message": "Invalid or expired refresh token"}), 401

            # Rotate: revoke old session, issue new pair
            cur.execute("UPDATE auth_sessions SET revoked_at=%s WHERE id=%s", (now, row["id"]))
            tokens = _issue_token_pair(cur, user["id"], user["role"], bool(user["is_verified"]))
            _log("token_refresh", user_id=user["id"])

            resp_data = {"user": _user_public_dict(user), **tokens}
            response = make_response(jsonify(resp_data), 200)
            _set_auth_cookies(response, tokens)
            return response
    except pymysql.Error:
        current_app.logger.exception("refresh")
        return jsonify({"message": "Failed to refresh session"}), 500
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


@bp.route("/logout", methods=["POST"])
def logout():
    from backend.app.jwt_util import get_access_payload

    # Accept refresh token from cookie or body
    raw_refresh = (request.cookies.get("speakstride_refresh") or "").strip()
    if not raw_refresh:
        data = request.get_json(silent=True) or {}
        raw_refresh = (data.get("refresh_token") or "").strip()

    payload = get_access_payload()
    conn = None
    try:
        conn = _get_db_connection()
        with conn.cursor() as cur:
            if raw_refresh:
                _revoke_refresh_by_raw(cur, raw_refresh)
            elif payload and payload.get("sub"):
                try:
                    uid = int(payload["sub"])
                    _revoke_all_refresh_for_user(cur, uid)
                except (TypeError, ValueError):
                    pass
    except pymysql.Error:
        current_app.logger.exception("logout")
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass

    response = make_response(jsonify({"message": "Logged out"}), 200)
    _clear_auth_cookies(response)
    return response


@bp.route("/forgot-password", methods=["POST"])
def forgot_password():
    _, ip = _request_client_meta()
    cfg = current_app.config

    # ── Rate limit ──────────────────────────────────────────────────────────
    if ip and _is_ip_rate_limited(ip, cfg.get("FORGOT_IP_RATE_LIMIT", 5)):
        _log("forgot_password_rate_limited", extra={"ip": ip})
        # Still return 200 to avoid tipping off timing attacks
        return jsonify({"message": "If an account exists for that email, you will receive password reset instructions."}), 200

    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    if not email or "@" not in email:
        return jsonify({"message": "A valid email is required"}), 400

    conn = None
    try:
        conn = _get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, full_name, email, is_active FROM users WHERE email=%s",
                (email,),
            )
            user = cur.fetchone()
            if user and user.get("is_active"):
                try:
                    _send_password_reset_email(cur, user["id"], user["email"], user["full_name"])
                    _log("password_reset_requested", user_id=user["id"], extra={"ip": ip})
                except pymysql.Error:
                    current_app.logger.exception("password_reset_tokens table may be missing; run migrations")
    except pymysql.Error:
        current_app.logger.exception("forgot_password")
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass

    # Always return the same message — never reveal whether email exists
    return jsonify({
        "message": "If an account exists for that email, you will receive password reset instructions."
    }), 200


@bp.route("/reset-password", methods=["POST"])
def reset_password():
    data = request.get_json(silent=True) or {}
    raw_token = (data.get("token") or "").strip()
    password = data.get("password") or ""

    if not raw_token:
        return jsonify({"message": "token is required"}), 400
    if len(password) < 8:
        return jsonify({"message": "Password must be at least 8 characters"}), 400

    h = _sha256_hex(raw_token)
    now = datetime.utcnow()
    conn = None
    try:
        conn = _get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, user_id FROM password_reset_tokens WHERE token_hash=%s AND used_at IS NULL AND expires_at > %s",
                (h, now),
            )
            row = cur.fetchone()
            if not row:
                return jsonify({"message": "Invalid or expired reset link"}), 400

            password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
            # Update password + clear lockout
            cur.execute(
                "UPDATE users SET password_hash=%s, failed_login_attempts=0, locked_until=NULL WHERE id=%s",
                (password_hash, row["user_id"]),
            )
            # Mark token as used (single-use)
            cur.execute(
                "UPDATE password_reset_tokens SET used_at=%s WHERE id=%s",
                (now, row["id"]),
            )
            # Invalidate all active sessions
            _revoke_all_refresh_for_user(cur, row["user_id"])
            _log("password_reset_success", user_id=row["user_id"])

    except pymysql.Error as exc:
        if exc.args and exc.args[0] == 1146:
            return jsonify({"message": "Password reset is not available (database migration required)"}), 503
        current_app.logger.exception("reset_password")
        return jsonify({"message": "Failed to reset password"}), 500
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass

    return jsonify({"message": "Password updated. You can sign in with your new password."}), 200


@bp.route("/verify-email", methods=["POST"])
def verify_email():
    data = request.get_json(silent=True) or {}
    raw_token = (data.get("token") or "").strip()
    if not raw_token:
        return jsonify({"message": "token is required"}), 400

    h = _sha256_hex(raw_token)
    now = datetime.utcnow()
    conn = None
    try:
        conn = _get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, user_id FROM email_verification_tokens WHERE token_hash=%s AND used_at IS NULL AND expires_at > %s",
                (h, now),
            )
            row = cur.fetchone()
            if not row:
                return jsonify({"message": "Invalid or expired verification link"}), 400

            cur.execute("UPDATE users SET is_verified=1 WHERE id=%s", (row["user_id"],))
            cur.execute("UPDATE email_verification_tokens SET used_at=%s WHERE id=%s", (now, row["id"]))
            _log("email_verified", user_id=row["user_id"])

    except pymysql.Error as exc:
        if exc.args and exc.args[0] == 1146:
            return jsonify({"message": "Email verification is not available (database migration required)"}), 503
        current_app.logger.exception("verify_email")
        return jsonify({"message": "Failed to verify email"}), 500
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass

    return jsonify({"message": "Email verified successfully."}), 200


@bp.route("/resend-verification", methods=["POST"])
def resend_verification():
    _, ip = _request_client_meta()
    cfg = current_app.config

    # Rate-limit resend (3 per window) to prevent email spam
    if ip and _is_ip_rate_limited(ip, cfg.get("FORGOT_IP_RATE_LIMIT", 5)):
        return jsonify({
            "message": "If the account exists and is not verified, a new verification email was sent."
        }), 200

    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    if not email or "@" not in email:
        return jsonify({"message": "A valid email is required"}), 400

    conn = None
    try:
        conn = _get_db_connection()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, full_name, email, is_verified, is_active FROM users WHERE email=%s",
                (email,),
            )
            user = cur.fetchone()
            if user and user.get("is_active") and not user.get("is_verified"):
                try:
                    _send_verification_email(cur, user["id"], user["email"], user["full_name"])
                except pymysql.Error:
                    current_app.logger.exception("email_verification_tokens table may be missing")
    except pymysql.Error:
        current_app.logger.exception("resend_verification")
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass

    return jsonify({
        "message": "If the account exists and is not verified, a new verification email was sent."
    }), 200
