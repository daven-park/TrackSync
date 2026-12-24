import ast
import json
import os
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import Mock

import backfill_fixtures as f
import httpx
import pytest

import setlister.pipeline.backfill_register as reg
from setlister.pipeline.analysis_snapshot import read_analysis_snapshot
from setlister.pipeline.backfill_plan import BackfillRefusal as Reason
from setlister.pipeline.backfill_plan import BackfillRefused, backfill_plan, render_refusal
from setlister.pipeline.backfill_register import RegisterStatus as Status
from setlister.tracking.outbox import EnqueueResult, OutboxPayloadError, StopReason, TerminalEvent
from setlister.tracking.outbox_requeue import EXIT_CODES, RequeueRefusal, RequeueRefused, requeue_one

pytestmark = pytest.mark.integration


class Case:
    def __init__(self, root: Path) -> None:
        with f.memory_db() as (_, session, uid):
            sid = f.seed_s1(session, uid)
            snapshot = read_analysis_snapshot(session, sid)
            assert snapshot is not None
        self.snapshot = snapshot
        self.key = f.s1_key(sid)
        self.live = f.app_outbox(root)
        self.source = f.source_db(root)
        self.path = self.live.with_name("backfill-outbox.db")
        self.clock = f.FakeClock()
        self.clock.now = f.REGISTERED_MS
        self.remote = f.ArtifactMlflow()
        self.client, self.http = f.recording_client(self.remote.handler)
        self.plan = backfill_plan(snapshot, analysis_key=self.key, registered_ms=f.REGISTERED_MS)

    def register(self, key: str | None = None, *, retry_stopped: bool = False) -> reg.RegisterReport:
        return reg.register_backfill(
            self.snapshot,
            analysis_key=key or self.key,
            now_ms=self.clock.now,
            live_outbox=self.live,
            source_database=self.source,
            client=self.client,
            experiment=f.EXPERIMENT,
            clock_ms=self.clock.ms,
            retry_stopped=retry_stopped,
        )

    def refused(self, reason: Reason, *, retry_stopped: bool = False) -> None:
        with pytest.raises(BackfillRefused) as exc:
            self.register(retry_stopped=retry_stopped)
        assert exc.value.reason == reason

    def traffic(self) -> bytes:
        return b"\n".join(str(r.url).encode() + r.content for r in self.remote.requests)

    def check_batch(self) -> None:
        terminal = self.plan.terminal
        batch = json.loads(
            [r.content for r in self.remote.requests if r.url.path.endswith("/runs/log-batch")][-1]
        )
        assert {p["key"]: p["value"] for p in batch["params"]} == terminal.record.params
        assert {t["key"]: t["value"] for t in batch["tags"]} == {
            **terminal.record.tags,
            "tracksync.outcome": terminal.outcome,
        }
        assert batch["metrics"] == [
            {"key": m.key, "value": m.value, "step": m.step, "timestamp": terminal.end_time_ms}
            for m in terminal.record.metrics
        ]


@pytest.fixture
def case(tmp_path: Path) -> Iterator[Case]:
    c = Case(tmp_path)
    with c.http:
        yield c


def test_register_uploads_the_backfill_run_once(case: Case) -> None:
    report = case.register()
    assert report.status == Status.REGISTERED and report.enqueue == EnqueueResult.ADDED
    remote = case.remote
    assert remote.labels.count("runs/create") == 1
    create = json.loads(remote.requests[remote.labels.index("runs/create")].content)
    assert create["start_time"] == f.T0
    tags = {t["key"]: t["value"] for t in create["tags"]}
    assert tags == {**case.plan.opening.tags, "tracksync.analysis_key": case.key}
    assert tags["tracksync.git_sha"] == "unknown"
    case.check_batch()
    assert case.plan.bundle is not None
    files = case.plan.bundle.files
    assert len(files) == 11
    assert [x[4:] for x in remote.labels if x.startswith("PUT ")] == [
        a.path for a in files if a.path != "manifest.json"
    ] + ["manifest.json"]
    assert remote.store == {a.path: a.data for a in files}
    update = json.loads(remote.requests[remote.labels.index("runs/update")].content)
    assert update["end_time"] == f.T0 + 270000 and update["status"] == "FINISHED"
    rows = f.backfill_rows(case.path)
    assert rows["runs"][0][5] == "finalized" and not rows["artifacts"]
    assert report.timestamps == {
        "analysis_created_at": "2026-01-01T00:00:00.000+00:00",
        "analysis_terminal_at": "2026-01-01T00:04:30.000+00:00",
        "as_of": "2026-01-31T00:00:00.000+00:00",
        "registered_at": "2026-01-31T00:00:00.000+00:00",
    }


def test_register_sends_only_the_named_analysis(case: Case) -> None:
    case.remote.fail_next["runs/log-batch"] = [lambda r: httpx.Response(503)]
    other = case.register(f.OTHER)
    assert other.status == Status.QUEUED and other.run_id
    before = f.backfill_rows(case.path)
    due = before["runs"][0][14]
    assert isinstance(due, int)
    case.clock.now = due + 1
    case.remote.requests.clear()
    case.remote.labels.clear()
    assert case.register().status == Status.REGISTERED
    for name, rows in f.backfill_rows(case.path).items():
        assert [r for r in rows if r[0] == f.OTHER] == before[name]
    assert f.OTHER.encode() not in case.traffic() and other.run_id.encode() not in case.traffic()


def test_second_registration_is_a_duplicate_without_network(case: Case) -> None:
    first = case.register()
    before = f.backfill_rows(case.path)
    case.clock.now += 86400000
    case.remote.requests.clear()
    second = case.register()
    assert second.status == Status.REGISTERED and second.enqueue == EnqueueResult.DUPLICATE
    assert second.timestamps == first.timestamps and second.run_id == first.run_id
    assert not case.remote.requests and before == f.backfill_rows(case.path)


def test_changed_facts_keep_the_first_record(case: Case) -> None:
    case.remote.fail_next["runs/log-batch"] = [lambda r: httpx.Response(503)]
    first = case.register()
    assert first.status == Status.QUEUED and first.enqueue == EnqueueResult.ADDED and first.run_id
    case.clock.now += 60000
    case.snapshot = case.snapshot.model_copy(update={"tracks": case.snapshot.tracks[:-1]})
    second = case.register()
    assert second.status == Status.REGISTERED and second.enqueue == EnqueueResult.CONFLICT
    assert second.timestamps == first.timestamps
    body = f.backfill_rows(case.path)["events"][0][4]
    assert isinstance(body, str) and TerminalEvent.model_validate_json(body) == case.plan.terminal
    case.check_batch()


def stop_case(case: Case) -> reg.RegisterReport:
    case.remote.fail_next["runs/log-batch"] = [
        lambda r: httpx.Response(400, json={"error_code": "INVALID_PARAMETER_VALUE"})
    ]
    first = case.register()
    assert first.status == Status.STOPPED and first.stop_reason == StopReason.PERMANENT
    assert first.requeue_backup is None
    return first


def test_stopped_rows_are_kept_until_an_explicit_retry(case: Case) -> None:
    first = stop_case(case)
    before = f.backfill_rows(case.path)
    assert len(before["artifacts"]) == 1
    case.remote.requests.clear()
    second = case.register()
    assert second.status == Status.STOPPED and second.enqueue == EnqueueResult.DUPLICATE
    assert not case.remote.requests and before == f.backfill_rows(case.path)
    assert f.requeue_backups(case.path.parent) == []
    with pytest.raises(RequeueRefused) as exc:
        requeue_one(case.path, case.key, now_ms=case.clock.now + 1)
    assert exc.value.reason == RequeueRefusal.SPOOL_PRESENT
    assert before == f.backfill_rows(case.path) and not f.requeue_backups(case.path.parent)
    case.clock.now += 2
    report = case.register(retry_stopped=True)
    assert report.status == Status.REGISTERED and report.enqueue == EnqueueResult.DUPLICATE
    assert report.run_id == first.run_id and report.run_id
    assert case.plan.bundle is not None
    assert sum(label.startswith("PUT ") for label in case.remote.labels) == 11
    assert case.remote.store == {a.path: a.data for a in case.plan.bundle.files}
    name = f"tracking-outbox-requeue-{case.key}-{case.clock.now}.sqlite3"
    assert report.requeue_backup == name and f.requeue_backups(case.path.parent) == [name]
    assert f.backfill_rows(case.path.with_name(name)) == before


@pytest.mark.parametrize("variant", ["missing", "pending", "finalized", "conflict", "body", "reason"])
def test_retry_stopped_refuses_unless_the_original_stopped_row_matches(case: Case, variant: str) -> None:
    if variant == "pending":
        case.remote.fail_next["runs/log-batch"] = [lambda r: httpx.Response(503)]
        assert case.register().status == Status.QUEUED
    elif variant == "finalized":
        assert case.register().status == Status.REGISTERED
    elif variant != "missing":
        stop_case(case)
        if variant == "conflict":
            case.snapshot = case.snapshot.model_copy(update={"tracks": case.snapshot.tracks[:-1]})
        elif variant == "body":
            f.change_backfill(case.path, "UPDATE tracking_outbox_artifacts SET body = '{}'")
        else:
            f.change_backfill(case.path, "UPDATE tracking_outbox_runs SET stop_reason = 'artifacts_corrupt'")
    before = f.backfill_rows(case.path)
    case.remote.requests.clear()
    case.refused(Reason.REQUEUE_REFUSED, retry_stopped=True)
    assert not case.remote.requests and not f.requeue_backups(case.path.parent)
    assert f.backfill_rows(case.path) == (before or {"runs": [], "events": [], "artifacts": []})


@pytest.mark.parametrize("variant", ["name", "hash", "mixed", "missing"])
def test_backfill_spool_requeue_is_narrow(case: Case, variant: str) -> None:
    stop_case(case)
    path = case.path
    digest = f.backfill_rows(path)["artifacts"][0][3]
    assert isinstance(digest, str) and len(digest) == 64
    if variant == "name":
        path = path.with_name("other.db")
        path.write_bytes(case.path.read_bytes())
    elif variant == "hash":
        digest = "0" * 64
    elif variant == "mixed":
        f.add_live_row(path, f.OTHER)
    else:
        f.change_backfill(path, "DELETE FROM tracking_outbox_artifacts")
    before = f.backfill_rows(path)
    with pytest.raises(RequeueRefused) as exc:
        requeue_one(path, case.key, now_ms=case.clock.now + 1, spool_sha256=digest)
    assert exc.value.reason == (
        RequeueRefusal.PATH_REFUSED if variant == "name" else RequeueRefusal.SPOOL_MISMATCH
    )
    assert before == f.backfill_rows(path) and not f.requeue_backups(path.parent)
    assert EXIT_CODES[RequeueRefusal.SPOOL_MISMATCH] == 16


def test_live_row_refuses_without_writing(case: Case) -> None:
    f.add_live_row(case.live, case.key)
    before = case.live.read_bytes()
    case.refused(Reason.LIVE_RUN_EXISTS)
    assert case.live.read_bytes() == before and not case.path.exists() and not case.remote.requests


def test_existing_remote_run_is_reported_not_joined(case: Case) -> None:
    exp = case.client.get_or_create_experiment(f.EXPERIMENT)
    run = case.client.create_run(exp, case.key, run_name="existing", start_time_ms=f.T0, tags={})
    case.remote.labels.clear()
    result = case.register()
    assert result.status == Status.EXISTS and result.enqueue is None and result.run_id == run.run_id
    assert case.remote.labels == ["experiments/get-by-name", "runs/search"]
    assert not any(f.backfill_rows(case.path).values())


@pytest.mark.parametrize("invalid", [True, False])
def test_unready_artifacts_are_refused_before_writing(
    case: Case, monkeypatch: pytest.MonkeyPatch, invalid: bool
) -> None:
    if invalid:
        case.snapshot = case.snapshot.model_copy(update={"loudness": (50, 101)})
    else:
        monkeypatch.setattr(reg, "encode_artifact_facts", Mock(side_effect=reg.ArtifactSpoolError))
    case.refused(Reason.ARTIFACTS_UNAVAILABLE)
    assert not any(f.backfill_rows(case.path).values()) and not case.remote.requests


def test_unreachable_tracking_writes_nothing(case: Case) -> None:
    case.remote.fail_next["experiments/get-by-name"] = [lambda r: httpx.Response(503)]
    case.refused(Reason.TRACKING_UNREACHABLE)
    assert not any(f.backfill_rows(case.path).values()) and "runs/create" not in case.remote.labels


@pytest.mark.parametrize("kind", ["missing", "folder", "bad", "same", "source", "empty", "broken", "engine"])
def test_unusable_outbox_paths_are_refused(case: Case, kind: str, monkeypatch: pytest.MonkeyPatch) -> None:
    if kind == "missing":
        case.live.unlink()
    elif kind == "folder":
        case.live = case.live.parent
    elif kind == "bad":
        case.live.write_bytes(b"bad")
    elif kind == "same":
        case.live = case.live.rename(case.path)
    elif kind == "source":
        case.source.unlink()
    elif kind == "empty":
        case.live.write_bytes(b"")
    elif kind == "engine":
        monkeypatch.setattr(reg, "make_outbox_engine", Mock(side_effect=OSError))
    else:
        case.path.write_bytes(b"broken outbox")
    before = {p: p.read_bytes() for p in (case.live, case.source, case.path) if p.is_file()}
    case.refused(Reason.OUTBOX_UNAVAILABLE)
    assert before == {p: p.read_bytes() for p in (case.live, case.source, case.path) if p.is_file()}
    assert not case.remote.requests


@pytest.mark.parametrize(
    "kind", ["hard-live", "hard-source", "sym-live", "sym-source", "sym-missing", "direct"]
)
def test_backfill_outbox_aliases_are_refused_before_writing(case: Case, kind: str) -> None:
    missing = case.path.with_name("missing.db")
    target = {"live": case.live, "source": case.source, "missing": missing}.get(
        kind.split("-")[-1], case.source
    )
    if kind == "direct":
        engine, _ = f.outbox_at(case.path)
        engine.dispose()
        case.source = case.path
    elif kind.startswith("hard"):
        os.link(target, case.path)
    else:
        try:
            case.path.symlink_to(target)
        except OSError as exc:
            if getattr(exc, "winerror", None) != 1314:
                raise
            pytest.skip("symlink privilege unavailable")
    before = case.live.read_bytes(), case.source.read_bytes()
    case.refused(Reason.OUTBOX_UNAVAILABLE)
    assert before == (case.live.read_bytes(), case.source.read_bytes())
    assert not missing.exists() and not case.remote.requests


def test_registration_report_carries_no_private_values(case: Case, tmp_path: Path) -> None:
    report = case.register()
    raw = reg.render_registration(report)
    data = json.loads(raw)
    assert set(data) == {
        "analysis_key",
        "dry_run",
        "enqueue",
        "report_schema",
        "run_id",
        "status",
        "stop_reason",
        "requeue_backup",
        "timestamps",
    }
    assert data == {**report.model_dump(mode="json"), "report_schema": "1", "dry_run": False}
    assert reg.canonical_json(data) == raw == reg.render_registration(report)
    assert f.EXPERIMENT.encode() not in raw
    for token in (f.SECRET, f.SALT, f.PATH_TOKEN, str(tmp_path), '"source_id"'):
        assert token.encode() not in raw + case.path.read_bytes() + case.traffic()


def test_refusal_reasons_render_like_113() -> None:
    for value in (
        "outbox_unavailable",
        "artifacts_unavailable",
        "live_run_exists",
        "tracking_unreachable",
        "requeue_refused",
    ):
        assert json.loads(render_refusal(Reason(value))) == {
            "reason": value,
            "report_schema": "1",
            "status": "refused",
        }


def test_register_module_imports_and_dependency_direction() -> None:
    tree = ast.parse(Path(reg.__file__).read_text(encoding="utf8"))
    imports = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    imports.update(a.name for node in ast.walk(tree) if isinstance(node, ast.Import) for a in node.names)
    assert imports == {
        "enum",
        "sqlite3",
        "collections.abc",
        "pathlib",
        "pydantic",
        "sqlalchemy.exc",
        "setlister.pipeline.analysis_snapshot",
        "setlister.pipeline.backfill_plan",
        *{
            "setlister.tracking." + name
            for name in (
                "artifacts",
                "outbox",
                "outbox_inspect",
                "outbox_requeue",
                "rest",
                "sender",
                "spool",
                "uploader",
            )
        },
    }
    calls = {
        node.func.attr: node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }
    assert not calls.keys() & {
        "finalize",
        "stop",
        "requeue",
        "record_failure",
        "release",
        "claim_next",
        "update_run",
        "set_tag",
    }
    assert "analysis_key" in {kw.arg for kw in calls["drain"].keywords}

    def named_calls(root: ast.AST, name: str) -> list[ast.Call]:
        return [
            n
            for n in ast.walk(root)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name
        ]

    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    [requeue] = named_calls(tree, "requeue_one")
    assert named_calls(functions["_retry_stopped"], "requeue_one") == [requeue]
    assert "spool_sha256" in {kw.arg for kw in requeue.keywords}
    [retry] = named_calls(tree, "_retry_stopped")
    assert any(
        isinstance(n, ast.If)
        and ast.unparse(n.test) == "retry_stopped"
        and any(retry in ast.walk(stmt) for stmt in n.body)
        for n in ast.walk(functions["register_backfill"])
    )
    importers = set()
    for path in Path("src").rglob("*.py"):
        source = path.read_text(encoding="utf8")
        if "backfill_register" in source:
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, (ast.Import, ast.ImportFrom)) and "backfill_register" in ast.unparse(
                    node
                ):
                    importers.add(path.as_posix())
    assert importers == f.REGISTER_IMPORTERS


def test_payload_errors_are_propagated(case: Case, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(reg.TrackingOutbox, "add_terminal", Mock(side_effect=OutboxPayloadError))
    with pytest.raises(OutboxPayloadError):
        case.register()
