"""Classify MLflow REST request outcomes."""

from __future__ import annotations

import re
from collections.abc import Mapping
from enum import StrEnum
from typing import Literal

import httpx
from pydantic import BaseModel, JsonValue, TypeAdapter, ValidationError


class Operation(StrEnum):
    GET_EXPERIMENT = "get_experiment"
    CREATE_EXPERIMENT = "create_experiment"
    SEARCH_RUNS = "search_runs"
    CREATE_RUN = "create_run"
    LOG_BATCH = "log_batch"
    UPDATE_RUN = "update_run"
    SET_TAG = "set_tag"


class FailureKind(StrEnum):
    TRANSIENT = "transient"
    PERMANENT = "permanent"
    UNKNOWN_OUTCOME = "unknown_outcome"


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
_JSON = TypeAdapter[JsonValue](JsonValue)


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
        is_create = operation in CREATE_OPERATIONS
        uncertain_kind = FailureKind.UNKNOWN_OUTCOME if is_create else FailureKind.TRANSIENT
        try:
            response = self._http.request(
                method, f"{self._base_uri}/api/2.0/mlflow/{endpoint}", params=params, json=body
            )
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

        try:
            if model is None:
                return _JSON.validate_json(response.content)
            return model.model_validate_json(response.content)
        except ValidationError:
            kind = FailureKind.UNKNOWN_OUTCOME if is_create else FailureKind.PERMANENT
            raise TrackingTransportError(operation, kind, status) from None


def build_http_client(timeout_seconds: float, transport: httpx.BaseTransport | None = None) -> httpx.Client:
    return httpx.Client(timeout=httpx.Timeout(timeout_seconds), follow_redirects=False, transport=transport)
