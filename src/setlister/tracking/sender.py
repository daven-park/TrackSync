"""Resolve MLflow runs and deliver events under a fenced outbox lease."""

import logging
from collections.abc import Callable
from enum import StrEnum

from sqlalchemy.exc import SQLAlchemyError

from setlister.tracking.batch import BatchLimitError, Metric, split_batch
from setlister.tracking.outbox import (
    Claim,
    LeaseLostError,
    OutboxError,
    Outcome,
    RowState,
    RunIdentity,
    StopReason,
    TerminalEvent,
    TrackingOutbox,
    new_owner_token,
)
from setlister.tracking.rest import (
    FailureKind,
    MlflowRestClient,
    MlflowRun,
    RunStatus,
    TrackingTransportError,
)

_LOG = logging.getLogger("setlister.tracking")

SETTLE_SECONDS = 600
MAX_CREATE_ATTEMPTS = 3
PROGRESS_METRIC = "progress.chunks_done"
OUTCOME_TAG = "tracksync.outcome"
FINALIZED_TAG = "tracksync.finalized"
UNCONFIRMED_ERROR = "run creation unconfirmed"

LeaseRenewal = Callable[[], None]
ArtifactUpload = Callable[[str, MlflowRun, LeaseRenewal], None]


class ArtifactsUnavailableError(Exception):
    def __init__(self, reason: StopReason) -> None:
        super().__init__(reason.value)
        self.reason = reason


class PassResult(StrEnum):
    IDLE = "idle"
    DELIVERED = "delivered"
    FINALIZED = "finalized"
    RETRY_SCHEDULED = "retry_scheduled"
    STOPPED = "stopped"
    LEASE_LOST = "lease_lost"
    STORE_ERROR = "store_error"


class OutboxSender:
    def __init__(
        self,
        outbox: TrackingOutbox,
        client: MlflowRestClient,
        *,
        experiment: str,
        clock_ms: Callable[[], int],
        owner: str | None = None,
        upload_artifacts: ArtifactUpload | None = None,
    ) -> None:
        self._outbox = outbox
        self._client = client
        self._experiment = experiment
        self._experiment_id: str | None = None
        self._clock_ms = clock_ms
        self._owner = new_owner_token() if owner is None else owner
        self._upload_artifacts = upload_artifacts

    def run_once(self, *, analysis_key: str | None = None) -> PassResult:
        try:
            claim = self._outbox.claim_next(self._owner, now_ms=self._clock_ms(), analysis_key=analysis_key)
            if claim is None:
                return PassResult.IDLE
            return self._process(claim)
        except LeaseLostError:
            return PassResult.LEASE_LOST
        except Exception as exc:
            _LOG.warning("%s", type(exc).__name__)
            return PassResult.STORE_ERROR

    def drain(self, *, limit: int, analysis_key: str | None = None) -> list[PassResult]:
        if isinstance(limit, bool) or limit < 1:
            raise ValueError("limit must be a positive integer")
        results: list[PassResult] = []
        for _ in range(limit):
            result = self.run_once(analysis_key=analysis_key)
            results.append(result)
            if result == PassResult.IDLE:
                break
        return results

    def _process(self, claim: Claim) -> PassResult:
        try:
            if claim.run_id is None:
                resolved = self._identify(claim)
                if isinstance(resolved, PassResult):
                    return resolved
                claim = resolved
            return self._deliver(claim)
        except TrackingTransportError as exc:
            return self._failure(claim, exc.kind, str(exc))
        except ArtifactsUnavailableError as exc:
            self._outbox.stop(claim, exc.reason, exc.reason.value, now_ms=self._clock_ms())
            _LOG.warning("tracking artifacts unavailable: %s", exc.reason.value)
            return PassResult.STOPPED
        except BatchLimitError:
            self._outbox.stop(claim, StopReason.PAYLOAD_INVALID, "BatchLimitError", now_ms=self._clock_ms())
            return PassResult.STOPPED
        except (SQLAlchemyError, OutboxError):
            raise
        except Exception as exc:
            _LOG.warning("%s", type(exc).__name__)
            return self._failure(claim, FailureKind.TRANSIENT, f"unexpected {type(exc).__name__}")

    def _failure(self, claim: Claim, kind: FailureKind, message: str) -> PassResult:
        state = self._outbox.record_failure(claim, kind, message, now_ms=self._clock_ms())
        return PassResult.STOPPED if state == RowState.STOPPED else PassResult.RETRY_SCHEDULED

    def _identify(self, claim: Claim) -> Claim | PassResult:
        key = claim.analysis_key
        if self._experiment_id is None:
            claim = self._outbox.renew(claim, now_ms=self._clock_ms())
            self._experiment_id = self._client.get_or_create_experiment(self._experiment)
        exp = self._experiment_id
        claim = self._outbox.renew(claim, now_ms=self._clock_ms())
        runs = self._client.find_runs(exp, key)
        if runs:
            return self._outbox.set_run_id(
                claim, runs[0], duplicate_count=len(runs) - 1, now_ms=self._clock_ms()
            )

        if claim.identity == RunIdentity.CREATE_UNCONFIRMED:
            assert claim.create_since_ms is not None
            if self._clock_ms() - claim.create_since_ms < SETTLE_SECONDS * 1000:
                return self._failure(claim, FailureKind.UNKNOWN_OUTCOME, UNCONFIRMED_ERROR)
            if claim.create_attempts >= MAX_CREATE_ATTEMPTS:
                self._outbox.stop(
                    claim, StopReason.CREATE_UNCONFIRMED_LIMIT, UNCONFIRMED_ERROR, now_ms=self._clock_ms()
                )
                return PassResult.STOPPED

        opening = claim.opening
        claim = self._outbox.mark_create_intent(claim, now_ms=self._clock_ms())
        claim = self._outbox.renew(claim, now_ms=self._clock_ms())
        try:
            run = self._client.create_run(
                exp, key, run_name=opening.run_name, start_time_ms=opening.start_time_ms, tags=opening.tags
            )
        except TrackingTransportError as exc:
            if exc.kind == FailureKind.TRANSIENT:
                self._outbox.clear_create_intent(claim, now_ms=self._clock_ms())
            raise
        return self._outbox.set_run_id(claim, run, duplicate_count=0, now_ms=self._clock_ms())

    def _deliver(self, claim: Claim) -> PassResult:
        run_id = claim.run_id
        assert run_id is not None
        for event in self._outbox.pending_events(claim):
            if event.terminal is not None:
                self._send_terminal(claim, run_id, event.terminal)
                self._outbox.finalize(claim, event.seq, now_ms=self._clock_ms())
                return PassResult.FINALIZED

            n = event.chunks_done
            assert n is not None
            metrics = [Metric(key=PROGRESS_METRIC, value=float(n), timestamp=event.created_ms, step=n)]
            for batch in split_batch({}, {}, metrics, run_id=run_id):
                claim = self._outbox.renew(claim, now_ms=self._clock_ms())
                self._client.log_batch(run_id, batch)
            self._outbox.mark_event_sent(claim, event.seq, now_ms=self._clock_ms())
        self._outbox.release(claim, now_ms=self._clock_ms())
        return PassResult.DELIVERED

    def _send_terminal(self, claim: Claim, run_id: str, terminal: TerminalEvent) -> None:
        record = terminal.record
        tags = {**record.tags, OUTCOME_TAG: terminal.outcome.value}
        metrics = [
            Metric(key=m.key, value=m.value, timestamp=terminal.end_time_ms, step=m.step)
            for m in record.metrics
        ]
        for batch in split_batch(record.params, tags, metrics, run_id=run_id):
            claim = self._outbox.renew(claim, now_ms=self._clock_ms())
            self._client.log_batch(run_id, batch)

        if self._upload_artifacts is not None:
            assert claim.artifact_uri is not None
            run = MlflowRun(
                run_id=run_id, start_time=claim.opening.start_time_ms, artifact_uri=claim.artifact_uri
            )
            claim = self._outbox.renew(claim, now_ms=self._clock_ms())

            def renew() -> None:
                self._outbox.renew(claim, now_ms=self._clock_ms())

            self._upload_artifacts(claim.analysis_key, run, renew)

        status = (
            RunStatus.FINISHED if terminal.outcome in (Outcome.DONE, Outcome.PARTIAL) else RunStatus.FAILED
        )
        claim = self._outbox.renew(claim, now_ms=self._clock_ms())
        self._client.update_run(run_id, status, terminal.end_time_ms)
        claim = self._outbox.renew(claim, now_ms=self._clock_ms())
        self._client.set_tag(run_id, FINALIZED_TAG, "true")
