import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Never, TypedDict

import httpx
import pytest
from pydantic import BaseModel
from sqlalchemy.exc import OperationalError

from setlister.tracking.batch import BatchLimitError, Metric
from setlister.tracking.outbox import (
    LeaseLostError,
    OutboxError,
    OutboxRow,
    Outcome,
    RecordMetric,
    RunKind,
    RunOpening,
    RunRecord,
    TerminalEvent,
    TrackingOutbox,
    backoff_seconds,
    ensure_outbox_schema,
    make_outbox_engine,
)
from setlister.tracking.recorder import OutboxRecorder
from setlister.tracking.rest import (
    FailureKind,
    MlflowRestClient,
    MlflowRun,
    Operation,
    TrackingTransportError,
    build_http_client,
)
from setlister.tracking.sender import ArtifactUpload, LeaseRenewal, OutboxSender, PassResult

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
    metrics: list[Metric] = []
    key: str = ""
    value: str = ""
    status: str = ""
    end_time: int = 0


class _Run(TypedDict):
    info: dict[str, str | int]
    tags: dict[str, str]
    params: dict[str, str]
    metrics: list[Metric]


class FakeMlflow:
    def __init__(self) -> None:
        self.runs: dict[str, _Run] = {}
        self.requests: list[httpx.Request] = []
        self.applied: list[str] = []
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
        return self.apply(request)

    def apply(self, request: httpx.Request) -> httpx.Response:
        endpoint = request.url.path.split("/mlflow/")[1]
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
        self.applied.append(endpoint)
        return httpx.Response(200, json={})


@dataclass
class _Setup:
    box: TrackingOutbox
    clock: FakeClock
    fake: FakeMlflow
    client: MlflowRestClient

    def sender(self, upload: ArtifactUpload | None = None) -> OutboxSender:
        return OutboxSender(
            self.box,
            self.client,
            experiment=_EXP,
            clock_ms=self.clock.ms,
            owner="a" * 32,
            upload_artifacts=upload,
        )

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


_END = 1766361600000
_BATCH = "runs/log-batch"
_UPDATE = "runs/update"
_TAG = "runs/set-tag"
_IDENTIFY = [_GET, "runs/search", _CREATE]


def _terminal(outcome: Outcome, *, invalid: bool = False) -> TerminalEvent:
    return TerminalEvent(
        outcome=outcome,
        end_time_ms=_END,
        record=RunRecord(
            params={"p": "x" * 251} if invalid else {f"p{i}": str(i) for i in range(150)},
            tags={"model": "test", "mode": "live"},
            metrics=[RecordMetric(key=f"m{i}", value=i + 0.5, step=i) for i in range(3)],
        ),
    )


def _progress(n: int, timestamp: int) -> Metric:
    return Metric(key="progress.chunks_done", value=float(n), step=n, timestamp=timestamp)


def _terminal_metrics(terminal: TerminalEvent) -> list[Metric]:
    return [Metric(key=m.key, value=m.value, step=m.step, timestamp=_END) for m in terminal.record.metrics]


def test_progress_recorded_while_sending_is_sent_next_pass(setup: _Setup) -> None:
    box, clock, fake = setup.box, setup.clock, setup.fake
    box.add_progress(_KEY, 1, now_ms=clock.ms())

    def record_progress(request: httpx.Request) -> httpx.Response:
        assert _Body.model_validate_json(request.content).metrics == [_progress(1, clock.ms())]
        box.add_progress(_KEY, 2, now_ms=clock.ms())
        return fake.apply(request)

    fake.fail_next[_BATCH] = [record_progress]
    sender = setup.sender()

    assert sender.run_once() == PassResult.DELIVERED
    assert setup.row().lease_owner is None
    assert fake.runs["r1"]["metrics"] == [_progress(1, clock.ms())]
    assert [event.state for event in box.events(_KEY)] == ["superseded", "pending"]

    assert sender.run_once() == PassResult.DELIVERED
    assert setup.row().lease_owner is None
    assert fake.runs["r1"]["metrics"] == [_progress(1, clock.ms()), _progress(2, clock.ms())]
    assert [event.state for event in box.events(_KEY)] == ["superseded", "sent"]


@pytest.mark.parametrize("case", ["done", "partial", "failed", "no-hook", "coalesced", "payload-invalid"])
def test_events_are_delivered_in_order_and_finalized(setup: _Setup, case: str) -> None:
    box, clock, fake = setup.box, setup.clock, setup.fake
    uploads: list[tuple[int, str, MlflowRun]] = []

    def upload(key: str, run: MlflowRun, renew: LeaseRenewal) -> None:
        uploads.append((len(fake.requests), key, run))

    sender = setup.sender(None if case == "no-hook" else upload)
    opening = setup.row().opening
    outcome = Outcome(case) if case in {"partial", "failed"} else Outcome.DONE
    terminal = _terminal(outcome, invalid=case == "payload-invalid")
    if case == "payload-invalid":
        box.add_terminal(opening, terminal, now_ms=clock.ms())
        assert sender.run_once() == PassResult.STOPPED
        row = setup.row()
        assert row.state == "stopped" and row.stop_reason == "payload_invalid"
        assert row.last_error == "BatchLimitError"
        assert fake.endpoints == _IDENTIFY and not uploads
        assert [e.state for e in box.events(_KEY)] == ["pending"]
        return

    coalesced = case == "coalesced"
    if coalesced:
        box.add_progress(_KEY, 1, now_ms=clock.ms())
    progress = []
    for n in [3] if coalesced else [1, 2]:
        clock.now += 1000
        box.add_progress(_KEY, n, now_ms=clock.ms())
        progress.append(_progress(n, clock.ms()))
        assert sender.run_once() == PassResult.DELIVERED
        row = setup.row()
        assert row.state == "pending" and row.run_id == "r1"
        assert row.next_attempt_ms is None and row.attempts == 0
        assert [e.state for e in box.events(_KEY)] == (["superseded", "sent"] if coalesced else ["sent"] * n)
        assert fake.runs["r1"]["metrics"] == progress
        assert fake.endpoints == _IDENTIFY + [_BATCH] * len(progress)

    if coalesced:
        box.add_progress(_KEY, 5, now_ms=clock.ms())
    clock.now += 1000
    box.add_terminal(opening, terminal, now_ms=clock.ms())
    assert sender.run_once() == PassResult.FINALIZED
    assert fake.endpoints == _IDENTIFY + [_BATCH] * (len(progress) + 2) + [_UPDATE, _TAG]
    first, second, update, marker = [_Body.model_validate_json(r.content) for r in fake.requests[-4:]]
    assert len(first.params) == 100 and not first.tags and not first.metrics
    assert len(second.params) == 50 and len(second.tags) == 3
    assert second.metrics == _terminal_metrics(terminal)
    run = fake.runs["r1"]
    assert run["params"] == terminal.record.params
    assert run["tags"]["tracksync.outcome"] == outcome.value
    assert (update.status, update.end_time) == ("FAILED" if case == "failed" else "FINISHED", _END)
    assert (marker.run_id, marker.key, marker.value) == ("r1", "tracksync.finalized", "true")
    expected_run = MlflowRun(run_id="r1", start_time=123, artifact_uri="mlflow-artifacts:/1/r1/artifacts")
    assert uploads == ([] if case == "no-hook" else [(len(fake.requests) - 2, _KEY, expected_run)])
    row = setup.row()
    assert row.state == "finalized" and row.attempts == 0
    assert row.next_attempt_ms is None and row.lease_owner is None and row.lease_until_ms is None
    expected_states = ["superseded", "sent", "superseded", "sent"] if coalesced else ["sent"] * 3
    assert [e.state for e in box.events(_KEY)] == expected_states
    assert sender.run_once() == PassResult.IDLE


@pytest.mark.parametrize("failure", ["log-batch-2", "artifact", "update", "set-tag"])
def test_interrupted_terminal_delivery_is_replayed_idempotently(setup: _Setup, failure: str) -> None:
    box, clock, fake = setup.box, setup.clock, setup.fake
    calls = successes = 0

    def upload(key: str, run: MlflowRun, renew: LeaseRenewal) -> None:
        nonlocal calls, successes
        calls += 1
        if failure == "artifact" and calls == 1:
            raise RuntimeError
        successes += 1

    def connect_error(request: httpx.Request) -> Never:
        raise httpx.ConnectError("down", request=request)

    sender = setup.sender(upload)
    progress = _progress(1, clock.ms())
    box.add_progress(_KEY, 1, now_ms=clock.ms())
    assert sender.run_once() == PassResult.DELIVERED
    error = "unexpected RuntimeError"
    if failure != "artifact":
        endpoint, operation = {
            "log-batch-2": (_BATCH, Operation.LOG_BATCH),
            "update": (_UPDATE, Operation.UPDATE_RUN),
            "set-tag": (_TAG, Operation.SET_TAG),
        }[failure]
        fake.fail_next[endpoint] = (
            [fake.apply, connect_error] if failure == "log-batch-2" else [connect_error]
        )
        error = str(TrackingTransportError(operation, FailureKind.TRANSIENT))

    terminal = _terminal(Outcome.DONE)
    box.add_terminal(setup.row().opening, terminal, now_ms=clock.ms())
    assert sender.run_once() == PassResult.RETRY_SCHEDULED
    row = setup.row()
    assert row.attempts == 1 and row.next_attempt_ms == clock.ms() + 30000
    assert row.last_error == error
    assert [e.state for e in box.events(_KEY)] == ["sent", "pending"]
    setup.advance()
    assert sender.run_once() == PassResult.FINALIZED
    assert setup.row().attempts == 0 and setup.row().state == "finalized"
    assert [e.state for e in box.events(_KEY)] == ["sent", "sent"]

    # Successful second batches, hook calls/successes, update attempts/successes, marker attempts.
    copies, hooks, updates, markers = {
        "log-batch-2": (1, (1, 1), (1, 1), 1),
        "artifact": (2, (2, 1), (1, 1), 1),
        "update": (2, (2, 2), (2, 1), 1),
        "set-tag": (2, (2, 2), (2, 2), 2),
    }[failure]
    assert (calls, successes) == hooks
    assert (fake.endpoints.count(_UPDATE), fake.applied.count(_UPDATE)) == updates
    assert (fake.endpoints.count(_TAG), fake.applied.count(_TAG)) == (markers, 1)
    assert fake.endpoints.count(_CREATE) == fake.endpoints.count("runs/search") == 1
    batches = [
        _Body.model_validate_json(r.content) for r in fake.requests if r.url.path.endswith("/log-batch")
    ]
    assert [len(b.params) for b in batches] == [0, 100, 50, 100, 50]
    assert batches[0].metrics == [progress] and batches[1:3] == batches[3:]
    assert fake.applied.count(_BATCH) == 1 + 2 + copies
    assert list(fake.runs) == ["r1"]
    run = fake.runs["r1"]
    assert (run["info"]["status"], run["info"]["end_time"]) == ("FINISHED", _END)
    assert run["params"] == terminal.record.params
    assert run["tags"] == {
        "tracksync.analysis_key": _KEY,
        "stage": "live",
        **terminal.record.tags,
        "tracksync.outcome": "done",
        "tracksync.finalized": "true",
    }
    assert run["metrics"] == [progress] + _terminal_metrics(terminal) * copies


@contextmanager
def _open_box(path: Path) -> Iterator[TrackingOutbox]:
    engine = make_outbox_engine(path)
    try:
        ensure_outbox_schema(engine)
        yield TrackingOutbox(engine)
    finally:
        engine.dispose()


def test_drain_recovers_after_restart_with_a_single_run(tmp_path: Path) -> None:
    path = tmp_path / "outbox.db"
    fake = FakeMlflow()
    clock = FakeClock(1000)
    dt = datetime.fromtimestamp(1, UTC)
    salt = b"s" * 32

    def offline(request: httpx.Request) -> Never:
        raise httpx.ConnectError("offline", request=request)

    with _open_box(path) as box, build_http_client(5.0, transport=httpx.MockTransport(offline)) as http:
        recorder = OutboxRecorder(box, salt=salt)
        assert recorder.analysis_started(1, dt, started_at=dt, tags={})
        assert recorder.analysis_progress(1, dt, chunks_done=2, at=dt)
        assert recorder.analysis_finished(
            1,
            dt,
            started_at=dt,
            tags={},
            outcome=Outcome.DONE,
            ended_at=dt,
            record=RunRecord(params={}, tags={}, metrics=[]),
        )
        client = MlflowRestClient("http://mlflow:5000", http)
        sender = OutboxSender(box, client, experiment=_EXP, clock_ms=clock.ms)
        assert sender.drain(limit=5) == [PassResult.RETRY_SCHEDULED, PassResult.IDLE]

    clock.now += backoff_seconds(1) * 1000 + 1
    with build_http_client(5.0, transport=httpx.MockTransport(fake.handler)) as http:
        client = MlflowRestClient("http://mlflow:5000", http)
        with _open_box(path) as reopened:
            sender = OutboxSender(reopened, client, experiment=_EXP, clock_ms=clock.ms)
            assert sender.drain(limit=5) == [PassResult.FINALIZED, PassResult.IDLE]
            assert len(fake.runs) == 1
            assert fake.runs["r1"]["info"]["status"] == "FINISHED"
            assert fake.runs["r1"]["tags"]["tracksync.finalized"] == "true"
            assert fake.applied.count("runs/set-tag") == 1
            assert fake.applied.count("runs/update") == 1

            recorder = OutboxRecorder(reopened, salt=salt)
            assert recorder.analysis_started(2, dt, started_at=dt, tags={})
            assert reopened.claim_next("a" * 32, now_ms=clock.ms()) is not None

        fake.requests.clear()
        with _open_box(path) as recovered:
            sender = OutboxSender(recovered, client, experiment=_EXP, clock_ms=clock.ms)
            assert sender.drain(limit=5) == [PassResult.IDLE]
            assert not fake.requests
            clock.now += 120_001
            assert sender.drain(limit=5) == [PassResult.DELIVERED, PassResult.IDLE]

            recorder = OutboxRecorder(recovered, salt=salt)
            for source in (3, 4, 5):
                assert recorder.analysis_started(source, dt, started_at=dt, tags={})
            for limit in (0, True):
                with pytest.raises(ValueError, match="^limit must be a positive integer$"):
                    sender.drain(limit=limit)
            assert sender.drain(limit=2) == [PassResult.DELIVERED, PassResult.DELIVERED]
            assert sender.drain(limit=2) == [PassResult.DELIVERED, PassResult.IDLE]


def test_concurrent_senders_create_one_run(setup: _Setup, tmp_path: Path) -> None:
    barrier = threading.Barrier(2)
    results: list[PassResult] = []

    def send(sender: OutboxSender) -> None:
        barrier.wait(timeout=10)
        results.append(sender.run_once())

    with _open_box(tmp_path / "outbox.db") as other:
        first = setup.sender()
        second = OutboxSender(other, setup.client, experiment=_EXP, clock_ms=setup.clock.ms)
        threads = [threading.Thread(target=send, args=(sender,)) for sender in (first, second)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=10)
            assert not thread.is_alive()
        assert set(results) == {PassResult.DELIVERED, PassResult.IDLE}
        assert setup.fake.endpoints.count(_CREATE) == 1

        setup.box.add_terminal(setup.row().opening, _terminal(Outcome.DONE), now_ms=setup.clock.ms())
        assert first.drain(limit=1) == [PassResult.FINALIZED]
        assert second.drain(limit=1) == [PassResult.IDLE]
        assert len(setup.fake.runs) == 1
        assert setup.fake.applied.count("runs/update") == 1


def test_drain_for_one_key_leaves_other_due_rows(setup: _Setup) -> None:
    box, clock, fake = setup.box, setup.clock, setup.fake
    sender = setup.sender()
    first = setup.row().opening
    second = first.model_copy(update={"analysis_key": "b" * 32, "run_name": "analysis-bbbbbbbb"})
    fake.save(first.start_time_ms)
    terminal = _terminal(Outcome.DONE)
    box.add_terminal(first, terminal, now_ms=clock.ms())
    clock.now += 1
    box.add_terminal(second, terminal, now_ms=clock.ms())
    before = setup.row()
    events = box.events(_KEY)
    assert before.next_attempt_ms is not None and before.next_attempt_ms < clock.ms()

    assert sender.drain(limit=20, analysis_key=second.analysis_key) == [
        PassResult.FINALIZED,
        PassResult.IDLE,
    ]
    sent = box.snapshot(second.analysis_key)
    assert sent is not None and sent.state == "finalized"
    assert sender.drain(limit=20, analysis_key="f" * 32) == [PassResult.IDLE]
    assert setup.row() == before
    assert box.events(_KEY) == events
    for request in fake.requests:
        assert _KEY.encode() not in request.content
        assert b'"r1"' not in request.content

    assert sender.drain(limit=20) == [PassResult.FINALIZED, PassResult.IDLE]
    assert setup.row().state == "finalized"
    assert setup.row().run_id == "r1"
