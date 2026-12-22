import json
from collections.abc import Callable, Sequence

import httpx
import pytest
from pydantic import BaseModel, ConfigDict, JsonValue

from setlister.tracking.batch import BatchLimitError, BatchRequest, Metric
from setlister.tracking.rest import (
    FailureKind,
    MlflowRestClient,
    Operation,
    RunStatus,
    TrackingTransportError,
    build_http_client,
)

pytestmark = pytest.mark.unit


class _MockResult(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    ok: bool


@pytest.mark.parametrize("operation", [Operation.GET_EXPERIMENT, Operation.CREATE_RUN])
@pytest.mark.parametrize(
    ("outcome", "payload", "read_kind", "create_kind", "error_code"),
    [
        (httpx.ConnectError, None, FailureKind.TRANSIENT, FailureKind.TRANSIENT, None),
        (httpx.ConnectTimeout, None, FailureKind.TRANSIENT, FailureKind.TRANSIENT, None),
        (httpx.PoolTimeout, None, FailureKind.TRANSIENT, FailureKind.TRANSIENT, None),
        (httpx.ReadTimeout, None, FailureKind.TRANSIENT, FailureKind.UNKNOWN_OUTCOME, None),
        (httpx.WriteTimeout, None, FailureKind.TRANSIENT, FailureKind.UNKNOWN_OUTCOME, None),
        (httpx.ReadError, None, FailureKind.TRANSIENT, FailureKind.UNKNOWN_OUTCOME, None),
        (httpx.WriteError, None, FailureKind.TRANSIENT, FailureKind.UNKNOWN_OUTCOME, None),
        (httpx.RemoteProtocolError, None, FailureKind.TRANSIENT, FailureKind.UNKNOWN_OUTCOME, None),
        (httpx.RequestError, None, FailureKind.TRANSIENT, FailureKind.UNKNOWN_OUTCOME, None),
        (408, b"not json", FailureKind.TRANSIENT, FailureKind.TRANSIENT, None),
        (429, [], FailureKind.TRANSIENT, FailureKind.TRANSIENT, None),
        (500, {"error_code": 1}, FailureKind.TRANSIENT, FailureKind.UNKNOWN_OUTCOME, None),
        (503, {}, FailureKind.TRANSIENT, FailureKind.UNKNOWN_OUTCOME, None),
        (400, {}, FailureKind.PERMANENT, FailureKind.PERMANENT, None),
        (
            404,
            {"error_code": "INVALID_PARAMETER_VALUE"},
            FailureKind.PERMANENT,
            FailureKind.PERMANENT,
            "INVALID_PARAMETER_VALUE",
        ),
        (302, {}, FailureKind.PERMANENT, FailureKind.PERMANENT, None),
        (200, b"not json", FailureKind.PERMANENT, FailureKind.UNKNOWN_OUTCOME, None),
        (200, {"invalid": True}, FailureKind.PERMANENT, FailureKind.UNKNOWN_OUTCOME, None),
        (200, {"ok": True}, None, None, None),
        (200, {"ok": True, "extra": "ignored"}, None, None, None),
    ],
)
def test_responses_are_classified_by_status_and_operation(
    operation: Operation,
    outcome: int | type[httpx.RequestError],
    payload: JsonValue | bytes,
    read_kind: FailureKind | None,
    create_kind: FailureKind | None,
    error_code: str | None,
) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if not isinstance(outcome, int):
            raise outcome("redacted transport detail", request=request)
        headers = {"Location": "/unexpected-redirect"}
        if isinstance(payload, bytes):
            return httpx.Response(outcome, headers=headers, content=payload)
        return httpx.Response(outcome, headers=headers, json=payload)

    is_create = operation is Operation.CREATE_RUN
    expected_kind = create_kind if is_create else read_kind
    method = "POST" if is_create else "GET"
    use_model = outcome == 200 and isinstance(payload, dict) and payload != {"ok": True}
    with build_http_client(2.5, httpx.MockTransport(handler)) as http:
        assert http.follow_redirects is False
        assert http.timeout == httpx.Timeout(2.5)
        client = MlflowRestClient("http://mlflow:5000", http)

        def make_request() -> JsonValue | BaseModel:
            params = None if is_create else {"name": "synthetic"}
            body: JsonValue = {"name": "synthetic"} if is_create else None
            if use_model:
                return client.request(
                    operation, method, "example", params=params, body=body, model=_MockResult
                )
            return client.request(operation, method, "example", params=params, body=body)

        if expected_kind is None:
            expected_result = _MockResult(ok=True) if use_model else {"ok": True}
            assert make_request() == expected_result
        else:
            with pytest.raises(TrackingTransportError) as caught:
                make_request()
            error = caught.value
            assert error.operation is operation
            assert error.kind is expected_kind
            assert error.status == (outcome if isinstance(outcome, int) else None)
            assert error.error_code == error_code
            assert "redacted transport detail" not in str(error)
            assert error.__cause__ is None
            assert error.__suppress_context__ or error.__context__ is None

    (request,) = requests
    assert request.url.path == "/api/2.0/mlflow/example"
    assert request.method == method
    if is_create:
        assert request.headers["Content-Type"] == "application/json"
        assert json.loads(request.content) == {"name": "synthetic"}
    else:
        assert request.url.params["name"] == "synthetic"
        assert request.content == b""


@pytest.mark.parametrize(
    ("response_code", "expected_code"),
    [
        ("TEMPORARILY_UNAVAILABLE", "TEMPORARILY_UNAVAILABLE"),
        ("bad code!", None),
        ("A" * 65, None),
        ("CODE\n", None),
    ],
)
def test_transport_errors_never_echo_uri_body_or_salt(response_code: str, expected_code: str | None) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error_code": response_code, "message": "secret-body"})

    with build_http_client(5.0, httpx.MockTransport(handler)) as http:
        client = MlflowRestClient("http://mlflow:5000", http)
        with pytest.raises(TrackingTransportError) as caught:
            client.request(Operation.CREATE_RUN, "POST", "example", body={"tag": "x" * 32})

    error = caught.value
    expected_message = "MLflow create_run failed: unknown_outcome (HTTP 503)"
    if expected_code is not None:
        expected_message += f" {expected_code}"
    assert str(error) == expected_message
    assert error.error_code == expected_code
    assert "secret-body" not in str(error)
    assert "mlflow:5000" not in str(error)
    assert "x" * 32 not in str(error)
    assert error.__cause__ is None


_SERVICE_EXPERIMENT = "TrackSync/service-analysis-dev"
_EXPERIMENT_FOUND: tuple[int, JsonValue] = (
    200,
    {
        "experiment": {
            "experiment_id": "3",
            "name": _SERVICE_EXPERIMENT,
            "lifecycle_stage": "active",
            "artifact_location": "mlflow-artifacts:/3",
        }
    },
)
_EXPERIMENT_MISSING: tuple[int, JsonValue] = (404, {"error_code": "RESOURCE_DOES_NOT_EXIST"})
_EXPERIMENT_RACE: tuple[int, JsonValue] = (400, {"error_code": "RESOURCE_ALREADY_EXISTS"})
_EXPERIMENT_UNCERTAIN: tuple[int, JsonValue] = (503, {"error_code": "TEMPORARILY_UNAVAILABLE"})


def _mock_transport(
    responses: Sequence[tuple[int, JsonValue] | type[httpx.RequestError]], requests: list[httpx.Request]
) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        assert len(requests) < len(responses), f"unexpected {request.method} {request.url.path}"
        outcome = responses[len(requests)]
        requests.append(request)
        if isinstance(outcome, type):
            raise outcome("timed out", request=request)
        status, body = outcome
        return httpx.Response(status, json=body)

    return httpx.MockTransport(handler)


@pytest.mark.parametrize(
    ("responses", "expected_id", "methods"),
    [
        ([_EXPERIMENT_FOUND], "3", ["GET"]),
        ([_EXPERIMENT_MISSING, (200, {"experiment_id": "7"})], "7", ["GET", "POST"]),
        ([_EXPERIMENT_MISSING, _EXPERIMENT_RACE, _EXPERIMENT_FOUND], "3", ["GET", "POST", "GET"]),
        ([_EXPERIMENT_MISSING, _EXPERIMENT_UNCERTAIN, _EXPERIMENT_FOUND], "3", ["GET", "POST", "GET"]),
        ([_EXPERIMENT_MISSING, (200, {}), _EXPERIMENT_FOUND], "3", ["GET", "POST", "GET"]),
    ],
    ids=["found", "created", "create-race", "unknown-create", "invalid-create-response"],
)
def test_experiment_is_found_or_created_once(
    responses: list[tuple[int, JsonValue]], expected_id: str, methods: list[str]
) -> None:
    requests: list[httpx.Request] = []
    with build_http_client(5.0, _mock_transport(responses, requests)) as http:
        client = MlflowRestClient("http://mlflow:5000", http)
        assert client.get_or_create_experiment(_SERVICE_EXPERIMENT) == expected_id

    assert [request.method for request in requests] == methods
    for request in requests:
        if request.method == "GET":
            assert request.url.path == "/api/2.0/mlflow/experiments/get-by-name"
            assert dict(request.url.params) == {"experiment_name": _SERVICE_EXPERIMENT}
            assert request.content == b""
        else:
            assert request.url.path == "/api/2.0/mlflow/experiments/create"
            assert json.loads(request.content) == {"name": "TrackSync/service-analysis-dev"}


@pytest.mark.parametrize(
    ("name", "responses", "operation", "kind", "status", "error_code"),
    [
        pytest.param(
            "TrackSync/recognition-validation",
            [],
            Operation.GET_EXPERIMENT,
            FailureKind.PERMANENT,
            None,
            None,
            id="foreign-name",
        ),
        pytest.param(
            "TrackSync/service-",
            [],
            Operation.GET_EXPERIMENT,
            FailureKind.PERMANENT,
            None,
            None,
            id="prefix-only",
        ),
        pytest.param(
            _SERVICE_EXPERIMENT,
            [(200, {"experiment": {"experiment_id": "3", "lifecycle_stage": "deleted"}})],
            Operation.GET_EXPERIMENT,
            FailureKind.PERMANENT,
            None,
            None,
            id="deleted",
        ),
        pytest.param(
            _SERVICE_EXPERIMENT,
            [(200, {"experiment": {"experiment_id": "3"}})],
            Operation.GET_EXPERIMENT,
            FailureKind.PERMANENT,
            200,
            None,
            id="invalid-lookup-response",
        ),
        pytest.param(
            _SERVICE_EXPERIMENT,
            [(404, {"error_code": "INVALID_PARAMETER_VALUE"})],
            Operation.GET_EXPERIMENT,
            FailureKind.PERMANENT,
            404,
            "INVALID_PARAMETER_VALUE",
            id="lookup-wrong-code",
        ),
        pytest.param(
            _SERVICE_EXPERIMENT,
            [(400, {"error_code": "RESOURCE_DOES_NOT_EXIST"})],
            Operation.GET_EXPERIMENT,
            FailureKind.PERMANENT,
            400,
            "RESOURCE_DOES_NOT_EXIST",
            id="lookup-wrong-status",
        ),
        pytest.param(
            _SERVICE_EXPERIMENT,
            [_EXPERIMENT_MISSING, (400, {"error_code": "INVALID_PARAMETER_VALUE"})],
            Operation.CREATE_EXPERIMENT,
            FailureKind.PERMANENT,
            400,
            "INVALID_PARAMETER_VALUE",
            id="create-wrong-code",
        ),
        pytest.param(
            _SERVICE_EXPERIMENT,
            [_EXPERIMENT_MISSING, (409, {"error_code": "RESOURCE_ALREADY_EXISTS"})],
            Operation.CREATE_EXPERIMENT,
            FailureKind.PERMANENT,
            409,
            "RESOURCE_ALREADY_EXISTS",
            id="create-wrong-status",
        ),
        pytest.param(
            _SERVICE_EXPERIMENT,
            [_EXPERIMENT_MISSING, _EXPERIMENT_RACE, _EXPERIMENT_MISSING],
            Operation.GET_EXPERIMENT,
            FailureKind.PERMANENT,
            404,
            "RESOURCE_DOES_NOT_EXIST",
            id="race-still-missing",
        ),
        pytest.param(
            _SERVICE_EXPERIMENT,
            [_EXPERIMENT_MISSING, _EXPERIMENT_UNCERTAIN, _EXPERIMENT_MISSING],
            Operation.CREATE_EXPERIMENT,
            FailureKind.UNKNOWN_OUTCOME,
            503,
            "TEMPORARILY_UNAVAILABLE",
            id="unknown-still-missing",
        ),
        pytest.param(
            _SERVICE_EXPERIMENT,
            [_EXPERIMENT_MISSING, _EXPERIMENT_UNCERTAIN, (429, {})],
            Operation.GET_EXPERIMENT,
            FailureKind.TRANSIENT,
            429,
            None,
            id="unknown-lookup-failed",
        ),
    ],
)
def test_deleted_or_foreign_experiment_is_rejected(
    name: str,
    responses: list[tuple[int, JsonValue]],
    operation: Operation,
    kind: FailureKind,
    status: int | None,
    error_code: str | None,
) -> None:
    requests: list[httpx.Request] = []
    with build_http_client(5.0, _mock_transport(responses, requests)) as http:
        client = MlflowRestClient("http://mlflow:5000", http)
        with pytest.raises(TrackingTransportError) as caught:
            client.get_or_create_experiment(name)

    assert caught.value.operation is operation
    assert caught.value.kind is kind
    assert caught.value.status == status
    assert caught.value.error_code == error_code
    assert [request.method for request in requests] == ["GET", "POST", "GET"][: len(responses)]


_ANALYSIS_KEY = "0" * 32
_RUN_TAGS = {"tracksync.version": "v1", "tracksync.variant": "dev"}
_RUN_START_TIME = 1766361600000


def _run_entry(run_id: str, start_time: int) -> dict[str, JsonValue]:
    return {
        "info": {
            "run_id": run_id,
            "start_time": start_time,
            "artifact_uri": f"mlflow-artifacts:/3/{run_id}/artifacts",
            "status": "RUNNING",
        },
        "data": {},
    }


def _assert_run_requests(requests: list[httpx.Request], operations: list[str]) -> None:
    assert [request.url.path for request in requests] == [
        f"/api/2.0/mlflow/runs/{operation}" for operation in operations
    ]
    for request, operation in zip(requests, operations, strict=True):
        assert request.method == "POST"
        assert not request.url.query
        if operation == "search":
            assert json.loads(request.content) == {
                "experiment_ids": ["3"],
                "filter": f"tags.\"tracksync.analysis_key\" = '{_ANALYSIS_KEY}'",
                "run_view_type": "ACTIVE_ONLY",
                "max_results": 10,
                "order_by": ["attributes.start_time ASC"],
            }
        else:
            assert json.loads(request.content) == {
                "experiment_id": "3",
                "run_name": "analysis",
                "start_time": _RUN_START_TIME,
                "tags": [
                    {"key": "tracksync.analysis_key", "value": _ANALYSIS_KEY},
                    {"key": "tracksync.version", "value": "v1"},
                    {"key": "tracksync.variant", "value": "dev"},
                ],
            }


@pytest.mark.parametrize(
    ("search_body", "expected_origin", "expected_start_time", "duplicate_count"),
    [
        ({}, "created", _RUN_START_TIME, 0),
        ({"runs": []}, "created", _RUN_START_TIME, 0),
        ({"runs": [_run_entry("r1", 100)]}, "found", 100, 0),
        ({"runs": [_run_entry("r2", 200), _run_entry("r1", 100)]}, "found", 100, 1),
        ({"runs": [_run_entry("r2", 100), _run_entry("r1", 100)]}, "found", 100, 1),
    ],
    ids=["missing-runs", "empty-runs", "one-run", "earliest-start", "tied-start"],
)
def test_run_is_reused_by_analysis_key(
    search_body: JsonValue, expected_origin: str, expected_start_time: int, duplicate_count: int
) -> None:
    responses: list[tuple[int, JsonValue]] = [(200, search_body)]
    operations = ["search"]
    if expected_origin == "created":
        responses.append((200, {"run": _run_entry("r1", _RUN_START_TIME)}))
        operations.append("create")
    requests: list[httpx.Request] = []
    with build_http_client(5.0, _mock_transport(responses, requests)) as http:
        client = MlflowRestClient("http://mlflow:5000", http)
        for run_method in (client.resolve_run, client.create_run):
            with pytest.raises(ValueError, match="^analysis key must be 32 lowercase hex characters$"):
                run_method("3", "ABC", run_name="analysis", start_time_ms=_RUN_START_TIME, tags={})
            with pytest.raises(ValueError, match=r"^tags must not override tracksync\.analysis_key$"):
                run_method(
                    "3",
                    _ANALYSIS_KEY,
                    run_name="analysis",
                    start_time_ms=_RUN_START_TIME,
                    tags={"tracksync.analysis_key": "x"},
                )
        assert requests == []
        resolved = client.resolve_run(
            "3", _ANALYSIS_KEY, run_name="analysis", start_time_ms=_RUN_START_TIME, tags=_RUN_TAGS
        )

    assert resolved.origin == expected_origin
    assert resolved.duplicate_count == duplicate_count
    assert resolved.run.model_dump() == {
        "run_id": "r1",
        "start_time": expected_start_time,
        "artifact_uri": "mlflow-artifacts:/3/r1/artifacts",
    }
    _assert_run_requests(requests, operations)


def test_batch_update_and_tag_requests_match_contract() -> None:
    requests: list[httpx.Request] = []
    responses: list[tuple[int, JsonValue]] = [(200, {}), (200, {"run_info": {"run_id": "r1"}}), (200, {})]
    batch = BatchRequest(
        params={"model": "synthetic"},
        tags={"stage": "dev"},
        metrics=[Metric(key="score", value=0.75, timestamp=1766361600000)],
    )

    with build_http_client(5.0, _mock_transport(responses, requests)) as http:
        client = MlflowRestClient("http://mlflow:5000", http)
        with pytest.raises(BatchLimitError, match=r"^tag value must be at most 250 characters: stage$"):
            client.set_tag("r1", "stage", "x" * 251)
        assert requests == []

        assert client.log_batch("r1", batch) is None
        assert client.update_run("r1", RunStatus.FINISHED, 1766361600000) is None
        assert client.set_tag("r1", "stage", "dev") is None

    assert set(RunStatus) == {"RUNNING", "FINISHED", "FAILED", "KILLED"}
    assert [request.method for request in requests] == ["POST", "POST", "POST"]
    assert [request.url.path for request in requests] == [
        "/api/2.0/mlflow/runs/log-batch",
        "/api/2.0/mlflow/runs/update",
        "/api/2.0/mlflow/runs/set-tag",
    ]
    assert [json.loads(request.content) for request in requests] == [
        {
            "run_id": "r1",
            "params": [{"key": "model", "value": "synthetic"}],
            "tags": [{"key": "stage", "value": "dev"}],
            "metrics": [{"key": "score", "value": 0.75, "timestamp": 1766361600000, "step": 0}],
        },
        {"run_id": "r1", "status": "FINISHED", "end_time": 1766361600000},
        {"run_id": "r1", "key": "stage", "value": "dev"},
    ]


@pytest.mark.parametrize(
    ("operation", "send"),
    [
        (
            Operation.LOG_BATCH,
            lambda client: client.log_batch("r1", BatchRequest(params={}, tags={}, metrics=[])),
        ),
        (Operation.UPDATE_RUN, lambda client: client.update_run("r1", RunStatus.FAILED, 1766361600000)),
        (Operation.SET_TAG, lambda client: client.set_tag("r1", "stage", "dev")),
    ],
)
def test_batch_update_and_tag_requests_classify_503_as_transient(
    operation: Operation, send: Callable[[MlflowRestClient], None]
) -> None:
    requests: list[httpx.Request] = []
    with build_http_client(5.0, _mock_transport([(503, {})], requests)) as http:
        client = MlflowRestClient("http://mlflow:5000", http)
        with pytest.raises(TrackingTransportError) as caught:
            send(client)

    error = caught.value
    assert (error.operation, error.kind, error.status) == (operation, FailureKind.TRANSIENT, 503)
    assert len(requests) == 1


@pytest.mark.parametrize(
    ("create_outcome", "second_search", "expected"),
    [
        pytest.param(httpx.ReadTimeout, (200, {"runs": [_run_entry("r1", 100)]}), 0, id="timeout-found"),
        pytest.param(
            (503, {"error_code": "TEMPORARILY_UNAVAILABLE"}),
            (200, {"runs": [_run_entry("r2", 100), _run_entry("r1", 100)]}),
            1,
            id="http-503-found",
        ),
        pytest.param(
            httpx.ReadTimeout,
            (200, {"runs": []}),
            (Operation.CREATE_RUN, FailureKind.UNKNOWN_OUTCOME, None, None),
            id="timeout-missing",
        ),
        pytest.param(
            (503, {"error_code": "TEMPORARILY_UNAVAILABLE"}),
            (200, {}),
            (Operation.CREATE_RUN, FailureKind.UNKNOWN_OUTCOME, 503, "TEMPORARILY_UNAVAILABLE"),
            id="http-503-missing",
        ),
        pytest.param(
            (200, {"run": {"info": {"run_id": "incomplete"}}}),
            (200, {"runs": [_run_entry("r1", 100)]}),
            0,
            id="invalid-create-response",
        ),
        pytest.param(
            httpx.ReadTimeout,
            (503, {"error_code": "TEMPORARILY_UNAVAILABLE"}),
            (Operation.SEARCH_RUNS, FailureKind.TRANSIENT, 503, "TEMPORARILY_UNAVAILABLE"),
            id="second-search-fails",
        ),
        pytest.param(
            (429, {}),
            None,
            (Operation.CREATE_RUN, FailureKind.TRANSIENT, 429, None),
            id="http-429",
        ),
        pytest.param(
            (400, {"error_code": "INVALID_PARAMETER_VALUE"}),
            None,
            (Operation.CREATE_RUN, FailureKind.PERMANENT, 400, "INVALID_PARAMETER_VALUE"),
            id="http-400",
        ),
    ],
)
def test_unknown_create_outcome_is_resolved_by_search(
    create_outcome: tuple[int, JsonValue] | type[httpx.RequestError],
    second_search: tuple[int, JsonValue] | None,
    expected: int | tuple[Operation, FailureKind, int | None, str | None],
) -> None:
    responses: list[tuple[int, JsonValue] | type[httpx.RequestError]] = [(200, {}), create_outcome]
    operations = ["search", "create"]
    if second_search is not None:
        responses.append(second_search)
        operations.append("search")
    requests: list[httpx.Request] = []
    with build_http_client(5.0, _mock_transport(responses, requests)) as http:
        client = MlflowRestClient("http://mlflow:5000", http)
        if isinstance(expected, int):
            resolved = client.resolve_run(
                "3", _ANALYSIS_KEY, run_name="analysis", start_time_ms=_RUN_START_TIME, tags=_RUN_TAGS
            )
            assert resolved.origin == "found_after_unknown"
            assert resolved.run.run_id == "r1"
            assert resolved.duplicate_count == expected
        else:
            with pytest.raises(TrackingTransportError) as caught:
                client.resolve_run(
                    "3", _ANALYSIS_KEY, run_name="analysis", start_time_ms=_RUN_START_TIME, tags=_RUN_TAGS
                )
            error = caught.value
            assert (error.operation, error.kind, error.status, error.error_code) == expected

    _assert_run_requests(requests, operations)
