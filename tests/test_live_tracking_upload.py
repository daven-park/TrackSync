import json
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

import httpx
import live_tracking_fixtures as f
import pytest

from setlister.db.models import Platform, SourceRecord, SourceStatus
from setlister.tracking.artifacts import ARTIFACT_FILES, ArtifactPrivacyError
from setlister.tracking.rest import MlflowRestClient, build_http_client
from setlister.tracking.sender import OutboxSender, PassResult
from setlister.tracking.spool import load_artifact_bundle
from setlister.tracking.uploader import SpoolArtifactUploader

pytestmark = pytest.mark.unit


@pytest.fixture(autouse=True)
def isolated_pipeline(monkeypatch, tmp_path):
    with f.isolated_pipeline(monkeypatch, tmp_path):
        yield


@pytest.fixture
def runtime(tmp_path):
    with f.runtime_at(tmp_path) as runtime:
        yield runtime


@pytest.fixture
def path(tmp_path):
    return tmp_path / "tracking" / "outbox.db"


def drain(box, fake):
    with build_http_client(5.0, transport=httpx.MockTransport(fake.handler)) as http:
        client = MlflowRestClient(f.CONFIG.uri, http)
        return OutboxSender(
            box,
            client,
            experiment=f.EXPERIMENT,
            clock_ms=f.FakeClock().ms,
            upload_artifacts=SpoolArtifactUploader(box, client),
        ).drain(limit=10)


@pytest.mark.parametrize("case", ["done", "partial", "extract", "download"])
def test_spooled_run_uploads_the_bundle_and_finalizes(runtime, path, case):
    key, plan = f.finished_plan(runtime, case)
    fake = f.ArtifactMlflow()
    with f.reopened(path) as box:
        assert PassResult.FINALIZED in drain(box, fake)
        assert box.snapshot(key).state == "finalized"
        assert box.artifact_spool(key) is None
    batches = fake.labels.count("runs/log-batch")
    puts = [f"PUT {name}" for name, _ in ARTIFACT_FILES]
    assert batches > 0 and len(puts) == 11 and puts[-1] == "PUT manifest.json"
    assert fake.labels == ["experiments/get-by-name", "experiments/create", "runs/search", "runs/create"] + [
        "runs/log-batch"
    ] * batches + puts + ["runs/update", "runs/set-tag"]
    assert json.loads(fake.requests[-2].content)["status"] == (
        "FAILED" if case in ("extract", "download") else "FINISHED"
    )
    assert fake.completed.is_set()
    assert fake.store == {file.path: file.data for file in plan.bundle.files}


def test_spoolless_terminal_stops_for_c2(runtime, path):
    with patch(
        "setlister.pipeline.backfill_plan.snapshot_artifact_facts", side_effect=ArtifactPrivacyError()
    ):
        key, _ = f.finished_plan(runtime)
    fake = f.ArtifactMlflow()
    with f.reopened(path) as box:
        assert PassResult.FINALIZED not in drain(box, fake)
        row = box.snapshot(key)
        assert (row.state, row.stop_reason) == ("stopped", "artifacts_absent")
    assert not fake.completed.is_set()
    assert "runs/update" not in fake.labels


def test_concurrent_analyses_write_only_their_own_rows(runtime, path):
    barrier = Barrier(2, timeout=5)
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(f.finished_plan, runtime, case, barrier=barrier) for case in ("done", "partial")]
        plans = dict(job.result() for job in jobs)
    rows = f.outbox_rows(path)
    assert len(plans) == 2
    assert {r["analysis_key"] for r in rows["runs"]} == plans.keys()
    assert len(rows["events"]) == 4
    with f.reopened(path) as box:
        for key, plan in plans.items():
            progress, terminal = [e for e in rows["events"] if e["analysis_key"] == key]
            assert json.loads(progress["body"]) == {
                "chunks_done": 2 if plan.terminal.outcome == "done" else 1
            }
            assert json.loads(terminal["body"]) == plan.terminal.model_dump(mode="json")
            loaded = load_artifact_bundle(box, key)
            assert loaded.status == "ready" and loaded.bundle == plan.bundle


def test_closing_mid_analysis_leaves_the_run_open(runtime, path):
    with f.pipeline_db() as (engine, session, user):
        sid = f.add_queued_source(session, user, Platform.UPLOAD)
        lt = f.live(engine, runtime)
        progress = lt.progress

        def close_after_progress(source_id, done, at):
            progress(source_id, done, at)
            runtime.close()

        with patch.object(lt, "progress", side_effect=close_after_progress):
            f.measured_upload(lt.hooks(), session, sid)
        assert session.get(SourceRecord, sid).status == SourceStatus.DONE
    rows = f.outbox_rows(path)
    assert runtime.closed and len(rows["runs"]) == 1
    assert [e["kind"] for e in rows["events"]] == ["progress"]


def test_nothing_private_reaches_the_outbox_or_mlflow(runtime, path, tmp_path, caplog):
    f.finished_plan(runtime)
    raw = f.outbox_bytes(path)
    fake = f.ArtifactMlflow()
    with f.reopened(path) as box:
        assert PassResult.FINALIZED in drain(box, fake)
    raw += f.outbox_bytes(path) + caplog.text.encode()
    for request in fake.requests:
        raw += request.url.raw_path + request.content
    for value in (f.SECRET, str(tmp_path), tmp_path.as_posix()):
        assert value.encode() not in raw
