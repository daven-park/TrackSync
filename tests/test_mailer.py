from __future__ import annotations

import logging
import re
import ssl
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import patch

import pytest

from setlister.api.mailer import send_mail

pytestmark = pytest.mark.unit

MAIL_ENV = (
    "SETLISTER_SMTP_HOST",
    "SETLISTER_SMTP_PORT",
    "SETLISTER_SMTP_STARTTLS",
    "SETLISTER_SMTP_USER",
    "SETLISTER_SMTP_PASSWORD",
    "SETLISTER_MAIL_FROM",
    "SETLISTER_MAIL_OUTBOX",
)


@pytest.mark.parametrize(
    ("tls", "user", "password", "port", "sender"),
    [
        (None, "smtp-user", "test-password", None, None),
        ("0", None, None, None, None),
        ("1", "smtp-user", None, "2525", "sender@example.com"),
        ("1", None, "test-password", None, None),
    ],
)
def test_send_mail_by_smtp(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    tls: str | None,
    user: str | None,
    password: str | None,
    port: str | None,
    sender: str | None,
) -> None:
    for key in MAIL_ENV:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("SETLISTER_SMTP_HOST", "smtp.example.test")
    outbox = tmp_path / "outbox"
    monkeypatch.setenv("SETLISTER_MAIL_OUTBOX", str(outbox))
    for key, value in [
        ("SETLISTER_SMTP_STARTTLS", tls),
        ("SETLISTER_SMTP_USER", user),
        ("SETLISTER_SMTP_PASSWORD", password),
        ("SETLISTER_SMTP_PORT", port),
        ("SETLISTER_MAIL_FROM", sender),
    ]:
        if value is not None:
            monkeypatch.setenv(key, value)
    with patch("smtplib.SMTP") as smtp_class:
        send_mail("reader@example.com", "이메일 인증", "본문과 테스트 토큰")
        smtp_class.assert_called_once_with("smtp.example.test", int(port or "587"), timeout=10)
        smtp = smtp_class.return_value.__enter__.return_value
        if tls == "0":
            smtp.starttls.assert_not_called()
        else:
            smtp.starttls.assert_called_once()
            assert isinstance(smtp.starttls.call_args.kwargs["context"], ssl.SSLContext)
            assert smtp.starttls.call_args.args == ()
            context = smtp.starttls.call_args.kwargs["context"]
            assert context.check_hostname
            assert context.verify_mode == ssl.CERT_REQUIRED
        if user and password:
            smtp.login.assert_called_once_with(user, password)
        else:
            smtp.login.assert_not_called()
        smtp.send_message.assert_called_once()
        message = smtp.send_message.call_args.args[0]
        assert isinstance(message, EmailMessage)
        assert message["From"] == (sender or "no-reply@tracksync.local")
        assert message["To"] == "reader@example.com"
        assert message["Subject"] == "이메일 인증"
        assert message.get_content_type() == "text/plain"
        assert message.get_content_charset() == "utf-8"
        assert message.get_content() == "본문과 테스트 토큰\n"
    assert not outbox.exists()


@pytest.mark.parametrize("mode", ["outbox", "log"])
def test_send_mail_without_smtp(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture, mode: str
) -> None:
    for key in MAIL_ENV:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)
    outbox = tmp_path / "nested" / "outbox"
    if mode == "outbox":
        monkeypatch.setenv("SETLISTER_MAIL_OUTBOX", str(outbox))
    with patch("smtplib.SMTP") as smtp_class, caplog.at_level(logging.INFO, logger="setlister.api.mailer"):
        send_mail("reader@example.com", "인증 안내", "본문에만 있는 테스트 토큰")
        smtp_class.assert_not_called()
    if mode == "outbox":
        files = list(outbox.iterdir())
        assert len(files) == 1
        assert re.fullmatch(r"\d{20}-reader@example\.com\.txt", files[0].name)
        assert files[0].read_text(encoding="utf-8") == (
            "To: reader@example.com\nSubject: 인증 안내\n\n본문에만 있는 테스트 토큰"
        )
        assert caplog.messages == []
    else:
        assert list(tmp_path.iterdir()) == []
        assert caplog.messages == ["mail to reader@example.com: 인증 안내"]
        assert "본문에만 있는 테스트 토큰" not in caplog.text


def test_invalid_certificate_stops_delivery(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in MAIL_ENV:
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("SETLISTER_SMTP_HOST", "smtp.example.test")
    monkeypatch.setenv("SETLISTER_SMTP_USER", "fixture")
    monkeypatch.setenv("SETLISTER_SMTP_PASSWORD", "fixture")
    with patch("smtplib.SMTP") as smtp_class:
        smtp = smtp_class.return_value.__enter__.return_value
        smtp.starttls.side_effect = ssl.SSLCertVerificationError()
        with pytest.raises(ssl.SSLCertVerificationError):
            send_mail("reader@example.com", "인증 안내", "본문")
        smtp.login.assert_not_called()
        smtp.send_message.assert_not_called()
