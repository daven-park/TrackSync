from collections.abc import Callable

import httpx

from setlister.tracking.rest import MlflowRestClient, MlflowRun, build_http_client

BASE_URI = "http://mlflow:5000"
RUN_ID = "0123456789abcdef" * 2


def proxy_run(run_id: str = RUN_ID, artifact_uri: str | None = None) -> MlflowRun:
    return MlflowRun(
        run_id=run_id, start_time=1, artifact_uri=artifact_uri or f"mlflow-artifacts:/1/{run_id}/artifacts"
    )


def recording_client(
    handler: Callable[[httpx.Request], httpx.Response],
) -> tuple[MlflowRestClient, httpx.Client]:
    http = build_http_client(5.0, transport=httpx.MockTransport(handler))
    return MlflowRestClient(BASE_URI, http), http
