"""Optional CAPTCHA verification (hCaptcha).

If CAPTCHA_SECRET_KEY is not set in config, verification is skipped (returns True).
This makes it safe to leave unconfigured in development while enforcing in production.
"""
import json
import urllib.parse
import urllib.request

from flask import current_app


def verify_captcha(token: str | None) -> bool:
    """
    Verify a CAPTCHA response token with hCaptcha.

    Returns:
        True  — verification passed (or CAPTCHA is not configured / token absent)
        False — token was provided but verification explicitly failed
    """
    try:
        secret = (current_app.config.get("CAPTCHA_SECRET_KEY") or "").strip()
        if not secret:
            # Not configured; skip silently (dev/staging friendly)
            return True

        if not token:
            # CAPTCHA is configured but client did not send a token
            return False

        data = urllib.parse.urlencode({
            "secret": secret,
            "response": token,
        }).encode()

        req = urllib.request.Request(
            "https://hcaptcha.com/siteverify",
            data=data,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            result = json.loads(resp.read())

        return bool(result.get("success"))

    except Exception:
        # Network / parse failure → fail open so CAPTCHA outages don't block users
        try:
            current_app.logger.warning("CAPTCHA verification error (failing open)")
        except Exception:
            pass
        return True
