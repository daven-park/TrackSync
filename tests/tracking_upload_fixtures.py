import threading
from collections.abc import Callable
from pathlib import Path

import httpx
from pydantic import BaseModel
from sqlalchemy import Engine
from tracking_spool_fixtures import opening_and_terminal, outbox_at

from setlister.tracking.artifacts import ArtifactFacts, build_artifact_bundle
from setlister.tracking.outbox import TrackingOutbox
from setlister.tracking.rest import MlflowRestClient, MlflowRun, build_http_client
from setlister.tracking.spool import encode_artifact_facts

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


EXPERIMENT = "TrackSync/service-analysis-dev"
OWNER = "a" * 32
OTHER_OWNER = "b" * 32


class FakeClock:
    def __init__(self) -> None:
        self.now = 2_000_000_000_000

    def ms(self) -> int:
        return self.now


class _Body(BaseModel):
    filter: str = ""
    tags: list[dict[str, str]] = []
    start_time: int = 0
    key: str = ""
    value: str = ""


class ArtifactMlflow:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._created = False
        self._runs: list[tuple[str, MlflowRun]] = []
        self.requests: list[httpx.Request] = []
        self.labels: list[str] = []
        self.store: dict[str, bytes] = {}
        self.fail_next: dict[str, list[Callable[[httpx.Request], httpx.Response]]] = {}
        self.on_put: Callable[[str], None] | None = None
        self.artifact_uri: str | None = None
        self.completed = threading.Event()

    def handler(self, request: httpx.Request) -> httpx.Response:
        with self._lock:
            url = request.url.path
            if request.method == "PUT":
                prefix, rid, folder, path = url.removeprefix("/api/2.0/mlflow-artifacts/artifacts/").split(
                    "/", 3
                )
                assert (
                    prefix == "1"
                    and folder == "artifacts"
                    and any(run.run_id == rid for _, run in self._runs)
                )
                label = f"PUT {path}"
            else:
                label = url.split("/mlflow/")[1]
            self.requests.append(request)
            self.labels.append(label)
            if queue := self.fail_next.get(label):
                return queue.pop(0)(request)
            if label.startswith("PUT "):
                path = label[4:]
                if self.on_put:
                    self.on_put(path)
                self.store[path] = request.content
                return httpx.Response(200)
            if label == "experiments/get-by-name":
                if not self._created:
                    return httpx.Response(404, json={"error_code": "RESOURCE_DOES_NOT_EXIST"})
                return httpx.Response(
                    200,
                    json={
                        "experiment": {"experiment_id": "1", "name": EXPERIMENT, "lifecycle_stage": "active"}
                    },
                )
            if label == "experiments/create":
                self._created = True
                return httpx.Response(200, json={"experiment_id": "1"})
            if label == "runs/search":
                key = _Body.model_validate_json(request.content).filter.split("'")[1]
                return httpx.Response(
                    200, json={"runs": [{"info": run.model_dump()} for k, run in self._runs if k == key]}
                )
            if label == "runs/create":
                body = _Body.model_validate_json(request.content)
                key = next(t["value"] for t in body.tags if t["key"] == "tracksync.analysis_key")
                rid = f"{len(self._runs) + 1:032x}"
                uri = (
                    self.artifact_uri
                    if self.artifact_uri is not None
                    else f"mlflow-artifacts:/1/{rid}/artifacts"
                )
                run = MlflowRun(run_id=rid, start_time=body.start_time, artifact_uri=uri)
                self._runs.append((key, run))
                return httpx.Response(200, json={"run": {"info": run.model_dump()}})
            assert label in ("runs/log-batch", "runs/update", "runs/set-tag")
            if label == "runs/set-tag":
                body = _Body.model_validate_json(request.content)
                if body.key == "tracksync.finalized" and body.value == "true":
                    self.completed.set()
            return httpx.Response(200, json={})


def spooled_outbox(path: Path, facts: ArtifactFacts, *, spool: bool = True) -> tuple[Engine, TrackingOutbox]:
    engine, outbox = outbox_at(path)
    try:
        opening, terminal = opening_and_terminal(facts)
        data = encode_artifact_facts(facts, opening=opening, terminal=terminal) if spool else None
        outbox.add_terminal(opening, terminal, now_ms=terminal.end_time_ms, artifact_spool=data)
        return engine, outbox
    except Exception:
        engine.dispose()
        raise


def bundle_files(facts: ArtifactFacts) -> dict[str, bytes]:
    return {file.path: file.data for file in build_artifact_bundle(facts).files}
