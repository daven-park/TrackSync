import httpx
import pytest
from tracking_upload_fixtures import BASE_URI, RUN_ID, proxy_run, recording_client

from setlister.tracking import rest
from setlister.tracking.artifacts import ARTIFACT_FILES
from setlister.tracking.rest import FailureKind, MlflowRun, Operation, TrackingTransportError

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("path", [path for path, _ in ARTIFACT_FILES])
def test_upload_puts_bytes_to_the_trusted_proxy_path(path: str) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200)

    client, http = recording_client(handler)
    with http:
        assert client.upload_artifact(proxy_run(), path, b"x\n") is None
    (request,) = requests
    assert request.method == "PUT"
    assert (
        str(request.url)
        == f"http://mlflow:5000/api/2.0/mlflow-artifacts/artifacts/1/{RUN_ID}/artifacts/{path}"
    )
    assert request.url.query == b""
    assert request.content == b"x\n"
    assert request.headers["content-type"] == "application/octet-stream"
    assert rest.artifact_proxy_path(proxy_run(), "summary.json") == f"1/{RUN_ID}/artifacts/summary.json"
    experiment = "1234567890123456789"
    run = proxy_run(artifact_uri=f"mlflow-artifacts:/{experiment}/{RUN_ID}/artifacts")
    assert rest.artifact_proxy_path(run, path) == f"{experiment}/{RUN_ID}/artifacts/{path}"


@pytest.mark.parametrize(
    ("run", "path"),
    [
        *((proxy_run(rid), "summary.json") for rid in ("r1", RUN_ID.upper(), RUN_ID[:-1])),
        *(
            (proxy_run(artifact_uri=uri), "summary.json")
            for uri in (
                f"s3://bucket/1/{RUN_ID}/artifacts",
                f"file:///tmp/1/{RUN_ID}/artifacts",
                f"mlflow-artifacts://evil:5000/1/{RUN_ID}/artifacts",
                f"mlflow-artifacts:/1/{RUN_ID}/artifacts/",
                f"mlflow-artifacts:/1/{RUN_ID}/artifacts/x",
                f"mlflow-artifacts:/abc/{RUN_ID}/artifacts",
                f"mlflow-artifacts:/12345678901234567890/{RUN_ID}/artifacts",
                f"mlflow-artifacts:/1/{'f' * 32}/artifacts",
                f"mlflow-artifacts:/1/{RUN_ID}/artifacts?x=1",
                f"mlflow-artifacts:/1/../{RUN_ID}/artifacts",
            )
        ),
        *(
            (proxy_run(), path)
            for path in (
                "",
                "../summary.json",
                "plots/../summary.json",
                "/summary.json",
                "plots//waveform.svg",
                "summary%2ejson",
                "summary.json?x=1",
                "summary.json#x",
                "plots\\waveform.svg",
                "Summary.json",
                "summary.txt",
                "summary",
            )
        ),
    ],
)
def test_untrusted_upload_destinations_are_refused_without_a_request(run: MlflowRun, path: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        pytest.fail("unexpected upload request")

    client, http = recording_client(handler)
    with http, pytest.raises(TrackingTransportError) as caught:
        client.upload_artifact(run, path, b"x\n")
    error = caught.value
    assert error.operation == Operation.UPLOAD_ARTIFACT
    assert error.kind == FailureKind.PERMANENT
    assert error.status is None
    assert error.error_code is None
    assert str(error) == "MLflow upload_artifact failed: permanent"
    for value in (RUN_ID, "mlflow-artifacts", "evil", path):
        if value:
            assert value not in str(error)


@pytest.mark.parametrize(
    ("outcome", "kind"),
    [
        (httpx.Response(200), None),
        (httpx.Response(201, json={"x": 1}), None),
        (httpx.Response(204), None),
        (httpx.Response(200, content=b"not json"), None),
        *(
            (exc, FailureKind.TRANSIENT)
            for exc in (
                httpx.ConnectError,
                httpx.ConnectTimeout,
                httpx.PoolTimeout,
                httpx.ReadTimeout,
                httpx.WriteTimeout,
                httpx.ReadError,
                httpx.WriteError,
                httpx.RemoteProtocolError,
            )
        ),
        *((httpx.Response(status), FailureKind.TRANSIENT) for status in (408, 429, 500)),
        (
            httpx.Response(503, json={"error_code": "TEMPORARILY_UNAVAILABLE", "message": "http://x a@b.c"}),
            FailureKind.TRANSIENT,
        ),
        (httpx.Response(301, headers={"Location": "/redirect"}), FailureKind.PERMANENT),
        (httpx.Response(400, json={"error_code": "bad-code"}), FailureKind.PERMANENT),
        *((httpx.Response(status), FailureKind.PERMANENT) for status in (403, 404, 413)),
    ],
)
def test_upload_results_are_classified_as_idempotent(
    outcome: httpx.Response | type[httpx.HTTPError], kind: FailureKind | None
) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if isinstance(outcome, httpx.Response):
            return outcome
        raise outcome(str(request.url))

    client, http = recording_client(handler)
    path = "summary.json"
    with http:
        if kind is None:
            client.upload_artifact(proxy_run(), path, b"x\n")
        else:
            with pytest.raises(TrackingTransportError) as caught:
                client.upload_artifact(proxy_run(), path, b"x\n")
            error = caught.value
            assert error.operation == Operation.UPLOAD_ARTIFACT
            assert error.kind == kind
            assert error.status == (outcome.status_code if isinstance(outcome, httpx.Response) else None)
            if error.status is None:
                assert error.__cause__ is None
                assert error.__suppress_context__
            if error.status == 503:
                assert (
                    str(error)
                    == "MLflow upload_artifact failed: transient (HTTP 503) TEMPORARILY_UNAVAILABLE"
                )
            else:
                assert error.error_code is None
            for value in ("http://x", "a@b.c", BASE_URI, RUN_ID, path):
                assert value not in str(error)
    assert len(requests) == 1
