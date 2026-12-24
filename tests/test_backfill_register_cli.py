import json
from collections.abc import Iterator
from io import StringIO
from pathlib import Path
from unittest.mock import Mock

import backfill_fixtures as f
import httpx
import pytest
from sqlalchemy.orm import Session

from setlister.pipeline import backfill
from setlister.pipeline.analysis_snapshot import AnalysisSnapshot, read_analysis_snapshot
from setlister.pipeline.backfill_plan import BackfillRefusal as Reason
from setlister.pipeline.backfill_plan import BackfillRefused, backfill_plan, render_dry_run, render_refusal
from setlister.pipeline.backfill_register import (
    RegisterReport,
    RegisterStatus,
    register_backfill,
    render_registration,
)

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
def offline(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> Iterator[None]:
    f.block_network(monkeypatch)
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    (tmp_path / "db").mkdir()
    monkeypatch.chdir(cwd)
    yield
    assert capsys.readouterr() == ("", "")
    assert not (cwd / "data").exists()


@pytest.fixture
def database(tmp_path: Path) -> Path:
    return f.file_db(tmp_path / "db")


@pytest.fixture
def clock() -> f.FakeClock:
    timer = f.FakeClock()
    timer.now = f.REGISTERED_MS
    return timer


def args(database: Path, live: Path, sid: int = 1) -> list[str]:
    return ["--source-id", str(sid), "--database", str(database), "--register", "--outbox", str(live)]


def snapshot(database: Path) -> AnalysisSnapshot:
    engine = backfill.open_read_only(database)
    try:
        with Session(engine) as session:
            result = read_analysis_snapshot(session, 1)
            assert result is not None
            return result
    finally:
        engine.dispose()


def test_register_cli_prints_the_registration_and_keeps_the_app_db(
    tmp_path: Path, database: Path, clock: f.FakeClock
) -> None:
    before = f.fingerprint(database)
    buf = StringIO()
    fake = f.ArtifactMlflow()
    assert (
        backfill.main(
            args(database, f.app_outbox(tmp_path)),
            environ=f.TRACKING_ENV,
            now_ms=clock.ms,
            stdout=buf,
            transport=httpx.MockTransport(fake.handler),
        )
        == 0
    )
    client, http = f.recording_client(f.ArtifactMlflow().handler)
    with http:
        report = register_backfill(
            snapshot(database),
            analysis_key=f.s1_key(1),
            now_ms=f.REGISTERED_MS,
            live_outbox=f.app_outbox(tmp_path / "reference"),
            source_database=database,
            client=client,
            experiment=f.EXPERIMENT,
            clock_ms=clock.ms,
        )
    assert report.status == RegisterStatus.REGISTERED
    assert buf.getvalue().encode("ascii") == render_registration(report)
    assert f.fingerprint(database) == before
    for token in (f.SECRET, f.SALT, f.PATH_TOKEN, '"source_id"'):
        assert token not in buf.getvalue()


def report_for(status: RegisterStatus) -> RegisterReport:
    return RegisterReport(
        status=status,
        analysis_key=f.s1_key(1),
        enqueue=None,
        run_id=None,
        stop_reason=None,
        requeue_backup=None,
        timestamps={},
    )


@pytest.mark.parametrize(
    ("result", "code"),
    [
        (RegisterStatus.REGISTERED, 0),
        (RegisterStatus.EXISTS, 0),
        (RegisterStatus.QUEUED, 12),
        (RegisterStatus.STOPPED, 13),
        (Reason.OUTBOX_UNAVAILABLE, 6),
        (Reason.ARTIFACTS_UNAVAILABLE, 9),
        (Reason.LIVE_RUN_EXISTS, 11),
        (Reason.TRACKING_UNREACHABLE, 14),
        (Reason.REQUEUE_REFUSED, 15),
        (Reason.CLASSIFIER_UNDETERMINED, 3),
    ],
)
def test_register_cli_exit_codes(
    tmp_path: Path,
    database: Path,
    clock: f.FakeClock,
    monkeypatch: pytest.MonkeyPatch,
    result: RegisterStatus | Reason,
    code: int,
) -> None:
    buf = StringIO()
    if isinstance(result, RegisterStatus):
        report = report_for(result)
        monkeypatch.setattr(backfill, "register_backfill", Mock(return_value=report))
        expected = render_registration(report)
    else:
        if code != 3:
            monkeypatch.setattr(backfill, "register_backfill", Mock(side_effect=BackfillRefused(result)))
        expected = render_refusal(result)
    assert (
        backfill.main(
            args(database, f.app_outbox(tmp_path), 2 if code == 3 else 1),
            environ=f.TRACKING_ENV,
            now_ms=clock.ms,
            stdout=buf,
            transport=httpx.MockTransport(f.ArtifactMlflow().handler),
        )
        == code
    )
    assert buf.getvalue().encode("ascii") == expected


def test_retry_stopped_is_passed_only_when_given(
    tmp_path: Path, database: Path, clock: f.FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    register = Mock(return_value=report_for(RegisterStatus.REGISTERED))
    monkeypatch.setattr(backfill, "register_backfill", register)
    argv = args(database, f.app_outbox(tmp_path))
    for extra in ([], ["--retry-stopped"]):
        assert (
            backfill.main(
                argv + extra,
                environ=f.TRACKING_ENV,
                now_ms=clock.ms,
                stdout=StringIO(),
                transport=httpx.MockTransport(f.ArtifactMlflow().handler),
            )
            == 0
        )
    assert [call.kwargs["retry_stopped"] for call in register.call_args_list] == [False, True]
    for call in register.call_args_list:
        assert call.kwargs["source_database"] == database


@pytest.mark.parametrize(
    "options",
    [
        "--register --dry-run --outbox X",
        "--register",
        "--dry-run --outbox X",
        "--retry-stopped",
        "--dry-run --retry-stopped",
        "--register --outbox sqlite:///x",
        "--register --outbox file:x",
        "--register --outbox http://x",
    ],
)
def test_register_usage_errors_touch_nothing(tmp_path: Path, options: str) -> None:
    path = tmp_path / "missing.db"
    buf = StringIO()
    assert (
        backfill.main(
            ["--source-id", "1", "--database", str(path), *options.split()],
            environ=f.RaisingEnviron(),
            now_ms=Mock(side_effect=AssertionError),
            stdout=buf,
        )
        == 64
    )
    assert buf.getvalue().encode("ascii") == render_refusal(Reason.USAGE)
    assert not path.exists()


def test_dry_run_is_unchanged_and_builds_no_client(
    database: Path, clock: f.FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    buf = StringIO()
    monkeypatch.setattr(backfill, "build_http_client", Mock(side_effect=AssertionError))
    assert (
        backfill.main(
            ["--source-id", "1", "--database", str(database), "--dry-run"],
            environ=f.TRACKING_ENV,
            now_ms=clock.ms,
            stdout=buf,
            transport=httpx.MockTransport(Mock(side_effect=AssertionError)),
        )
        == 0
    )
    plan = backfill_plan(snapshot(database), analysis_key=f.s1_key(1), registered_ms=f.REGISTERED_MS)
    assert buf.getvalue().encode("ascii") == render_dry_run(plan)


def test_register_default_transport_is_never_used_before_refusal(
    tmp_path: Path, database: Path, clock: f.FakeClock
) -> None:
    live = f.app_outbox(tmp_path)
    f.add_live_row(live, f.s1_key(1))
    buf = StringIO()
    assert backfill.main(args(database, live), environ=f.TRACKING_ENV, now_ms=clock.ms, stdout=buf) == 11
    assert json.loads(buf.getvalue())["reason"] == "live_run_exists"
