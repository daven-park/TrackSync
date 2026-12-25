"""Validate and split MLflow run records into bounded requests."""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict, JsonValue

MAX_PARAMS = 100
MAX_TAGS = 100
MAX_METRICS = 1000
MAX_ENTRIES = 1000
MAX_KEY_LENGTH = 250
MAX_VALUE_LENGTH = 250
MAX_BODY_BYTES = 1_000_000


class BatchLimitError(ValueError): ...


class Metric(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    key: str
    value: float
    timestamp: int
    step: int = 0


class BatchRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    params: dict[str, str]
    tags: dict[str, str]
    metrics: list[Metric]


def _validate_key(kind: Literal["param", "tag", "metric"], key: str) -> None:
    if not 1 <= len(key) <= MAX_KEY_LENGTH:
        raise BatchLimitError(f"{kind} key must be 1 to 250 characters")


def _validate_key_value(kind: Literal["param", "tag"], key: str, value: str) -> None:
    _validate_key(kind, key)
    if len(value) > MAX_VALUE_LENGTH:
        raise BatchLimitError(f"{kind} value must be at most 250 characters: {key}")


def _validate_metric(metric: Metric) -> None:
    _validate_key("metric", metric.key)
    if not math.isfinite(metric.value):
        raise BatchLimitError(f"metric value must be finite: {metric.key}")
    if metric.step < 0 or metric.timestamp < 0:
        raise BatchLimitError(f"metric step and timestamp must be non-negative: {metric.key}")


def _json_size(payload: JsonValue) -> int:
    return len(json.dumps(payload, separators=(",", ":")).encode("utf-8"))


def split_batch(
    params: Mapping[str, str], tags: Mapping[str, str], metrics: Sequence[Metric], *, run_id: str
) -> list[BatchRequest]:
    requests: list[BatchRequest] = []
    current = BatchRequest(params={}, tags={}, metrics=[])
    empty_body_size = _json_size({"run_id": run_id, "params": [], "tags": [], "metrics": []})
    body_size = empty_body_size
    entries = 0

    def reserve(item_size: int, field_count: int, field_limit: int) -> None:
        nonlocal current, body_size, entries
        if empty_body_size + item_size > MAX_BODY_BYTES:
            raise BatchLimitError("batch entry exceeds maximum request body size")

        # An empty array's brackets are included in the envelope. Only later items add a comma.
        next_body_size = body_size + item_size + int(field_count > 0)
        if field_count == field_limit or entries == MAX_ENTRIES or next_body_size > MAX_BODY_BYTES:
            requests.append(current)
            current = BatchRequest(params={}, tags={}, metrics=[])
            next_body_size = empty_body_size + item_size
            entries = 0
        body_size = next_body_size
        entries += 1

    for key, value in params.items():
        _validate_key_value("param", key, value)
        reserve(_json_size({"key": key, "value": value}), len(current.params), MAX_PARAMS)
        current.params[key] = value
    for key, value in tags.items():
        _validate_key_value("tag", key, value)
        reserve(_json_size({"key": key, "value": value}), len(current.tags), MAX_TAGS)
        current.tags[key] = value
    for metric in metrics:
        _validate_metric(metric)
        reserve(_json_size(metric.model_dump()), len(current.metrics), MAX_METRICS)
        current.metrics.append(metric)

    if entries:
        requests.append(current)
    return requests
