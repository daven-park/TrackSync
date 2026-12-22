from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Never, TypedDict

import httpx
import pytest
from pydantic import BaseModel, JsonValue
from sqlalchemy.exc import OperationalError

from setlister.tracking.batch import BatchLimitError
from setlister.tracking.outbox import (
    LeaseLostError,
    OutboxError,
    OutboxRow,
    RunKind,
    RunOpening,
    TrackingOutbox,
    ensure_outbox_schema,
    make_outbox_engine,
)
from setlister.tracking.rest import MlflowRestClient, build_http_client
from setlister.tracking.sender import OutboxSender, PassResult

pytestmark = pytest.mark.integration

_KEY = "0" * 32
_EXP = "TrackSync/service-test"
_CREATE = "runs/create"
_GET = "experiments/get-by-name"


@dataclass
class FakeClock:
    now: int

    def ms(self) -> int:
        return self.now


class _Body(BaseModel):
    run_id: str = ""
    start_time: int = 0
    run_name: str = ""
    filter: str = ""
    tags: list[dict[str, str]] = []
    params: list[dict[str, str]] = []
    metrics: list[JsonValue] = []
    key: str = ""
    value: str = ""
    status: str = ""
    end_time: int = 0


class _Run(TypedDict):
    info: dict[str, str | int]
    tags: dict[str, str]
    params: dict[str, str]
    metrics: list[JsonValue]


class FakeMlflow:
    def __init__(self) -> None:
        self.runs: dict[str, _Run] = {}
        self.requests: list[httpx.Request] = []
        self.fail_next: dict[str, list[Callable[[httpx.Request], httpx.Response]]] = {}

    @property
    def endpoints(self) -> list[str]:
        return [r.url.path.split("/mlflow/")[1] for r in self.requests]

    def save(self, start: int, key: str = _KEY) -> _Run:
        rid = f"r{len(self.runs) + 1}"
        run: _Run = {
            "info": {
                "run_id": rid,
                "start_time": start,
                "artifact_uri": f"mlflow-artifacts:/1/{rid}/artifacts",
            },
            "tags": {"tracksync.analysis_key": key},
            "params": {},
            "metrics": [],
        }
        self.runs[rid] = run
        return run

    def create(self, request: httpx.Request) -> httpx.Response:
        body = _Body.model_validate_json(request.content)
        run = self.save(body.start_time, body.tags[0]["value"])
        run["tags"].update({tag["key"]: tag["value"] for tag in body.tags})
        return httpx.Response(200, json={"run": {"info": run["info"]}})

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        endpoint = self.endpoints[-1]
        if queue := self.fail_next.get(endpoint):
            return queue.pop(0)(request)
        if endpoint == _GET:
            return httpx.Response(
                200,
                json={
                    "experiment": {
                        "experiment_id": "1",
                        "name": request.url.params["experiment_name"],
                        "lifecycle_stage": "active",
                    }
                },
            )
        if endpoint == _CREATE:
            return self.create(request)
        body = _Body.model_validate_json(request.content)
        if endpoint == "runs/search":
            key = body.filter.split("'")[1]
            infos = [r["info"] for r in self.runs.values() if r["tags"]["tracksync.analysis_key"] == key]
            infos.sort(key=lambda i: (i["start_time"], i["run_id"]))
            return httpx.Response(200, json={"runs": [{"info": i} for i in infos]})
        run = self.runs[body.run_id]
        if endpoint == "runs/log-batch":
            run["params"].update({p["key"]: p["value"] for p in body.params})
            run["tags"].update({t["key"]: t["value"] for t in body.tags})
            run["metrics"].extend(body.metrics)
        elif endpoint == "runs/update":
            run["info"].update(status=body.status, end_time=body.end_time)
        else:
            assert endpoint == "runs/set-tag"
            run["tags"][body.key] = body.value
        return httpx.Response(200, json={})


@dataclass
class _Setup:
    box: TrackingOutbox
    clock: FakeClock
    fake: FakeMlflow
    client: MlflowRestClient

    def sender(self) -> OutboxSender:
        return OutboxSender(self.box, self.client, experiment=_EXP, clock_ms=self.clock.ms, owner="a" * 32)

    def row(self) -> OutboxRow:
        row = self.box.snapshot(_KEY)
        assert row is not None
        return row

    def advance(self) -> None:
        due = self.row().next_attempt_ms
        assert due is not None
        self.clock.now = due


@pytest.fixture
def setup(tmp_path: Path) -> Iterator[_Setup]:
    engine = make_outbox_engine(tmp_path / "outbox.db")
    try:
        ensure_outbox_schema(engine)
        box = TrackingOutbox(engine)
        clock = FakeClock(1000)
        box.register(
            RunOpening(
                analysis_key=_KEY,
                run_kind=RunKind.LIVE,
                run_name="analysis-00000000",
                start_time_ms=123,
                tags={"stage": "live"},
            ),
            now_ms=clock.ms(),
        )
        fake = FakeMlflow()
        with build_http_client(5.0, transport=httpx.MockTransport(fake.handler)) as http:
            yield _Setup(box, clock, fake, MlflowRestClient("http://mlflow:5000", http))
    finally:
        engine.dispose()


@pytest.mark.parametrize("count", [0, 1, 2, 429])
def test_run_identity_is_found_or_created_once(setup: _Setup, tmp_path: Path, count: int) -> None:
    fake = setup.fake
    sender = setup.sender()
    if count == 429:
        fake.fail_next[_GET] = [lambda _: httpx.Response(429)]
        assert sender.run_once() == PassResult.RETRY_SCHEDULED
        assert setup.row().attempts == 1
        assert setup.row().last_error == "MLflow get_experiment failed: transient (HTTP 429)"
        setup.advance()
        assert sender.run_once() == PassResult.DELIVERED
        assert fake.endpoints.count(_GET) == 2
        return
    for start in [200, 100][:count]:
        fake.save(start)
    seen: list[OutboxRow | None] = []

    def inspect(request: httpx.Request) -> httpx.Response:
        other = make_outbox_engine(tmp_path / "outbox.db")
        try:
            seen.append(TrackingOutbox(other).snapshot(_KEY))
        finally:
            other.dispose()
        return fake.create(request)

    fake.fail_next[_CREATE] = [inspect]
    assert sender.run_once() == PassResult.DELIVERED
    assert fake.endpoints == [_GET, "runs/search"] + ([] if count else [_CREATE])
    if not count:
        intent = seen[0]
        assert intent and intent.identity == "create_unconfirmed" and intent.create_attempts == 1
        assert intent.lease_owner == "a" * 32
        body = _Body.model_validate_json(fake.requests[-1].content)
        assert (body.run_name, body.start_time) == ("analysis-00000000", 123)
        assert body.tags == [
            {"key": "tracksync.analysis_key", "value": _KEY},
            {"key": "stage", "value": "live"},
        ]
    row = setup.row()
    rid = "r2" if count == 2 else "r1"
    assert row.identity == "resolved" and row.run_id == rid
    assert row.artifact_uri == f"mlflow-artifacts:/1/{rid}/artifacts"
    assert row.duplicate_count == int(count == 2)
    assert row.next_attempt_ms is None and row.lease_owner is None
    assert sender.run_once() == PassResult.IDLE
    second = row.opening.model_copy(update={"analysis_key": "0" * 31 + "1"})
    setup.box.register(second, now_ms=setup.clock.ms())
    assert sender.run_once() == PassResult.DELIVERED
    assert fake.endpoints.count("runs/search") == 2
    setup.box.add_progress(_KEY, 1, now_ms=setup.clock.ms())
    assert sender.run_once() == PassResult.DELIVERED
    assert fake.endpoints.count("runs/search") == 2
    assert fake.endpoints.count(_GET) == 1


@pytest.mark.parametrize(
    "case",
    [
        "503",
        "timeout",
        "restart",
        "connect",
        "400",
        "runtime",
        "lease",
        "claim",
        "store",
        "outbox",
        "batch",
        "failure-store",
        "failure-lease",
        "expired",
    ],
)
def test_unconfirmed_creation_is_settled_by_search_before_recreating(
    setup: _Setup, case: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    fake, clock, box = setup.fake, setup.clock, setup.box
    sender = setup.sender()

    def fail(request: httpx.Request) -> httpx.Response:
        if case == "503":
            fake.create(request)
            return httpx.Response(503)
        if case == "timeout":
            raise httpx.ReadTimeout("timeout")
        if case == "connect":
            raise httpx.ConnectError("offline")
        if case == "expired":
            clock.now += 121000
            return fake.create(request)
        return httpx.Response(400)

    if case == "restart":
        claim = box.claim_next("b" * 32, now_ms=clock.ms())
        assert claim
        box.mark_create_intent(claim, now_ms=clock.ms())
        fake.save(123)
        clock.now = claim.lease_until_ms + 1
        assert setup.sender().run_once() == PassResult.DELIVERED
        assert setup.row().identity == "resolved" and setup.row().run_id == "r1"
        assert fake.endpoints == [_GET, "runs/search"]
        return
    if case in {"503", "timeout", "connect", "400", "expired"}:
        fake.fail_next[_CREATE] = [fail] * 3
        result = sender.run_once()
        row = setup.row()
        if case == "400":
            assert result == PassResult.STOPPED and row.stop_reason == "permanent"
            return
        if case == "expired":
            assert result == PassResult.LEASE_LOST and row.run_id is None
            assert row.lease_owner == "a" * 32 and row.attempts == 0
            return
        assert result == PassResult.RETRY_SCHEDULED
        if case == "connect":
            assert row.identity == "unresolved"
            return
        assert row.identity == "create_unconfirmed"
        setup.advance()
        if case == "503":
            assert sender.run_once() == PassResult.DELIVERED
            assert setup.row().identity == "resolved" and setup.row().run_id == "r1"
            assert fake.endpoints == [_GET, "runs/search", _CREATE, "runs/search"]
            return
        for attempt in range(1, 4):
            row = setup.row()
            assert row.create_attempts == attempt and row.create_since_ms is not None
            clock.now = row.create_since_ms + 599999
            assert sender.run_once() == PassResult.RETRY_SCHEDULED
            assert setup.row().last_error == "run creation unconfirmed"
            assert fake.endpoints[-1] == "runs/search" and fake.endpoints.count(_CREATE) == attempt
            setup.advance()
            assert clock.now >= row.create_since_ms + 600000
            result = sender.run_once()
            if attempt < 3:
                assert result == PassResult.RETRY_SCHEDULED
                assert fake.endpoints[-2:] == ["runs/search", _CREATE]
        assert result == PassResult.STOPPED and setup.row().stop_reason == "create_unconfirmed_limit"
        assert fake.endpoints.count(_CREATE) == 3 and fake.endpoints[-1] == "runs/search"
        return

    store_error = OperationalError("secret", None, Exception("secret"))

    def broken(*args: object, **kwargs: object) -> Never:
        raise {
            "lease": LeaseLostError("secret"),
            "batch": BatchLimitError("secret"),
            "outbox": OutboxError("secret"),
            "runtime": RuntimeError("secret"),
            "failure-lease": RuntimeError("secret"),
        }.get(case, store_error)

    writes: list[str] = []

    def broken_failure(*args: object, **kwargs: object) -> Never:
        writes.append("failure")
        if case == "failure-lease":
            raise LeaseLostError("secret")
        raise store_error

    monkeypatch.setattr(box, "claim_next" if case == "claim" else "set_run_id", broken)
    if case in {"lease", "failure-store", "failure-lease"}:
        monkeypatch.setattr(box, "record_failure", broken_failure)
    result = sender.run_once()
    if case == "runtime":
        assert result == PassResult.RETRY_SCHEDULED and setup.row().last_error == "unexpected RuntimeError"
        assert "RuntimeError" in caplog.messages
    elif case in {"lease", "failure-lease"}:
        assert result == PassResult.LEASE_LOST and setup.row().lease_owner == "a" * 32
        assert writes == ([] if case == "lease" else ["failure"])
    elif case == "batch":
        assert result == PassResult.STOPPED and setup.row().stop_reason == "payload_invalid"
        assert setup.row().last_error == "BatchLimitError"
    else:
        assert result == PassResult.STORE_ERROR
        assert ("OutboxError" if case == "outbox" else "OperationalError") in caplog.messages
        assert not writes
    assert "secret" not in caplog.text
