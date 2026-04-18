"""Security event logging for SpeakStride.

Writes to the `security_audit_log` table.  All errors are swallowed so that
a broken or missing log table never interrupts the auth flow.
"""
import json
from datetime import datetime

import pymysql
from flask import current_app


def log_security_event(
    event_type: str,
    user_id: int | None = None,
    ip: str | None = None,
    device: str | None = None,
    extra: dict | None = None,
) -> None:
    """Append a security event row.  Fire-and-forget — never raises."""
    cfg = current_app.config
    try:
        conn = pymysql.connect(
            host=cfg["MYSQL_HOST"],
            port=cfg["MYSQL_PORT"],
            user=cfg["MYSQL_USER"],
            password=cfg["MYSQL_PASSWORD"],
            database=cfg["MYSQL_DATABASE"],
            cursorclass=pymysql.cursors.DictCursor,
            autocommit=True,
        )
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO security_audit_log
                        (event_type, user_id, ip_address, device_info, details_json, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (
                        event_type[:50],
                        user_id,
                        (ip or "")[:45] or None,
                        (device or "")[:250] or None,
                        json.dumps(extra) if extra else None,
                        datetime.utcnow(),
                    ),
                )
        finally:
            conn.close()
    except Exception:
        # Graceful degradation: fall back to application log
        try:
            current_app.logger.warning(
                "[SECURITY] event=%s user_id=%s ip=%s extra=%s",
                event_type, user_id, ip, extra,
            )
        except Exception:
            pass
