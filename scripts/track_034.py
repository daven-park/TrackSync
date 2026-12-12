"""Archive the 033 development comparison with explicit, incomplete historical provenance."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from pydantic import JsonValue
from spike_033 import Measurement, QueryResult, Results, Videos

from setlister.pipeline.experiment_tracking import (
    DatasetRole,
    EvaluationProtocol,
    EvaluationSplit,
    InputSnapshot,
    QueryOutcome,
    ReviewStatus,
    service_metrics,
    snapshot_input,
    validate_protocol,
)
from setlister.pipeline.recognition_eval import AnswerKind, load_answers

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "spike-033"
SOURCE_REVISION = "285339c"
EXPERIMENT = "TrackSync/recognition-validation"
MODEL_KEYS = {"chroma@0": "chroma_0", "discogs-vinet": "discogs_vinet", "cqtnet": "cqtnet", "clews": "clews"}
GAPS = [
    "original_catalog_build_api_responses_missing",
    "downloaded_and_decoded_audio_hashes_missing",
    "independent_listening_review_missing",
    "execution_time_adapter_hash_missing",
]


class IdentifiedQuery(QueryResult):
    query_index: int
    video_id: str
    label_snapshot_sha256: str
    dataset_role: DatasetRole


def git(*arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments], cwd=ROOT, check=True, capture_output=True, text=True, encoding="utf-8"
    ).stdout.strip()


def write_json(path: Path, value: JsonValue) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def import_033(storage: Path) -> None:
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    import mlflow
    from mlflow.tracking import MlflowClient

    storage = storage.resolve()
    for name in ("mlflow", "snapshots", "staging", "receipts"):
        (storage / name).mkdir(parents=True, exist_ok=True)
    tracking_uri = "sqlite:///" + (storage / "mlflow" / "metadata.db").as_posix()
    artifact_root = (storage / "mlflow" / "artifacts").as_uri()
    mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient(tracking_uri=tracking_uri)
    experiment = client.get_experiment_by_name(EXPERIMENT)
    experiment_id = (
        experiment.experiment_id
        if experiment is not None
        else client.create_experiment(EXPERIMENT, artifact_location=artifact_root)
    )
    result = Results.model_validate_json((DATA / "results.json").read_text(encoding="utf-8"))
    if not result.decisionReady or len(result.runs) != 1:
        raise ValueError("the legacy importer expects the complete single-setting 033 comparison")
    run = result.runs[0]
    measurements: dict[str, Measurement] = {}
    for name, value in run.models.items():
        if not isinstance(value, Measurement):
            raise ValueError(f"legacy model result is incomplete: {name}")
        measurements[name] = value
    answers = load_answers(ROOT / "data" / "spike-017" / "answers.csv")
    video_names = {
        video.videoId: video.id
        for video in Videos.model_validate_json(
            (ROOT / "data" / "spike-017" / "manifest.json").read_text(encoding="utf-8")
        ).videos
    }
    wanted = [(index, answer) for index, answer in enumerate(answers) if answer.kind != AnswerKind.SKIP]
    snapshots: dict[str, InputSnapshot] = {}
    source_roots: dict[str, str] = {}

    def collect(role: str, source: Path, root: Path = ROOT) -> InputSnapshot:
        value = snapshot_input(root, source, storage / "snapshots", role=role)
        snapshots[role] = value
        source_roots[role] = str(root.resolve())
        return value

    inputs = {
        "catalog": ROOT / "data" / "catalog.csv",
        "catalog_metadata": ROOT / "data" / "catalog.meta.json",
        "answers": ROOT / "data" / "spike-017" / "answers.csv",
        "video_manifest": ROOT / "data" / "spike-017" / "manifest.json",
        "original_results": DATA / "results.json",
        "source_spec": ROOT / "specs" / "033-embedding-bakeoff" / "spec.md",
        "source_contract": ROOT / "specs" / "033-embedding-bakeoff" / "contract.md",
        "tracking_contract": ROOT / "specs" / "034-experiment-provenance" / "contract.md",
    }
    for role, source in inputs.items():
        collect(role, source)
    for source in sorted((ROOT / "specs" / "034-experiment-provenance" / "audit").iterdir()):
        collect("audit_" + source.stem, source)
    cache_root = (DATA / "cache").resolve()
    collect("preview_urls_available_at_import", cache_root / "previews.json", cache_root)
    vector_root = (DATA / "vectors").resolve()
    for name in measurements:
        collect("cache_state_" + MODEL_KEYS[name], vector_root / name / run.label / "state.json", vector_root)
    if (
        snapshots["catalog"].sha256 != result.catalog.sha256
        or snapshots["answers"].sha256 != result.answers.sha256
    ):
        raise ValueError("current inputs differ from the recorded 033 hashes")
    label_hash = snapshots["answers"].sha256
    per_query: dict[str, list[IdentifiedQuery]] = {}
    metrics: dict[str, float] = {}
    for name, measurement in measurements.items():
        rows = result.perQuery[f"{run.label}/{name}"]
        identified: list[IdentifiedQuery] = []
        outcomes: list[QueryOutcome] = []
        for (index, answer), row in zip(wanted, rows, strict=True):
            if (
                row.chapter != answer.chapter
                or row.answer != (answer.song_id or answer.kind.value)
                or row.video != video_names[answer.video_id]
            ):
                raise ValueError(f"query/answer order mismatch: {name}, row {index}")
            identified.append(
                IdentifiedQuery(
                    **row.model_dump(),
                    query_index=index,
                    video_id=answer.video_id,
                    label_snapshot_sha256=label_hash,
                    dataset_role=DatasetRole.DEVELOPMENT,
                )
            )
            threshold = measurement.rejection.threshold
            outcomes.append(
                QueryOutcome(
                    expected_song_id=answer.song_id,
                    predicted_song_id=row.top1,
                    accepted=threshold is not None and row.score >= threshold,
                )
            )
        per_query[name] = identified
        values = {
            **{"rank_" + key: value for key, value in measurement.rank.model_dump().items()},
            **{"r7_" + key: value for key, value in measurement.rejection.model_dump().items()},
            **{"actual_" + key: value for key, value in service_metrics(outcomes).model_dump().items()},
            "seconds_per_query_minute": measurement.secondsPerQueryMinute,
            "index_seconds": measurement.indexSeconds,
        }
        for key, value in values.items():
            if value is not None:
                metrics[f"development.{MODEL_KEYS[name]}.{key}"] = float(value)

    collected_at = datetime.now(UTC).isoformat()
    revision, dirty = git("rev-parse", "HEAD"), bool(git("status", "--porcelain=v1"))
    with tempfile.TemporaryDirectory(dir=storage / "staging") as temp:
        stage = Path(temp)
        frozen_config: dict[str, JsonValue] = {
            "catalog_sha256": snapshots["catalog"].sha256,
            "label_snapshot_sha256": label_hash,
            "models": {
                name: {
                    "provenance": measurement.provenance,
                    "chunk": measurement.chunk.model_dump(mode="json"),
                    "device": measurement.device,
                    "threshold": measurement.rejection.threshold,
                    "distance": "L2 cosine maximum chunk pair; not official CLEWS raw Euclidean",
                }
                for name, measurement in measurements.items()
            },
        }
        write_json(stage / "frozen-config.json", frozen_config)
        configuration = collect("frozen_evaluation_config", stage / "frozen-config.json", stage)
        protocol = EvaluationProtocol(
            name="033-legacy-development",
            version=1,
            hypothesis="Archive the historical development comparison; do not claim service validation",
            distance="l2_cosine_max_chunk_pair",
            window=run.window,
            hop=run.hop,
            unit="whole_answer_chapter",
            evaluation_config_sha256=configuration.sha256,
            calibration_reference="033/R7/development; no independent calibration split",
            splits=[
                EvaluationSplit(
                    role=DatasetRole.DEVELOPMENT,
                    video_ids=sorted({answer.video_id for _, answer in wanted}),
                    review_status=ReviewStatus.UNREVIEWED,
                    label_snapshot_sha256=label_hash,
                )
            ],
        )
        protocol_digest = validate_protocol(protocol)
        write_json(stage / "protocol.json", protocol.model_dump(mode="json"))
        collect("protocol", stage / "protocol.json", stage)
        source = stage / "source-spike-033.py.txt"
        source.write_text(git("show", SOURCE_REVISION + ":scripts/spike_033.py") + "\n", encoding="utf-8")
        collect("recorded_source_code", source, stage)
        recorder = stage / "collector-track-034.py.txt"
        recorder.write_bytes(Path(__file__).read_bytes())
        collect("collector_source_code", recorder, stage)
        identified_json = {
            name: [row.model_dump(mode="json") for row in rows] for name, rows in per_query.items()
        }
        write_json(stage / "identified-queries.json", identified_json)
        collect("identified_queries", stage / "identified-queries.json", stage)
        manifest: dict[str, JsonValue] = {
            "schema_version": 1,
            "run_kind": "legacy_import",
            "collected_at": collected_at,
            "historical_results_measured_at": result.measuredAt,
            "source_revision": SOURCE_REVISION,
            "source_revision_meaning": (
                "recorded result/source commit; execution-time adapter hash was not recorded"
            ),
            "collector_revision": revision,
            "collector_dirty": dirty,
            "protocol_digest": protocol_digest,
            "provenance_complete": False,
            "tracking_settings": {"telemetry_disabled": True, "autologging": False, "storage": "local"},
            "missing_evidence": GAPS,
            "source_roots": source_roots,
            "snapshots": {role: snapshot.model_dump(mode="json") for role, snapshot in snapshots.items()},
            "collector_packages": sorted(
                {
                    f"{package.metadata['Name']}=={package.version}"
                    for package in importlib.metadata.distributions()
                }
            ),
            "historical_model_packages": {name: value.extraPackages for name, value in measurements.items()},
            "limitations": [
                "Same development queries selected the model and thresholds",
                "Whole answer chapters, not real SEG candidates",
                "Unreviewed chapter labels, not independently verified gold",
                "R7 fill is positive retention, not recognition accuracy",
                "CLEWS output geometry differs from its official raw Euclidean evaluation",
            ],
        }
        with mlflow.start_run(
            experiment_id=experiment_id,
            run_name="033-legacy-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ"),
            tags={
                "run_kind": "legacy_import",
                "dataset_role": "development",
                "provenance_complete": "false",
                "source_revision": SOURCE_REVISION,
                "source_spec": "033",
                "collector_revision": revision,
                "collector_dirty": str(dirty).lower(),
            },
        ) as active:
            run_id = active.info.run_id
            mlflow.log_params(
                {
                    "protocol_digest": protocol_digest,
                    "catalog_sha256": snapshots["catalog"].sha256,
                    "answers_sha256": label_hash,
                    "configuration_sha256": configuration.sha256,
                    "historical_measured_at": result.measuredAt,
                    "original_run_label": run.label,
                    "catalog_count": result.catalog.count,
                    "song_queries": result.answers.song,
                    "none_queries": result.answers.none,
                    "skip_queries": result.answers.skip,
                    "missing_evidence": ",".join(GAPS),
                    "storage_root": str(storage),
                }
            )
            mlflow.log_metrics(metrics)
            mlflow.log_dict(manifest, "manifest.json")
            for snapshot in snapshots.values():
                mlflow.log_artifact(
                    str(storage / "snapshots" / snapshot.path), artifact_path="inputs/" + snapshot.sha256
                )
            for role in ("catalog", "answers"):
                snapshot = snapshots[role]
                path = storage / "snapshots" / snapshot.path
                dataset = mlflow.data.from_pandas(
                    pd.read_csv(path), source=path.as_uri(), name="033-" + role, digest=snapshot.sha256[:32]
                )
                mlflow.log_input(dataset, context="development")
        stored_run = client.get_run(run_id)
        if stored_run.info.status != "FINISHED" or stored_run.data.tags["provenance_complete"] != "false":
            raise ValueError("MLflow did not persist the expected legacy run status/tags")
        download_root = Path(client.download_artifacts(run_id, "inputs", dst_path=str(stage)))
        for snapshot in snapshots.values():
            content = (download_root / snapshot.path).read_bytes()
            if len(content) != snapshot.size or hashlib.sha256(content).hexdigest() != snapshot.sha256:
                raise ValueError(f"downloaded MLflow artifact failed integrity check: {snapshot.source}")
        receipt: dict[str, JsonValue] = {
            "run_id": run_id,
            "tracking_uri": tracking_uri,
            "artifact_uri": stored_run.info.artifact_uri,
            "protocol_digest": protocol_digest,
            "collected_at": collected_at,
            "source_revision": SOURCE_REVISION,
            "provenance_complete": False,
            "verified_snapshots": len(snapshots),
            "metrics": stored_run.data.metrics,
        }
        write_json(storage / "receipts" / f"{run_id}.json", receipt)
    print(f"MLflow run: {run_id}", flush=True)
    print(f"Tracking URI: {tracking_uri}", flush=True)
    print(
        f"Verified {len(snapshots)} downloaded snapshots; legacy development, incomplete provenance",
        flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--import-033", action="store_true", required=True)
    parser.add_argument("--storage", type=Path, required=True)
    arguments = parser.parse_args()
    import_033(arguments.storage)


if __name__ == "__main__":
    main()
