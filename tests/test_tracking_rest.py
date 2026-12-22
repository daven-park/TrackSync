import json

import httpx
import pytest
from pydantic import BaseModel, ConfigDict, JsonValue

from setlister.tracking.rest import (
    FailureKind,
    MlflowRestClient,
    Operation,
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
