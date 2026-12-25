import json

import pytest

from setlister.tracking import batch

pytestmark = pytest.mark.unit


def _body_size(run_id: str, request: batch.BatchRequest) -> int:
    payload = {
        "run_id": run_id,
        "params": [{"key": key, "value": value} for key, value in request.params.items()],
        "tags": [{"key": key, "value": value} for key, value in request.tags.items()],
        "metrics": [metric.model_dump() for metric in request.metrics],
    }
    return len(json.dumps(payload, separators=(",", ":")).encode("utf-8"))


def test_batch_is_split_within_mlflow_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    run_id = 'run-"한🎵'
    params = {f"p{index:03}": str(index) for index in range(150)}
    tags = {f"t{index:03}": str(index) for index in reversed(range(20))}
    metrics = [batch.Metric(key="m", value=float(index), timestamp=index) for index in range(1200)]
    requests = batch.split_batch(params, tags, metrics, run_id=run_id)

    assert [(len(part.params), len(part.tags), len(part.metrics)) for part in requests] == [
        (100, 0, 0),
        (50, 20, 930),
        (0, 0, 270),
    ]
    assert [item for part in requests for item in part.params.items()] == list(params.items())
    assert [item for part in requests for item in part.tags.items()] == list(tags.items())
    assert [metric for part in requests for metric in part.metrics] == metrics
    assert all(_body_size(run_id, part) <= batch.MAX_BODY_BYTES for part in requests)
    assert batch.split_batch({}, {}, [], run_id=run_id) == []

    tag_requests = batch.split_batch({"p": ""}, {**tags, **params}, [], run_id=run_id)
    assert [len(part.tags) for part in tag_requests] == [100, 70]
    assert [item for part in tag_requests for item in part.tags.items()] == [*tags.items(), *params.items()]
    metric_requests = batch.split_batch({}, {}, metrics, run_id=run_id)
    assert [len(part.metrics) for part in metric_requests] == [1000, 200]

    long_params = {f"{index:03}{'p' * 247}": "" for index in range(100)}
    long_tags = {f"t{index:03}": "한🎵" * 125 for index in range(100)}
    (large_request,) = batch.split_batch(long_params, long_tags, [], run_id=run_id)
    assert large_request.params == long_params
    assert large_request.tags == long_tags
    assert _body_size(run_id, large_request) < batch.MAX_BODY_BYTES

    monkeypatch.setattr(batch, "MAX_BODY_BYTES", 3000)
    smaller_requests = batch.split_batch(long_params, long_tags, metrics[:2], run_id=run_id)
    assert len(smaller_requests) > 1
    assert all(part.params or part.tags or part.metrics for part in smaller_requests)
    assert all(_body_size(run_id, part) <= batch.MAX_BODY_BYTES for part in smaller_requests)
    assert [item for part in smaller_requests for item in part.params.items()] == list(long_params.items())
    assert [item for part in smaller_requests for item in part.tags.items()] == list(long_tags.items())
    assert [metric for part in smaller_requests for metric in part.metrics] == metrics[:2]

    escaped_params = {'한"': "🎵", "z": "\\\n"}
    (exact_request,) = batch.split_batch(escaped_params, {}, metrics[:1], run_id=run_id)
    exact_size = _body_size(run_id, exact_request)
    monkeypatch.setattr(batch, "MAX_BODY_BYTES", exact_size)
    assert batch.split_batch(escaped_params, {}, metrics[:1], run_id=run_id) == [exact_request]
    monkeypatch.setattr(batch, "MAX_BODY_BYTES", exact_size - 1)
    assert batch.split_batch(escaped_params, {}, metrics[:1], run_id=run_id) == [
        batch.BatchRequest(params=escaped_params, tags={}, metrics=[]),
        batch.BatchRequest(params={}, tags={}, metrics=metrics[:1]),
    ]

    monkeypatch.setattr(batch, "MAX_BODY_BYTES", 1)
    with pytest.raises(batch.BatchLimitError) as caught:
        batch.split_batch({"p": "private value"}, {}, [], run_id=run_id)
    assert "private value" not in str(caught.value)


@pytest.mark.parametrize(
    ("kind", "key", "value", "step", "timestamp", "expected"),
    [
        pytest.param("param", "k" * 251, "", 0, 0, "param key must be 1 to 250 characters", id="param-key"),
        pytest.param("tag", "k" * 251, "", 0, 0, "tag key must be 1 to 250 characters", id="tag-key"),
        pytest.param(
            "metric", "k" * 251, 0.0, 0, 0, "metric key must be 1 to 250 characters", id="metric-key"
        ),
        pytest.param("param", "", "", 0, 0, "param key must be 1 to 250 characters", id="empty-key"),
        pytest.param(
            "param", "p", "v" * 251, 0, 0, "param value must be at most 250 characters: p", id="param-value"
        ),
        pytest.param(
            "tag", "t", "v" * 251, 0, 0, "tag value must be at most 250 characters: t", id="tag-value"
        ),
        pytest.param("metric", "m", float("nan"), 0, 0, "metric value must be finite: m", id="nan"),
        pytest.param("metric", "m", float("inf"), 0, 0, "metric value must be finite: m", id="infinity"),
        pytest.param(
            "metric", "m", float("-inf"), 0, 0, "metric value must be finite: m", id="negative-infinity"
        ),
        pytest.param(
            "metric", "m", 0.0, -1, 0, "metric step and timestamp must be non-negative: m", id="step"
        ),
        pytest.param(
            "metric", "m", 0.0, 0, -1, "metric step and timestamp must be non-negative: m", id="timestamp"
        ),
    ],
)
def test_oversized_entries_are_rejected(
    kind: str, key: str, value: str | float, step: int, timestamp: int, expected: str
) -> None:
    params = {key: str(value)} if kind == "param" else {}
    tags = {key: str(value)} if kind == "tag" else {}
    metrics = (
        [batch.Metric(key=key, value=float(value), timestamp=timestamp, step=step)]
        if kind == "metric"
        else []
    )

    with pytest.raises(batch.BatchLimitError) as caught:
        batch.split_batch(params, tags, metrics, run_id="r")

    assert str(caught.value) == expected
    assert "k" * 251 not in str(caught.value)
    assert "v" * 251 not in str(caught.value)
