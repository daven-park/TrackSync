import ast
import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
from sqlalchemy import Engine
from tracking_artifact_fixtures import (
    LIVE_KEY,
    backfill_artifacts,
    live_full_artifacts,
    upload_failed_artifacts,
)
from tracking_spool_fixtures import opening_and_terminal, outbox_at, table_dump
from tracking_upload_fixtures import (
    BASE_URI,
    EXPERIMENT,
    OTHER_OWNER,
    OWNER,
    ArtifactMlflow,
    FakeClock,
    bundle_files,
    proxy_run,
    recording_client,
    spooled_outbox,
)

from setlister.tracking.artifacts import ARTIFACT_FILES, ArtifactFacts
from setlister.tracking.keys import analysis_key
from setlister.tracking.lifecycle import open_tracking_runtime
from setlister.tracking.outbox import StopReason, TrackingOutbox
from setlister.tracking.recorder import OutboxRecorder
from setlister.tracking.rest import (
    FailureKind,
    MlflowRestClient,
    MlflowRun,
    Operation,
    TrackingTransportError,
)
from setlister.tracking.sender import (
    ArtifactsUnavailableError,
    ArtifactUpload,
    LeaseRenewal,
    OutboxSender,
    PassResult,
)
from setlister.tracking.uploader import SpoolArtifactUploader

pytestmark = pytest.mark.integration

Setup = tuple[TrackingOutbox, FakeClock, ArtifactMlflow, Callable[[ArtifactUpload], OutboxSender]]


@pytest.fixture
def setup(tmp_path: Path) -> Iterator[Setup]:
    engine, outbox = spooled_outbox(tmp_path / "outbox.db", live_full_artifacts())
    try:
        clock = FakeClock()
        fake = ArtifactMlflow()
        client, http = recording_client(fake.handler)
        with http:

            def sender(hook: ArtifactUpload) -> OutboxSender:
                return OutboxSender(
                    outbox,
                    client,
                    experiment=EXPERIMENT,
                    clock_ms=clock.ms,
                    owner=OWNER,
                    upload_artifacts=hook,
                )

            yield outbox, clock, fake, sender
    finally:
        engine.dispose()


@pytest.mark.parametrize("renew_each", [True, False])
def test_hook_renewal_keeps_the_lease_across_a_slow_upload(setup: Setup, renew_each: bool) -> None:
    outbox, clock, fake, sender = setup

    def hook(key: str, run: MlflowRun, renew: LeaseRenewal) -> None:
        for _ in range(11):
            clock.now += 60_000
            if renew_each:
                renew()
                row = outbox.snapshot(key)
                assert row and row.lease_until_ms == clock.now + 120_000

    start = clock.now
    result = sender(hook).run_once()
    assert clock.now == start + 660_000
    if renew_each:
        assert result == PassResult.FINALIZED
        assert fake.labels[-2:] == ["runs/update", "runs/set-tag"]
        assert outbox.artifact_spool(LIVE_KEY) is None
    else:
        assert result == PassResult.LEASE_LOST
        assert "runs/update" not in fake.labels


@pytest.mark.parametrize("value", ["artifacts_absent", "artifacts_unsupported_version", "artifacts_corrupt"])
def test_unavailable_artifacts_stop_the_row_with_their_reason(
    setup: Setup, value: str, caplog: pytest.LogCaptureFixture
) -> None:

    reason = StopReason(value)
    outbox, clock, fake, sender = setup

    def hook(key: str, run: MlflowRun, renew: LeaseRenewal) -> None:
        raise ArtifactsUnavailableError(reason)

    original = outbox.artifact_spool(LIVE_KEY)
    assert original is not None
    worker = sender(hook)
    for _ in range(2):
        before = outbox.snapshot(LIVE_KEY)
        caplog.clear()
        assert worker.run_once() == PassResult.STOPPED
        row = outbox.snapshot(LIVE_KEY)
        assert row and before and row.state == "stopped"
        assert row.stop_reason == row.last_error == value
        assert row.next_attempt_ms is None and row.lease_owner is None
        assert row.attempts == before.attempts
        event = outbox.events(LIVE_KEY)[-1]
        assert event.terminal is not None and event.state == "pending"
        assert "runs/update" not in fake.labels and "runs/set-tag" not in fake.labels
        assert outbox.artifact_spool(LIVE_KEY) == original
        assert caplog.record_tuples == [
            ("setlister.tracking", logging.WARNING, f"tracking artifacts unavailable: {value}")
        ]
        assert LIVE_KEY not in caplog.text
        assert outbox.requeue(LIVE_KEY, now_ms=clock.now) is True
    assert sender(lambda key, run, renew: None).run_once() == PassResult.FINALIZED


def test_lost_lease_inside_the_hook_ends_the_pass(setup: Setup) -> None:
    outbox, clock, fake, sender = setup
    original = outbox.artifact_spool(LIVE_KEY)
    assert original is not None
    labels: list[str] = []

    def hook(key: str, run: MlflowRun, renew: LeaseRenewal) -> None:
        clock.now += 121_000
        assert outbox.claim_next(OTHER_OWNER, now_ms=clock.now) is not None
        labels.extend(fake.labels)
        renew()
        pytest.fail("renew returned after lease loss")

    assert sender(hook).run_once() == PassResult.LEASE_LOST
    assert fake.labels == labels and "runs/update" not in labels
    row = outbox.snapshot(LIVE_KEY)
    assert row and row.lease_owner == OTHER_OWNER and row.state == "pending"
    assert outbox.artifact_spool(LIVE_KEY) == original


FACTORIES = [live_full_artifacts, upload_failed_artifacts, backfill_artifacts]
PUTS = [f"PUT {path}" for path, _ in ARTIFACT_FILES]
SPOOL = "tracking_outbox_artifacts"
RID = f"{1:032x}"
UNAVAILABLE = [
    StopReason.ARTIFACTS_ABSENT,
    StopReason.ARTIFACTS_UNSUPPORTED_VERSION,
    StopReason.ARTIFACTS_CORRUPT,
]
UNTRUSTED = [
    f"s3://bucket/1/{RID}/artifacts",
    f"mlflow-artifacts://evil:5000/1/{RID}/artifacts",
    f"mlflow-artifacts:/1/{2:032x}/artifacts",
]


@dataclass(frozen=True)
class Upload:
    engine: Engine
    box: TrackingOutbox
    clock: FakeClock
    fake: ArtifactMlflow
    client: MlflowRestClient
    original_body: str | None

    def uploader(self) -> ArtifactUpload:
        return SpoolArtifactUploader(self.box, self.client)

    def sender(self, owner: str = OWNER) -> OutboxSender:
        return OutboxSender(
            self.box,
            self.client,
            experiment=EXPERIMENT,
            clock_ms=self.clock.ms,
            owner=owner,
            upload_artifacts=self.uploader(),
        )

    def create(self, key: str) -> MlflowRun:
        run = self.client.create_run("1", key, run_name="analysis", start_time_ms=1, tags={})
        self.fake.labels.clear()
        self.fake.requests.clear()
        return proxy_run(run.run_id, run.artifact_uri)


@contextmanager
def upload_at(
    path: Path, facts: ArtifactFacts, reason: StopReason | None = None, restart: Upload | None = None
) -> Iterator[Upload]:
    engine, box = (
        outbox_at(path)
        if restart
        else spooled_outbox(path, facts, spool=reason != StopReason.ARTIFACTS_ABSENT)
    )
    try:
        original = box.artifact_spool(facts.analysis_key)
        with engine.begin() as conn:
            if reason == StopReason.ARTIFACTS_UNSUPPORTED_VERSION:
                conn.exec_driver_sql("UPDATE tracking_outbox_artifacts SET artifact_schema_version='2'")
            if reason == StopReason.ARTIFACTS_CORRUPT:
                conn.exec_driver_sql("UPDATE tracking_outbox_artifacts SET body='!' || substr(body,2)")
        fake = restart.fake if restart else ArtifactMlflow()
        client, http = recording_client(fake.handler)
        with http:
            yield Upload(
                engine,
                box,
                restart.clock if restart else FakeClock(),
                fake,
                client,
                original.body if original else None,
            )
    finally:
        engine.dispose()


@pytest.mark.parametrize("factory", FACTORIES)
def test_uploader_puts_the_bundle_with_the_manifest_last(
    tmp_path: Path, factory: Callable[[], ArtifactFacts]
) -> None:
    facts = factory()
    with upload_at(tmp_path / "box.db", facts) as u:
        run = u.create(facts.analysis_key)
        before = table_dump(u.engine, SPOOL)
        order: list[str] = []
        u.fake.on_put = lambda path: order.append(f"PUT {path}")
        u.uploader()(facts.analysis_key, run, lambda: order.append("renew"))
        assert order == [entry for label in PUTS for entry in ("renew", label)]
        assert u.fake.labels == PUTS and PUTS[-1] == "PUT manifest.json" and len(PUTS) == 11
        assert u.fake.store == bundle_files(facts)
        assert table_dump(u.engine, SPOOL) == before


@pytest.mark.parametrize("reason", UNAVAILABLE)
def test_uploader_refuses_unavailable_spools_without_a_request(tmp_path: Path, reason: StopReason) -> None:
    with upload_at(tmp_path / "box.db", live_full_artifacts(), reason) as u:
        before = table_dump(u.engine, SPOOL)
        with pytest.raises(ArtifactsUnavailableError) as exc:
            u.uploader()(LIVE_KEY, proxy_run(), lambda: pytest.fail("unexpected renewal"))
        assert exc.value.reason == reason
        assert not u.fake.requests
        assert table_dump(u.engine, SPOOL) == before


def disconnected(request: httpx.Request) -> httpx.Response:
    raise httpx.ConnectError(str(request.url))


@pytest.mark.parametrize("k", [1, 6, 11])
def test_uploader_stops_at_the_first_failed_put(tmp_path: Path, k: int) -> None:
    with upload_at(tmp_path / "box.db", live_full_artifacts()) as u:
        run = u.create(LIVE_KEY)
        u.fake.fail_next[PUTS[k - 1]] = [disconnected if k == 6 else lambda req: httpx.Response(503)]
        with pytest.raises(TrackingTransportError) as exc:
            u.uploader()(LIVE_KEY, run, lambda: None)
        assert exc.value.operation == Operation.UPLOAD_ARTIFACT
        assert exc.value.kind == FailureKind.TRANSIENT
        assert exc.value.status == (None if k == 6 else 503)
        assert u.fake.labels == PUTS[:k]
        assert "manifest.json" not in u.fake.store


@pytest.mark.parametrize("factory", FACTORIES)
def test_sender_finalizes_after_uploading_the_bundle(
    tmp_path: Path, factory: Callable[[], ArtifactFacts]
) -> None:
    facts = factory()
    with upload_at(tmp_path / "box.db", facts) as u:
        assert PassResult.FINALIZED in u.sender().drain(limit=5)
        batches = u.fake.labels.count("runs/log-batch")
        assert batches > 0
        assert u.fake.labels == [
            "experiments/get-by-name",
            "experiments/create",
            "runs/search",
            "runs/create",
        ] + ["runs/log-batch"] * batches + PUTS + ["runs/update", "runs/set-tag"]
        assert u.fake.completed.is_set()
        assert u.fake.store == bundle_files(facts)
        assert u.box.artifact_spool(facts.analysis_key) is None
        row = u.box.snapshot(facts.analysis_key)
        assert row and row.state == "finalized"


@pytest.mark.parametrize(("status", "restart"), [(503, False), (503, True), (403, False)])
def test_failed_uploads_replay_identical_bytes(tmp_path: Path, status: int, restart: bool) -> None:
    path = tmp_path / "box.db"
    facts = live_full_artifacts()
    with upload_at(path, facts) as u:
        sender = u.sender()
        before = table_dump(u.engine, SPOOL)
        events = table_dump(u.engine, "tracking_outbox_events")
        k = 5 if status == 503 else 1
        u.fake.fail_next[PUTS[k - 1]] = [lambda req: httpx.Response(status)]
        result = sender.run_once()
        assert "manifest.json" not in u.fake.store
        assert table_dump(u.engine, SPOOL) == before
        assert table_dump(u.engine, "tracking_outbox_events") == events
        assert u.box.events(LIVE_KEY)[-1].state == "pending"
        row = u.box.snapshot(LIVE_KEY)
        assert row
        if status == 503:
            assert result == PassResult.RETRY_SCHEDULED and row.next_attempt_ms is not None
            u.clock.now = row.next_attempt_ms
        else:
            assert result == PassResult.STOPPED and row.stop_reason == "permanent"
            assert row.last_error == "MLflow upload_artifact failed: permanent (HTTP 403)"
            assert u.box.requeue(LIVE_KEY, now_ms=u.clock.now)
        if not restart:
            assert sender.run_once() == PassResult.FINALIZED
    if restart:
        with upload_at(path, facts, restart=u) as reopened:
            assert reopened.sender().run_once() == PassResult.FINALIZED
    puts = [(r.url.path, r.content) for r in u.fake.requests if r.method == "PUT"]
    assert len(puts) == k + 11 and puts[:k] == puts[k : 2 * k]
    assert u.fake.store == bundle_files(facts)


@pytest.mark.parametrize(
    ("reason", "uri"), [(r, None) for r in UNAVAILABLE] + [(StopReason.PERMANENT, v) for v in UNTRUSTED]
)
def test_unavailable_or_untrusted_artifacts_stop_with_evidence_kept(
    tmp_path: Path, reason: StopReason, uri: str | None
) -> None:
    facts = live_full_artifacts()
    with upload_at(tmp_path / "box.db", facts, reason) as u:
        u.fake.artifact_uri = uri
        run = u.create(LIVE_KEY)
        claim = u.box.claim_next(OWNER, now_ms=u.clock.now)
        assert claim
        claim = u.box.set_run_id(claim, run, duplicate_count=0, now_ms=u.clock.now)
        u.box.release(claim, now_ms=u.clock.now)
        events = table_dump(u.engine, "tracking_outbox_events")
        spool = table_dump(u.engine, SPOOL)
        mutable = {
            "state",
            "stop_reason",
            "next_attempt_ms",
            "last_error",
            "lease_owner",
            "lease_until_ms",
            "updated_ms",
            "attempts",
        }
        sender = u.sender()
        for attempt in range(2):
            before = u.box.snapshot(LIVE_KEY)
            assert PassResult.STOPPED in sender.drain(limit=5)
            row = u.box.snapshot(LIVE_KEY)
            assert row and before and row.state == "stopped" and row.stop_reason == reason.value
            assert row.last_error == ("MLflow upload_artifact failed: permanent" if uri else reason.value)
            assert row.attempts == before.attempts + int(uri is not None)
            assert row.model_dump(exclude=mutable) == before.model_dump(exclude=mutable)
            assert table_dump(u.engine, "tracking_outbox_events") == events
            assert table_dump(u.engine, SPOOL) == spool
            assert set(u.fake.labels) == {"runs/log-batch"}
            if attempt == 0:
                assert u.box.requeue(LIVE_KEY, now_ms=u.clock.now)
        if reason == StopReason.ARTIFACTS_CORRUPT:
            with u.engine.begin() as conn:
                conn.exec_driver_sql("UPDATE tracking_outbox_artifacts SET body=?", (u.original_body,))
            assert u.box.requeue(LIVE_KEY, now_ms=u.clock.now)
            assert sender.run_once() == PassResult.FINALIZED
            assert u.fake.store == bundle_files(facts)


@pytest.mark.parametrize("steal", [False, True])
def test_upload_lease_is_renewed_per_put_and_fenced(tmp_path: Path, steal: bool) -> None:
    facts = live_full_artifacts()
    with upload_at(tmp_path / "box.db", facts) as u:

        def advance(path: str) -> None:
            if not steal:
                u.clock.now += 60_000
            elif path == ARTIFACT_FILES[5][0]:
                u.clock.now += 121_000
                assert u.box.claim_next(OTHER_OWNER, now_ms=u.clock.now)

        u.fake.on_put = advance
        results = u.sender().drain(limit=5)
        if steal:
            assert PassResult.LEASE_LOST in results
            assert [label for label in u.fake.labels if label.startswith("PUT ")] == PUTS[:6]
            assert "runs/update" not in u.fake.labels and "runs/set-tag" not in u.fake.labels
            row = u.box.snapshot(LIVE_KEY)
            assert row and row.state == "pending" and row.lease_owner == OTHER_OWNER
            u.fake.on_put = None
            u.clock.now += 121_000
            assert u.sender(OTHER_OWNER).run_once() == PassResult.FINALIZED
        else:
            assert PassResult.FINALIZED in results
        assert u.fake.store == bundle_files(facts)


@pytest.mark.parametrize("failure", [503, 403, "connect", *UNAVAILABLE, *UNTRUSTED])
def test_upload_failures_leak_no_identifiers(
    tmp_path: Path, failure: int | str, caplog: pytest.LogCaptureFixture
) -> None:
    facts = live_full_artifacts()
    with upload_at(tmp_path / "box.db", facts, failure if isinstance(failure, StopReason) else None) as u:
        if isinstance(failure, int):
            status = failure
            u.fake.fail_next[PUTS[0]] = [lambda req: httpx.Response(status, text=LIVE_KEY)] * 2
        elif failure == "connect":
            u.fake.fail_next[PUTS[0]] = [disconnected] * 2
        elif not isinstance(failure, StopReason):
            u.fake.artifact_uri = failure
        run = u.create(LIVE_KEY)
        with pytest.raises((TrackingTransportError, ArtifactsUnavailableError)) as exc:
            u.uploader()(LIVE_KEY, run, lambda: None)
        assert u.sender().run_once() in (PassResult.STOPPED, PassResult.RETRY_SCHEDULED)
        row = u.box.snapshot(LIVE_KEY)
        assert row and row.last_error
        files = bundle_files(facts)
        for private in [
            LIVE_KEY,
            RID,
            "mlflow-artifacts",
            "s3://",
            BASE_URI,
            "evil",
            *files,
            *(data[:16].decode(errors="replace") for data in files.values()),
        ]:
            assert private not in caplog.text
            assert private not in row.last_error
            assert private not in str(exc.value)


def test_uploader_module_imports_only_allowed_modules() -> None:
    source = Path(__file__).parents[1] / "src/setlister/tracking/uploader.py"
    tree = ast.parse(source.read_text(encoding="utf-8"))
    imports: set[tuple[str, str]] = set()
    for node in ast.walk(tree):
        assert not isinstance(node, ast.Import)
        if isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module
            imports.update((node.module, name.name) for name in node.names)
    assert imports == {
        ("setlister.tracking.outbox", "StopReason"),
        ("setlister.tracking.outbox", "TrackingOutbox"),
        ("setlister.tracking.rest", "MlflowRestClient"),
        ("setlister.tracking.rest", "MlflowRun"),
        ("setlister.tracking.sender", "ArtifactsUnavailableError"),
        ("setlister.tracking.sender", "LeaseRenewal"),
        ("setlister.tracking.spool", "SpoolStatus"),
        ("setlister.tracking.spool", "load_artifact_bundle"),
    }


_SOURCE_ID = 987654321
_CREATED_AT = datetime(2031, 7, 9, tzinfo=UTC)


def _finish(recorder: OutboxRecorder, facts: ArtifactFacts) -> bool:
    opening, terminal = opening_and_terminal(facts)
    epoch = datetime(1970, 1, 1, tzinfo=UTC)
    return recorder.analysis_finished(
        _SOURCE_ID,
        _CREATED_AT,
        started_at=epoch + timedelta(milliseconds=opening.start_time_ms),
        tags=opening.tags,
        outcome=terminal.outcome,
        ended_at=epoch + timedelta(milliseconds=terminal.end_time_ms),
        record=terminal.record,
        run_kind=opening.run_kind,
        artifacts=facts,
    )


@pytest.mark.parametrize("artifact_uploads", [True, False])
def test_runtime_wires_the_uploader_only_when_asked(tmp_path: Path, artifact_uploads: bool) -> None:
    path = tmp_path / "t" / "outbox.db"
    path.parent.mkdir()
    fake = ArtifactMlflow()
    facts = live_full_artifacts()
    runtime = open_tracking_runtime(
        {
            "SETLISTER_TRACKING_URI": BASE_URI,
            "SETLISTER_TRACKING_SALT": "s" * 32,
            "SETLISTER_TRACKING_OUTBOX_PATH": str(path),
        },
        data_root=tmp_path / "audio",
        transport=httpx.MockTransport(fake.handler),
        clock_ms=FakeClock().ms,
        interval_seconds=0.01,
        **({"artifact_uploads": True} if artifact_uploads else {}),
    )
    assert runtime is not None
    try:
        assert _finish(runtime.recorder, facts) is True
        runtime.start()
        assert fake.completed.wait(10)
    finally:
        assert runtime.close()

    key = analysis_key(b"s" * 32, _SOURCE_ID, _CREATED_AT)
    puts = [label for label in fake.labels if label.startswith("PUT ")]
    assert fake.labels[-2:] == ["runs/update", "runs/set-tag"]
    if artifact_uploads:
        assert puts == PUTS and len(puts) == 11 and puts[-1] == "PUT manifest.json"
        assert fake.labels[-13:-2] == puts
        assert fake.store == bundle_files(facts.model_copy(update={"analysis_key": key}))
    else:
        assert puts == []
    engine, outbox = outbox_at(path)
    try:
        row = outbox.snapshot(key)
        assert row and row.state == "finalized"
        assert outbox.artifact_spool(key) is None
    finally:
        engine.dispose()


def test_app_lifespan_ties_artifact_uploads_to_the_hooks() -> None:
    main = Path(__file__).resolve().parents[1] / "src/setlister/api/main.py"
    calls = [
        node
        for node in ast.walk(ast.parse(main.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "open_tracking_runtime"
    ]
    assert calls
    assert [ast.unparse(k.value) for call in calls for k in call.keywords if k.arg == "artifact_uploads"] == [
        "pipeline.ANALYSIS_HOOKS is not None"
    ]
