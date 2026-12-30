import logging

import pytest

from setlister.ingest.youtube import failure_category, is_bot_check, report_failure

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("stderr", "expected", "category"),
    [
        ("ERROR: Sign in to confirm you’re not a bot", True, "access"),
        (b"sign in to confirm", True, "access"),
        (b"SIGN IN TO CONFIRM\xff", True, "access"),
        ("HTTP Error 403", False, "access"),
        ("Private video", False, "access"),
        (None, False, "unknown"),
    ],
)
def test_is_bot_check_matches_only_the_sign_in_prompt(
    stderr: str | bytes | None, expected: bool, category: str
) -> None:
    assert is_bot_check(stderr) is expected
    assert failure_category(stderr) == category


@pytest.mark.parametrize(
    ("hint", "category"),
    [
        ("HTTP Error 429", "rate"),
        ("Sign in to confirm", "access"),
        ("Video unavailable", "unavailable"),
        ("Requested format is not available", "format"),
        ("Connection timed out", "network"),
        ("No JavaScript runtime", "runtime"),
        ("boom", "unknown"),
        ("Connection timed out HTTP Error 429", "rate"),
    ],
)
def test_failure_category_maps_each_hint(hint: str, category: str) -> None:
    assert failure_category(hint) == category


def test_failure_category_accepts_bytes_and_none() -> None:
    assert failure_category(b"HTTP Error 403") == "access"
    assert failure_category(None) == "unknown"


def test_report_failure_logs_only_the_category(caplog: pytest.LogCaptureFixture) -> None:
    report_failure("lookup", "Video unavailable https://signed.example/media?token=SECRET")
    assert caplog.messages == ["YouTube lookup: unavailable"]
    assert caplog.records[0].levelno == logging.WARNING
    assert "SECRET" not in caplog.text
    assert "https://" not in caplog.text
