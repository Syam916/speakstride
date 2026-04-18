"""Store and verify short-lived MFA codes delivered by email (login / setup / disable)."""
import hashlib
import secrets
from datetime import datetime, timedelta

CHALLENGE_LOGIN = "login"
CHALLENGE_SETUP = "setup"
CHALLENGE_DISABLE = "disable"


def _pepper(cfg: dict) -> str:
    return f"{cfg.get('JWT_SECRET_KEY') or ''}|mfa_email_v1"


def _hash_code(cfg: dict, user_id: int, challenge_type: str, code: str) -> str:
    raw = f"{user_id}:{challenge_type}:{code}:{_pepper(cfg)}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def generate_and_store(cur, cfg: dict, user_id: int, challenge_type: str) -> str:
    """Create a 6-digit code, persist hash until ``expires_at``, return plaintext for the email body."""
    code = f"{secrets.randbelow(1_000_000):06d}"
    minutes = int(cfg.get("MFA_EMAIL_CODE_MINUTES") or 10)
    expires_at = datetime.utcnow() + timedelta(minutes=minutes)
    h = _hash_code(cfg, user_id, challenge_type, code)
    cur.execute(
        """
        INSERT INTO mfa_email_challenges (user_id, challenge_type, code_hash, expires_at)
        VALUES (%s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE code_hash=VALUES(code_hash), expires_at=VALUES(expires_at)
        """,
        (user_id, challenge_type, h, expires_at),
    )
    return code


def verify_and_consume(cur, cfg: dict, user_id: int, challenge_type: str, code: str) -> bool:
    """Return True if code matches and is not expired; row is removed on success."""
    cur.execute(
        """
        SELECT code_hash, expires_at FROM mfa_email_challenges
        WHERE user_id=%s AND challenge_type=%s
        """,
        (user_id, challenge_type),
    )
    row = cur.fetchone()
    if not row:
        return False
    exp = row["expires_at"]
    if exp is not None and exp < datetime.utcnow():
        cur.execute(
            "DELETE FROM mfa_email_challenges WHERE user_id=%s AND challenge_type=%s",
            (user_id, challenge_type),
        )
        return False
    h = _hash_code(cfg, user_id, challenge_type, code.strip())
    if not secrets.compare_digest(h, row["code_hash"]):
        return False
    cur.execute(
        "DELETE FROM mfa_email_challenges WHERE user_id=%s AND challenge_type=%s",
        (user_id, challenge_type),
    )
    return True
