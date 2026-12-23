"""Send MLflow REST requests and resolve service experiments and runs."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from enum import StrEnum
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, JsonValue, TypeAdapter, ValidationError

from setlister.tracking.batch import BatchRequest, _validate_key_value


class Operation(StrEnum):
    GET_EXPERIMENT = "get_experiment"
    CREATE_EXPERIMENT = "create_experiment"
    SEARCH_RUNS = "search_runs"
    CREATE_RUN = "create_run"
    LOG_BATCH = "log_batch"
    UPDATE_RUN = "update_run"
    SET_TAG = "set_tag"
    UPLOAD_ARTIFACT = "upload_artifact"


class FailureKind(StrEnum):
    TRANSIENT = "transient"
    PERMANENT = "permanent"
    UNKNOWN_OUTCOME = "unknown_outcome"


class RunStatus(StrEnum):
    RUNNING = "RUNNING"
    FINISHED = "FINISHED"
    FAILED = "FAILED"
    KILLED = "KILLED"


class TrackingTransportError(Exception):
    def __init__(
        self,
        operation: Operation,
        kind: FailureKind,
        status: int | None = None,
        error_code: str | None = None,
    ) -> None:
        self.operation: Operation = operation
        self.kind: FailureKind = kind
        self.status: int | None = status
        self.error_code: str | None = None
        message = f"MLflow {operation.value} failed: {kind.value}"
        if status is not None:
            message += f" (HTTP {status})"
        if error_code is not None and re.fullmatch(r"[A-Z_]{1,64}", error_code):
            self.error_code = error_code
            message += f" {error_code}"
        super().__init__(message)


CREATE_OPERATIONS = frozenset({Operation.CREATE_EXPERIMENT, Operation.CREATE_RUN})
ARTIFACT_PROXY_ENDPOINT = "api/2.0/mlflow-artifacts/artifacts"
ARTIFACT_UPLOAD_CONTENT_TYPE = "application/octet-stream"
SERVICE_EXPERIMENT_PREFIX = "TrackSync/service-"
ANALYSIS_KEY_TAG = "tracksync.analysis_key"
_EXPERIMENT_NOT_FOUND = (404, "RESOURCE_DOES_NOT_EXIST")
_JSON = TypeAdapter[JsonValue](JsonValue)


class MlflowRun(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    run_id: str
    start_time: int
    artifact_uri: str


def artifact_proxy_path(run: MlflowRun, path: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{32}", run.run_id):
        raise TrackingTransportError(Operation.UPLOAD_ARTIFACT, FailureKind.PERMANENT)
    match = re.fullmatch(r"mlflow-artifacts:/([0-9]{1,19})/([0-9a-f]{32})/artifacts", run.artifact_uri)
    if match is None or match[2] != run.run_id:
        raise TrackingTransportError(Operation.UPLOAD_ARTIFACT, FailureKind.PERMANENT)
    if not re.fullmatch(r"[a-z0-9_]+(?:/[a-z0-9_]+)*\.(?:json|csv|svg|html)", path):
        raise TrackingTransportError(Operation.UPLOAD_ARTIFACT, FailureKind.PERMANENT)
    return f"{match[1]}/{run.run_id}/artifacts/{path}"


class ResolvedRun(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    run: MlflowRun
    origin: Literal["found", "created", "found_after_unknown"]
    duplicate_count: int


class _ExperimentInfo(BaseModel):
    experiment_id: str
    lifecycle_stage: str


class _ExperimentLookup(BaseModel):
    experiment: _ExperimentInfo


class _ExperimentCreated(BaseModel):
    experiment_id: str


class _RunEntry(BaseModel):
    info: MlflowRun


class _RunSearchResult(BaseModel):
    runs: list[_RunEntry] = Field(default_factory=list)


class _RunCreateResult(BaseModel):
    run: _RunEntry


def _validate_analysis_key(key: str) -> None:
    if re.fullmatch(r"[0-9a-f]{32}", key) is None:
        raise ValueError("analysis key must be 32 lowercase hex characters")


def _validate_run_tags(tags: Mapping[str, str]) -> None:
    if ANALYSIS_KEY_TAG in tags:
        raise ValueError("tags must not override tracksync.analysis_key")


def _response_error_code(response: httpx.Response) -> str | None:
    try:
        body = _JSON.validate_json(response.content)
    except ValidationError:
        return None
    if isinstance(body, dict):
        code = body.get("error_code")
        if isinstance(code, str):
            return code
    return None


class MlflowRestClient:
    def __init__(self, base_uri: str, http: httpx.Client) -> None:
        self._base_uri = base_uri
        self._http = http

    def get_or_create_experiment(self, name: str) -> str:
        if not name.startswith(SERVICE_EXPERIMENT_PREFIX) or name == SERVICE_EXPERIMENT_PREFIX:
            raise TrackingTransportError(Operation.GET_EXPERIMENT, FailureKind.PERMANENT)

        try:
            return self._get_experiment(name)
        except TrackingTransportError as error:
            if (error.status, error.error_code) != _EXPERIMENT_NOT_FOUND:
                raise

        try:
            result = self.request(
                Operation.CREATE_EXPERIMENT,
                "POST",
                "experiments/create",
                body={"name": name},
                model=_ExperimentCreated,
            )
        except TrackingTransportError as error:
            if (error.status, error.error_code) == (400, "RESOURCE_ALREADY_EXISTS"):
                return self._get_experiment(name)
            if error.kind is FailureKind.UNKNOWN_OUTCOME:
                try:
                    return self._get_experiment(name)
                except TrackingTransportError as lookup_error:
                    if (lookup_error.status, lookup_error.error_code) != _EXPERIMENT_NOT_FOUND:
                        raise
            raise

        assert isinstance(result, _ExperimentCreated)
        return result.experiment_id

    def _get_experiment(self, name: str) -> str:
        result = self.request(
            Operation.GET_EXPERIMENT,
            "GET",
            "experiments/get-by-name",
            params={"experiment_name": name},
            model=_ExperimentLookup,
        )
        assert isinstance(result, _ExperimentLookup)
        if result.experiment.lifecycle_stage != "active":
            raise TrackingTransportError(Operation.GET_EXPERIMENT, FailureKind.PERMANENT)
        return result.experiment.experiment_id

    def find_runs(self, experiment_id: str, key: str) -> list[MlflowRun]:
        _validate_analysis_key(key)
        result = self.request(
            Operation.SEARCH_RUNS,
            "POST",
            "runs/search",
            body={
                "experiment_ids": [experiment_id],
                "filter": f"tags.\"{ANALYSIS_KEY_TAG}\" = '{key}'",
                "run_view_type": "ACTIVE_ONLY",
                "max_results": 10,
                "order_by": ["attributes.start_time ASC"],
            },
            model=_RunSearchResult,
        )
        assert isinstance(result, _RunSearchResult)
        return sorted((entry.info for entry in result.runs), key=lambda run: (run.start_time, run.run_id))

    def create_run(
        self, experiment_id: str, key: str, *, run_name: str, start_time_ms: int, tags: Mapping[str, str]
    ) -> MlflowRun:
        _validate_analysis_key(key)
        _validate_run_tags(tags)
        run_tags: list[JsonValue] = [{"key": ANALYSIS_KEY_TAG, "value": key}]
        run_tags.extend({"key": tag, "value": value} for tag, value in tags.items())
        result = self.request(
            Operation.CREATE_RUN,
            "POST",
            "runs/create",
            body={
                "experiment_id": experiment_id,
                "run_name": run_name,
                "start_time": start_time_ms,
                "tags": run_tags,
            },
            model=_RunCreateResult,
        )
        assert isinstance(result, _RunCreateResult)
        return result.run.info

    def resolve_run(
        self, experiment_id: str, key: str, *, run_name: str, start_time_ms: int, tags: Mapping[str, str]
    ) -> ResolvedRun:
        _validate_run_tags(tags)
        runs = self.find_runs(experiment_id, key)
        if runs:
            return ResolvedRun(run=runs[0], origin="found", duplicate_count=len(runs) - 1)

        try:
            run = self.create_run(
                experiment_id, key, run_name=run_name, start_time_ms=start_time_ms, tags=tags
            )
        except TrackingTransportError as error:
            if error.kind is not FailureKind.UNKNOWN_OUTCOME:
                raise
            runs = self.find_runs(experiment_id, key)
            if not runs:
                raise
            return ResolvedRun(run=runs[0], origin="found_after_unknown", duplicate_count=len(runs) - 1)

        return ResolvedRun(run=run, origin="created", duplicate_count=0)

    def log_batch(self, run_id: str, batch: BatchRequest) -> None:
        self.request(
            Operation.LOG_BATCH,
            "POST",
            "runs/log-batch",
            body={
                "run_id": run_id,
                "params": [{"key": key, "value": value} for key, value in batch.params.items()],
                "tags": [{"key": key, "value": value} for key, value in batch.tags.items()],
                "metrics": [
                    {
                        "key": metric.key,
                        "value": metric.value,
                        "timestamp": metric.timestamp,
                        "step": metric.step,
                    }
                    for metric in batch.metrics
                ],
            },
        )

    def update_run(self, run_id: str, status: RunStatus, end_time_ms: int) -> None:
        self.request(
            Operation.UPDATE_RUN,
            "POST",
            "runs/update",
            body={"run_id": run_id, "status": status.value, "end_time": end_time_ms},
        )

    def set_tag(self, run_id: str, key: str, value: str) -> None:
        _validate_key_value("tag", key, value)
        self.request(
            Operation.SET_TAG, "POST", "runs/set-tag", body={"run_id": run_id, "key": key, "value": value}
        )

    def upload_artifact(self, run: MlflowRun, path: str, data: bytes) -> None:
        suffix = artifact_proxy_path(run, path)
        self._send(
            Operation.UPLOAD_ARTIFACT,
            lambda: self._http.request(
                "PUT",
                f"{self._base_uri}/{ARTIFACT_PROXY_ENDPOINT}/{suffix}",
                content=data,
                headers={"Content-Type": ARTIFACT_UPLOAD_CONTENT_TYPE},
            ),
        )

    def request(
        self,
        operation: Operation,
        method: Literal["GET", "POST"],
        endpoint: str,
        *,
        params: Mapping[str, str] | None = None,
        body: JsonValue = None,
        model: type[BaseModel] | None = None,
    ) -> JsonValue | BaseModel:
        response = self._send(
            operation,
            lambda: self._http.request(
                method, f"{self._base_uri}/api/2.0/mlflow/{endpoint}", params=params, json=body
            ),
        )
        try:
            if model is None:
                return _JSON.validate_json(response.content)
            return model.model_validate_json(response.content)
        except ValidationError:
            kind = FailureKind.UNKNOWN_OUTCOME if operation in CREATE_OPERATIONS else FailureKind.PERMANENT
            raise TrackingTransportError(operation, kind, response.status_code) from None

    @staticmethod
    def _send(operation: Operation, send: Callable[[], httpx.Response]) -> httpx.Response:
        is_create = operation in CREATE_OPERATIONS
        uncertain_kind = FailureKind.UNKNOWN_OUTCOME if is_create else FailureKind.TRANSIENT
        try:
            response = send()
        except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout):
            raise TrackingTransportError(operation, FailureKind.TRANSIENT) from None
        except httpx.HTTPError:
            raise TrackingTransportError(operation, uncertain_kind) from None

        status = response.status_code
        if not response.is_success:
            if status in (408, 429):
                kind = FailureKind.TRANSIENT
            elif 500 <= status <= 599:
                kind = uncertain_kind
            else:
                kind = FailureKind.PERMANENT
            raise TrackingTransportError(operation, kind, status, _response_error_code(response))
        return response


def build_http_client(timeout_seconds: float, transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(timeout=httpx.Timeout(timeout_seconds), follow_redirects=False, transport=transport)
