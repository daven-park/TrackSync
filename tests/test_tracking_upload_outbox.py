import logging
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from tracking_artifact_fixtures import LIVE_KEY, live_full_artifacts
from tracking_upload_fixtures import (
    EXPERIMENT,
    OTHER_OWNER,
    OWNER,
    ArtifactMlflow,
    FakeClock,
    recording_client,
    spooled_outbox,
)

from setlister.tracking.outbox import StopReason, TrackingOutbox
from setlister.tracking.rest import MlflowRun
from setlister.tracking.sender import (
    ArtifactsUnavailableError,
    ArtifactUpload,
    LeaseRenewal,
    OutboxSender,
    PassResult,
)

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
