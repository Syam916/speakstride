"""
mfa.py — Multi-Factor Authentication (TOTP app and/or email codes)

When MFA_EMAIL_ENABLED is set in the environment, login and setup use emailed 6-digit codes
(stored in mfa_email_challenges). Otherwise behavior is TOTP-only (pyotp + QR).

Endpoints:
  POST /api/auth/mfa/setup         — start MFA (email code or TOTP QR based on config)
  POST /api/auth/mfa/verify-setup  — confirm code to enable MFA
  POST /api/auth/mfa/disable       — disable MFA (OTP or emailed disable code)
  POST /api/auth/mfa/validate      — second step after password login (mfa_pending_token + code)

If pyotp is not installed, TOTP paths return 503; email MFA still works when MFA_EMAIL_ENABLED is on.
"""
import io
import base64

import pymysql
from flask import Blueprint, current_app, jsonify, make_response, request

bp = Blueprint("mfa", __name__)

try:
    import pyotp
    import qrcode
    _MFA_AVAILABLE = True
except ImportError:
    _MFA_AVAILABLE = False


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────
def _get_db():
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


def _current_user_id() -> int | None:
    from backend.app.jwt_util import get_bearer_user_id
    return get_bearer_user_id()


def _user_id_from_pending(token: str) -> int | None:
    from backend.app.routes.auth import _decode_mfa_pending_token
    return _decode_mfa_pending_token(token)


def _unavailable():
    return jsonify({"message": "MFA is not available. Install pyotp and qrcode[pil]."}), 503


def _log(event_type: str, user_id: int | None = None) -> None:
    try:
        from backend.app.security_log import log_security_event
        from flask import request as r
        forwarded = r.headers.get("X-Forwarded-For")
        ip = (forwarded.split(",")[0].strip() if forwarded else r.remote_addr or "")[:45]
        device = (r.headers.get("User-Agent") or "")[:250]
        log_security_event(event_type, user_id=user_id, ip=ip or None, device=device or None)
    except Exception:
        pass


# ─────────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────────

@bp.route("/setup", methods=["POST"])
def mfa_setup():
    """Start MFA enrollment: emailed code (MFA_EMAIL_ENABLED) or TOTP QR."""
    user_id = _current_user_id()
    if user_id is None:
        return jsonify({"message": "Authentication required"}), 401

    if current_app.config.get("MFA_EMAIL_ENABLED"):
        conn = None
        try:
            from backend.app.email_util import send_transactional_email
            from backend.app.mfa_email_challenges import CHALLENGE_SETUP, generate_and_store

            cfg = current_app.config
            conn = _get_db()
            with conn.cursor() as cur:
                cur.execute("SELECT email, mfa_enabled FROM users WHERE id=%s", (user_id,))
                user = cur.fetchone()
                if not user:
                    return jsonify({"message": "User not found"}), 404
                if user.get("mfa_enabled"):
                    return jsonify({"message": "MFA is already enabled. Disable it first to re-configure."}), 409

                cur.execute("UPDATE users SET mfa_secret=NULL, mfa_enabled=0 WHERE id=%s", (user_id,))
                plain = generate_and_store(cur, cfg, user_id, CHALLENGE_SETUP)
                mins = int(cfg.get("MFA_EMAIL_CODE_MINUTES") or 10)
                send_transactional_email(
                    user["email"],
                    "Your SpeakStride MFA setup code",
                    f"Your verification code is: {plain}\n\n"
                    f"It expires in about {mins} minutes.\n",
                )
                return jsonify({
                    "mfa_method": "email",
                    "message": "We sent a 6-digit code to your email. Enter it to finish enabling MFA.",
                }), 200
        except pymysql.Error:
            current_app.logger.exception("mfa_setup email")
            return jsonify({"message": "Failed to set up MFA"}), 500
        finally:
            if conn:
                try:
                    conn.close()
                except Exception:
                    pass

    if not _MFA_AVAILABLE:
        return _unavailable()

    conn = None
    try:
        conn = _get_db()
        with conn.cursor() as cur:
            cur.execute("SELECT email, mfa_enabled FROM users WHERE id=%s", (user_id,))
            user = cur.fetchone()
            if not user:
                return jsonify({"message": "User not found"}), 404
            if user.get("mfa_enabled"):
                return jsonify({"message": "MFA is already enabled. Disable it first to re-configure."}), 409

            secret = pyotp.random_base32()
            totp = pyotp.TOTP(secret)
            uri = totp.provisioning_uri(name=user["email"], issuer_name="SpeakStride")

            # Build QR code PNG → base64
            img = qrcode.make(uri)
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            qr_b64 = base64.b64encode(buf.getvalue()).decode()

            # Persist secret (not yet active — user must verify-setup)
            cur.execute("UPDATE users SET mfa_secret=%s, mfa_enabled=0 WHERE id=%s", (secret, user_id))

            return jsonify({
                "secret": secret,
                "qr_code": f"data:image/png;base64,{qr_b64}",
                "uri": uri,
                "message": "Scan the QR code with your authenticator app, then call /mfa/verify-setup with the 6-digit code.",
            }), 200
    except pymysql.Error:
        current_app.logger.exception("mfa_setup")
        return jsonify({"message": "Failed to set up MFA"}), 500
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


@bp.route("/verify-setup", methods=["POST"])
def mfa_verify_setup():
    """Confirm emailed or TOTP code to activate MFA."""
    user_id = _current_user_id()
    if user_id is None:
        return jsonify({"message": "Authentication required"}), 401

    data = request.get_json(silent=True) or {}
    code = (data.get("code") or "").strip()
    if not code:
        return jsonify({"message": "OTP code is required"}), 400

    conn = None
    try:
        conn = _get_db()
        cfg = current_app.config
        with conn.cursor() as cur:
            if cfg.get("MFA_EMAIL_ENABLED"):
                from backend.app.mfa_email_challenges import CHALLENGE_SETUP, verify_and_consume

                if verify_and_consume(cur, cfg, user_id, CHALLENGE_SETUP, code):
                    cur.execute(
                        "UPDATE users SET mfa_enabled=1, mfa_secret=NULL WHERE id=%s",
                        (user_id,),
                    )
                    _log("mfa_enabled", user_id=user_id)
                    return jsonify({
                        "message": "MFA enabled successfully. All future logins will require a second step.",
                    }), 200
                return jsonify({"message": "Invalid or expired code. Start setup again to receive a new code."}), 400

            if not _MFA_AVAILABLE:
                return _unavailable()

            cur.execute("SELECT mfa_secret, mfa_enabled FROM users WHERE id=%s", (user_id,))
            row = cur.fetchone()
            if not row or not row.get("mfa_secret"):
                return jsonify({"message": "MFA setup not initiated. Call /mfa/setup first."}), 400
            if row.get("mfa_enabled"):
                return jsonify({"message": "MFA is already enabled"}), 409

            totp = pyotp.TOTP(row["mfa_secret"])
            if not totp.verify(code, valid_window=1):
                return jsonify({"message": "Invalid OTP code. Please try again."}), 400

            cur.execute("UPDATE users SET mfa_enabled=1 WHERE id=%s", (user_id,))
            _log("mfa_enabled", user_id=user_id)
            return jsonify({"message": "MFA enabled successfully. All future logins will require an OTP."}), 200
    except pymysql.Error:
        current_app.logger.exception("mfa_verify_setup")
        return jsonify({"message": "Failed to enable MFA"}), 500
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


@bp.route("/disable", methods=["POST"])
def mfa_disable():
    """Disable MFA. TOTP users enter an app code; email-only MFA uses a code sent to email."""
    user_id = _current_user_id()
    if user_id is None:
        return jsonify({"message": "Authentication required"}), 401

    data = request.get_json(silent=True) or {}
    code = (data.get("code") or "").strip()

    conn = None
    try:
        conn = _get_db()
        cfg = current_app.config
        with conn.cursor() as cur:
            cur.execute(
                "SELECT mfa_secret, mfa_enabled, email FROM users WHERE id=%s",
                (user_id,),
            )
            row = cur.fetchone()
            if not row or not row.get("mfa_enabled"):
                return jsonify({"message": "MFA is not enabled for this account"}), 400

            has_secret = bool(row.get("mfa_secret"))
            email_only = cfg.get("MFA_EMAIL_ENABLED") and not has_secret

            if email_only:
                from backend.app.email_util import send_transactional_email
                from backend.app.mfa_email_challenges import CHALLENGE_DISABLE, generate_and_store, verify_and_consume

                if not code:
                    plain = generate_and_store(cur, cfg, user_id, CHALLENGE_DISABLE)
                    mins = int(cfg.get("MFA_EMAIL_CODE_MINUTES") or 10)
                    send_transactional_email(
                        row["email"],
                        "Confirm disabling MFA on SpeakStride",
                        f"Your code to disable MFA is: {plain}\n\n"
                        f"It expires in about {mins} minutes. If you did not request this, secure your account.\n",
                    )
                    return jsonify({
                        "code_sent": True,
                        "message": "Check your email for a code, then submit disable again with that code.",
                    }), 200
                if not verify_and_consume(cur, cfg, user_id, CHALLENGE_DISABLE, code):
                    return jsonify({"message": "Invalid or expired code"}), 400
            elif row.get("mfa_secret"):
                if not _MFA_AVAILABLE:
                    return jsonify({"message": "MFA is not available on this server."}), 503
                if not code:
                    return jsonify({"message": "OTP code is required to disable MFA"}), 400
                totp = pyotp.TOTP(row["mfa_secret"])
                if not totp.verify(code, valid_window=1):
                    return jsonify({"message": "Invalid OTP code"}), 400
            else:
                return jsonify({"message": "MFA configuration error. Please contact support."}), 500

            cur.execute("UPDATE users SET mfa_enabled=0, mfa_secret=NULL WHERE id=%s", (user_id,))
            _log("mfa_disabled", user_id=user_id)
            return jsonify({"message": "MFA disabled successfully"}), 200
    except pymysql.Error:
        current_app.logger.exception("mfa_disable")
        return jsonify({"message": "Failed to disable MFA"}), 500
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass


@bp.route("/validate", methods=["POST"])
def mfa_validate():
    """
    Validate email code and/or TOTP after password-verified login.
    Exchanges mfa_pending_token + code for full access/refresh tokens.
    """
    data = request.get_json(silent=True) or {}
    pending_token = (data.get("mfa_pending_token") or "").strip()
    code = (data.get("code") or "").strip()

    if not pending_token or not code:
        return jsonify({"message": "mfa_pending_token and code are required"}), 400

    user_id = _user_id_from_pending(pending_token)
    if user_id is None:
        return jsonify({"message": "Invalid or expired MFA session. Please log in again."}), 401

    conn = None
    try:
        conn = _get_db()
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, full_name, email, role, is_verified, is_active, mfa_secret FROM users WHERE id=%s",
                (user_id,),
            )
            user = cur.fetchone()
            if not user or not user.get("is_active"):
                return jsonify({"message": "Invalid or expired MFA session. Please log in again."}), 401

            cfg = current_app.config
            ok = False
            if cfg.get("MFA_EMAIL_ENABLED"):
                from backend.app.mfa_email_challenges import CHALLENGE_LOGIN, verify_and_consume

                ok = verify_and_consume(cur, cfg, user_id, CHALLENGE_LOGIN, code)

            if not ok and user.get("mfa_secret") and _MFA_AVAILABLE:
                totp = pyotp.TOTP(user["mfa_secret"])
                ok = totp.verify(code, valid_window=1)

            if not ok:
                if not user.get("mfa_secret") and not cfg.get("MFA_EMAIL_ENABLED"):
                    return jsonify({"message": "MFA secret not found. Please contact support."}), 500
                _log("mfa_failure", user_id=user_id)
                return jsonify({"message": "Invalid OTP code"}), 401

            from backend.app.routes.auth import _issue_token_pair, _user_public_dict, _set_auth_cookies
            tokens = _issue_token_pair(cur, user["id"], user["role"], bool(user["is_verified"]))
            _log("login_success_mfa", user_id=user_id)

            resp_data = {"user": _user_public_dict(user), **tokens}
            response = make_response(jsonify(resp_data), 200)
            _set_auth_cookies(response, tokens)
            return response

    except pymysql.Error:
        current_app.logger.exception("mfa_validate")
        return jsonify({"message": "Failed to validate MFA"}), 500
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass
