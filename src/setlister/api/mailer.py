from __future__ import annotations

import datetime
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

logger = logging.getLogger(__name__)


def send_mail(to: str, subject: str, body: str) -> None:
    """
    SMTP when SETLISTER_SMTP_HOST is set; else a file in SETLISTER_MAIL_OUTBOX; else a log line (specs/085).
    """
    host = os.environ.get("SETLISTER_SMTP_HOST")
    if host:
        message = EmailMessage()
        message["From"] = os.environ.get("SETLISTER_MAIL_FROM", "no-reply@tracksync.local")
        message["To"] = to
        message["Subject"] = subject
        message.set_content(body, charset="utf-8")
        port = int(os.environ.get("SETLISTER_SMTP_PORT", "587"))
        with smtplib.SMTP(host, port, timeout=10) as smtp:
            if os.environ.get("SETLISTER_SMTP_STARTTLS", "1") != "0":
                smtp.starttls(context=ssl.create_default_context())
            user = os.environ.get("SETLISTER_SMTP_USER")
            password = os.environ.get("SETLISTER_SMTP_PASSWORD")
            if user and password:
                smtp.login(user, password)
            smtp.send_message(message)
        return
    outbox = os.environ.get("SETLISTER_MAIL_OUTBOX")
    if outbox:
        directory = Path(outbox)
        directory.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.datetime.now(datetime.UTC).strftime("%Y%m%d%H%M%S%f")
        (directory / f"{timestamp}-{to}.txt").write_text(
            f"To: {to}\nSubject: {subject}\n\n{body}", encoding="utf-8"
        )
        return
    logger.info("mail to %s: %s", to, subject)
