"""Connect native MLflow datasets and live, offline retrieval evaluations (035)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
from pydantic import BaseModel, ConfigDict, JsonValue
from spike_033 import Measurement, Results, RunState

from setlister.pipeline.recognition_eval import AnswerKind, load_answers, song_scores
from setlister.pipeline.recognition_observability import RankedCandidate, RetrievalPrediction

ROOT = Path(__file__).resolve().parent.parent
EXPERIMENT = "TrackSync/recognition-validation"
URI = "http://127.0.0.1:5050"
MODELS = ("chroma@0", "discogs-vinet", "cqtnet", "clews")


def git(*arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments], cwd=ROOT, check=True, capture_output=True, text=True, encoding="utf-8"
    ).stdout.strip()


def run_tags(model: str, stage: str) -> dict[str, str]:
    return {
        "run_kind": "cached_vector_replay",
        "dataset_role": "development",
        "model": model,
        "model_inference_executed": "false",
        "audio_decode_executed": "false",
        "seg_executed": "false",
        "source_spec": "033",
        "collector_spec": "035",
        "provenance_complete": "false",
        "stage": stage,
        "collector_revision": git("rev-parse", "HEAD"),
        "collector_dirty": str(bool(git("status", "--porcelain"))).lower(),
    }


class CandidateVideo(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    video_id: str
    snapshot: str
    sha256: str
    proposed_role: str
    review_status: str
    chapter_count: int


class CandidateManifest(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    score_accessed: bool
    source_audio_downloaded: bool
    videos: list[CandidateVideo]


class Chapter(BaseModel):
    start_time: float
    end_time: float
    title: str


class PublicVideo(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    id: str
    chapters: list[Chapter]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: JsonValue) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def register_datasets(work: Path, experiment_id: str) -> None:
    from mlflow.exceptions import MlflowException
    from mlflow.genai.datasets import create_dataset, get_dataset

    receipt_path = work / "datasets.json"
    if receipt_path.exists():
        raise ValueError("dataset receipt already exists; use the saved dataset IDs")
    answers_path = ROOT / "data" / "spike-017" / "answers.csv"
    label_sha = digest(answers_path)
    development: list[dict[str, JsonValue]] = []
    for index, answer in enumerate(load_answers(answers_path)):
        if answer.kind == AnswerKind.SKIP:
            continue
        development.append(
            {
                "inputs": {"query_index": index},
                "expectations": {"expected_song_id": answer.song_id},
                "tags": {
                    "video_id": answer.video_id,
                    "chapter": answer.chapter,
                    "label_snapshot_sha256": label_sha,
                    "dataset_role": "development",
                    "independent_review": "unverified_legacy_labels",
                },
                "source": {"source_type": "CODE", "source_data": {"origin": "033_csv_import"}},
            }
        )
    candidate_dir = ROOT / "docs" / "experiments" / "candidates"
    manifest = CandidateManifest.model_validate_json(
        (candidate_dir / "manifest.json").read_text(encoding="utf-8")
    )
    assert not manifest.score_accessed and not manifest.source_audio_downloaded
    draft: list[dict[str, JsonValue]] = []
    for video in manifest.videos:
        path = candidate_dir / video.snapshot
        assert path.resolve().parent == candidate_dir.resolve()
        assert video.review_status == "unreviewed" and digest(path) == video.sha256
        metadata = PublicVideo.model_validate_json(path.read_text(encoding="utf-8"))
        assert metadata.id == video.video_id and len(metadata.chapters) == video.chapter_count
        for index, chapter in enumerate(metadata.chapters):
            draft.append(
                {
                    "inputs": {
                        "video_id": video.video_id,
                        "chapter_index": index,
                        "start": chapter.start_time,
                        "end": chapter.end_time,
                    },
                    "tags": {
                        "chapter": chapter.title,
                        "review_status": "unreviewed",
                        "eligible_for_final_test": "false",
                        "proposed_role": video.proposed_role,
                        "source_snapshot_sha256": video.sha256,
                        "review_url": f"https://www.youtube.com/watch?v={video.video_id}&t={int(chapter.start_time)}s",
                    },
                }
            )
    assert len(development) == 52 and len(draft) == 62
    receipts: dict[str, JsonValue] = {}
    for role, records in (("development", development), ("draft_unreviewed", draft)):
        snapshot = work / f"{role}-records.json"
        write_json(snapshot, records)
        sha = digest(snapshot)
        name = f"tracksync_035_{role}_{sha[:12]}"
        try:
            dataset = get_dataset(name=name)
        except MlflowException as error:
            if error.error_code != "RESOURCE_DOES_NOT_EXIST":
                raise
            dataset = create_dataset(
                name=name,
                experiment_id=experiment_id,
                tags={
                    "dataset_role": role,
                    "records_sha256": sha,
                    "collector_spec": "035",
                    "eligible_for_final_test": "false",
                },
            )
            dataset.merge_records(records)
        saved = get_dataset(dataset_id=dataset.dataset_id)
        assert saved.tags["records_sha256"] == sha
        frame = saved.to_df()
        assert len(frame) == len(records)
        assert saved.digest == dataset.digest
        if role == "draft_unreviewed":
            assert all(not value for value in frame["expectations"])
        else:
            expected = {row["inputs"]["query_index"]: row["expectations"] for row in records}
            assert {row.inputs["query_index"]: row.expectations for row in frame.itertuples()} == expected
        receipts[role] = {
            "dataset_id": dataset.dataset_id,
            "native_digest": saved.digest,
            "records_sha256": sha,
            "records": len(records),
        }
        write_json(receipt_path, receipts)
        print(json.dumps({"role": role, **receipts[role]}, ensure_ascii=False))


def make_predictor(model: str, stage: str) -> Callable[[int], dict[str, JsonValue]]:
    import mlflow

    assert model in MODELS
    cache = ROOT / "data" / "spike-033" / "vectors" / model / "w20h10"
    result = Results.model_validate_json(
        (ROOT / "data" / "spike-033" / "results.json").read_text(encoding="utf-8")
    )
    measurement = result.runs[0].models[model]
    assert isinstance(measurement, Measurement) and measurement.rejection.threshold is not None
    threshold = measurement.rejection.threshold
    tags = run_tags(model, stage)

    @mlflow.trace(name=f"cached_vector_retrieval:{model}", span_type="CHAIN")
    def predict(query_index: int) -> dict[str, JsonValue]:
        mlflow.update_current_trace(
            tags=tags,
            request_preview=f"{model} / development query {query_index} / cached vectors",
        )
        with mlflow.start_span("load_cached_vectors", span_type="TOOL") as span:
            span.set_inputs({"model": model, "query_index": query_index, "cache": str(cache)})
            state = RunState.model_validate_json((cache / "state.json").read_text(encoding="utf-8"))
            assert state.answers_sha256 == result.answers.sha256
            assert state.catalog_sha256 == result.catalog.sha256
            with np.load(cache / "refs.npz", allow_pickle=False) as reference_file:
                references = reference_file["vectors"]
                ids = reference_file["ids"].tolist()
            with np.load(cache / "queries.npz", allow_pickle=False) as query_file:
                query = query_file["vectors"][query_file["chapter_index"] == query_index]
            if not len(query):
                raise ValueError(f"no cached vectors for query {query_index}")
            span.set_outputs(
                {
                    "query_shape": list(query.shape),
                    "reference_shape": list(references.shape),
                    "refs_sha256": digest(cache / "refs.npz"),
                    "queries_sha256": digest(cache / "queries.npz"),
                }
            )
        with mlflow.start_span("rank_songs_by_max_cosine", span_type="RETRIEVER") as span:
            span.set_inputs({"query_windows": len(query), "reference_windows": len(references)})
            candidates = [
                RankedCandidate(song_id=song_id, score=score)
                for song_id, score in song_scores(query, references, ids)[:5]
            ]
            span.set_outputs([candidate.model_dump(mode="json") for candidate in candidates])
        with mlflow.start_span("apply_frozen_threshold", span_type="TASK") as span:
            span.set_inputs({"score": candidates[0].score, "threshold": threshold})
            prediction = RetrievalPrediction(candidates=candidates, accepted=candidates[0].score >= threshold)
            span.set_outputs({"accepted": prediction.accepted})
        return prediction.model_dump(mode="json")

    return predict


def smoke(work: Path, experiment_id: str) -> None:
    import mlflow

    path = work / "smoke.json"
    if path.exists():
        raise ValueError("smoke request already saved; verify its trace ID instead of repeating it")
    with mlflow.start_run(run_name="035-tracing-smoke-clews", tags=run_tags("clews", "smoke")) as run:
        predictor = make_predictor("clews", "smoke")
        started = time.time_ns() // 1_000_000
        outputs = predictor(query_index=0)
        trace_id = mlflow.get_last_active_trace_id()
        ended = time.time_ns() // 1_000_000
        write_json(
            path,
            {
                "trace_id": trace_id,
                "run_id": run.info.run_id,
                "experiment_id": experiment_id,
                "started_ms": started,
                "ended_ms": ended,
                "outputs": outputs,
            },
        )
        print(json.dumps({"trace_id": trace_id, "run_id": run.info.run_id}), flush=True)
        assert trace_id is not None


def verify_smoke(work: Path, experiment_id: str) -> None:
    import mlflow

    receipt = json.loads((work / "smoke.json").read_text(encoding="utf-8"))
    mlflow.flush_trace_async_logging()
    trace = mlflow.get_trace(receipt["trace_id"])
    assert trace is not None
    assert trace.info.trace_location.mlflow_experiment.experiment_id == experiment_id
    assert receipt["started_ms"] <= trace.info.request_time <= receipt["ended_ms"]
    assert str(trace.info.state) == "OK"
    names = [span.name for span in trace.data.spans]
    assert names == [
        "cached_vector_retrieval:clews",
        "load_cached_vectors",
        "rank_songs_by_max_cosine",
        "apply_frozen_threshold",
    ]
    assert trace.data.spans[0].inputs == {"query_index": 0}
    assert trace.data.spans[0].outputs == receipt["outputs"]
    write_json(work / "smoke-verified.json", {"trace_id": trace.info.trace_id, "spans": names})
    print(json.dumps({"trace_id": trace.info.trace_id, "persisted_spans": names}))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--storage", type=Path, required=True)
    parser.add_argument("--stage", choices=("datasets", "smoke", "verify-smoke"), required=True)
    options = parser.parse_args()
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    os.environ["MLFLOW_ENABLE_ASYNC_TRACE_LOGGING"] = "false"
    os.environ["MLFLOW_GENAI_EVAL_MAX_WORKERS"] = "1"
    import mlflow

    mlflow.set_tracking_uri(URI)
    experiment = mlflow.set_experiment(EXPERIMENT)
    work = options.storage.resolve() / "observability-035"
    work.mkdir(parents=True, exist_ok=True)
    if options.stage == "datasets":
        register_datasets(work, experiment.experiment_id)
    elif options.stage == "smoke":
        smoke(work, experiment.experiment_id)
    else:
        verify_smoke(work, experiment.experiment_id)


if __name__ == "__main__":
    main()
