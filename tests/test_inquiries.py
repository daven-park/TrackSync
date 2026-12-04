from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker
from test_job_list import authed_client as authed_client

from setlister.db import models

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("kind", ["studio", "enterprise", "other"])
def test_create_inquiry_without_login(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine], kind: str
) -> None:
    client, session_local, _ = authed_client
    client.cookies.clear()
    response = client.post(
        "/inquiries",
        json={
            "name": "  김스트리머  ",
            "email": " me@example.com ",
            "kind": kind,
            "message": " 문의합니다. ",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id"}
    assert isinstance(body["id"], int)
    with session_local() as session:
        inquiry = session.query(models.InquiryRecord).one()
        assert inquiry.id == body["id"]
        assert inquiry.name == "김스트리머"
        assert inquiry.email == "me@example.com"
        assert inquiry.kind.value == kind
        assert inquiry.message == "문의합니다."
        assert inquiry.created_at is not None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("name", "   "),
        ("name", "가" * 51),
        ("email", "abc"),
        ("kind", "x"),
        ("message", "가" * 2001),
        ("message", "  "),
        ("email", "a" * 243 + "@example.com"),
        ("email", "a b@example.com"),
    ],
)
def test_inquiry_validation_rejects_bad_fields(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine], field: str, value: str
) -> None:
    client, session_local, _ = authed_client
    client.cookies.clear()
    payload = {"name": "김스트리머", "email": "me@example.com", "kind": "studio", "message": "문의합니다."}
    payload[field] = value
    response = client.post("/inquiries", json=payload)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][-1] == field
    with session_local() as session:
        assert session.query(models.InquiryRecord).count() == 0


@pytest.mark.parametrize("kind", ["studio", "enterprise", "other"])
def test_inquiry_notifies_the_operator(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
) -> None:
    client, session_local, _ = authed_client
    client.cookies.clear()
    monkeypatch.setenv("SETLISTER_OPERATOR_EMAIL", "operator@example.com")
    sent: list[tuple[str, str, str]] = []

    def capture_mail(to: str, subject: str, body: str) -> None:
        with session_local() as session:
            assert session.query(models.InquiryRecord).count() == 1
        sent.append((to, subject, body))

    monkeypatch.setattr("setlister.api.routers.inquiries.send_mail", capture_mail, raising=False)
    payload = {"name": " 김스트리머 ", "email": " me@example.com ", "kind": kind, "message": " 문의합니다. "}
    response = client.post("/inquiries", json=payload)
    assert response.status_code == 201
    assert sent == [
        (
            "operator@example.com",
            f"[TrackSync 문의] {kind} · 김스트리머",
            f"보낸 사람: 김스트리머 <me@example.com>\n종류: {kind}\n\n문의합니다.\n",
        )
    ]
    for operator in [None, ""]:
        if operator is None:
            monkeypatch.delenv("SETLISTER_OPERATOR_EMAIL")
        else:
            monkeypatch.setenv("SETLISTER_OPERATOR_EMAIL", operator)
        assert client.post("/inquiries", json=payload).status_code == 201
    assert len(sent) == 1
    with session_local() as session:
        assert session.query(models.InquiryRecord).count() == 3


def test_inquiry_survives_a_mail_failure(
    authed_client: tuple[TestClient, sessionmaker[Session], Engine],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, session_local, _ = authed_client
    monkeypatch.setenv("SETLISTER_OPERATOR_EMAIL", "operator@example.com")
    sent: list[str] = []

    def fail_mail(to: str, subject: str, body: str) -> None:
        sent.append(to)
        raise RuntimeError("mail unavailable")

    monkeypatch.setattr("setlister.api.routers.inquiries.send_mail", fail_mail, raising=False)
    response = client.post(
        "/inquiries",
        json={"name": "김스트리머", "email": "me@example.com", "kind": "studio", "message": "문의합니다."},
    )
    assert response.status_code == 201
    assert sent == ["operator@example.com"]
    with session_local() as session:
        inquiry = session.query(models.InquiryRecord).one()
        assert inquiry.id == response.json()["id"]
        assert inquiry.message == "문의합니다."
    assert any(record.levelname == "WARNING" for record in caplog.records)
