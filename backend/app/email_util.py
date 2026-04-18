"""Send email via SMTP when configured; otherwise log (development)."""
import smtplib
import ssl
from email.message import EmailMessage

from flask import current_app


def send_transactional_email(to_address: str, subject: str, plain_body: str) -> None:
    cfg = current_app.config
    host = cfg.get("MAIL_SERVER") or ""
    if not host:
        current_app.logger.info(
            "Email skipped (MAIL_SERVER unset). To=%s Subject=%s", to_address, subject
        )
        current_app.logger.debug("%s", plain_body)
        return

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg["MAIL_FROM"]
    msg["To"] = to_address
    msg.set_content(plain_body)

    port = int(cfg.get("MAIL_PORT") or 587)
    use_ssl = bool(cfg.get("MAIL_USE_SSL", False))
    use_tls = bool(cfg.get("MAIL_USE_TLS", True))
    user = cfg.get("MAIL_USERNAME") or ""
    password = cfg.get("MAIL_PASSWORD") or ""

    if use_ssl:
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL(host, port, timeout=30, context=context) as smtp:
            if user:
                smtp.login(user, password)
            smtp.send_message(msg)
        return

    with smtplib.SMTP(host, port, timeout=30) as smtp:
        if use_tls:
            smtp.starttls()
        if user:
            smtp.login(user, password)
        smtp.send_message(msg)
