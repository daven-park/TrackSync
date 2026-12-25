"""Connect native MLflow datasets and live, offline retrieval evaluations (035)."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import subprocess
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
from mlflow_endpoint import DEV_MLFLOW_URI
from pydantic import BaseModel, ConfigDict, JsonValue
from spike_033 import Measurement, Results, RunState

from setlister.pipeline.experiment_tracking import QueryOutcome, service_metrics
from setlister.pipeline.recognition_eval import AnswerKind, load_answers, song_scores
from setlister.pipeline.recognition_observability import (
    ExpectedQuery,
    RankedCandidate,
    RetrievalPrediction,
    assess_retrieval,
)

ROOT = Path(__file__).resolve().parent.parent
EXPERIMENT = "TrackSync/recognition-validation"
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
    from mlflow.tracking import MlflowClient

    receipt_path = work / "datasets.json"
    if receipt_path.exists():
        previous = json.loads(receipt_path.read_text(encoding="utf-8"))
        if previous.get("schema_version") == 2:
            raise ValueError("dataset receipt already exists; use the saved dataset IDs")
        write_json(work / "datasets-v1.json", previous)
        (work / "development-records-v1.json").write_bytes((work / "development-records.json").read_bytes())
        MlflowClient().set_dataset_tags(
            previous["development"]["dataset_id"],
            {"status": "superseded", "reason": "MLflow 3.18 cannot assess a top-level null expectation"},
        )
    answers_path = ROOT / "data" / "spike-017" / "answers.csv"
    label_sha = digest(answers_path)
    development: list[dict[str, JsonValue]] = []
    for index, answer in enumerate(load_answers(answers_path)):
        if answer.kind == AnswerKind.SKIP:
            continue
        development.append(
            {
                "inputs": {"query_index": index},
                "expectations": {"recognition_target": {"expected_song_id": answer.song_id}},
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
    receipts: dict[str, JsonValue] = {"schema_version": 2}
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


def make_scorer() -> object:
    from mlflow.genai.scorers import scorer

    @scorer(name="retrieval_assessment_v1")
    def retrieval_assessment(outputs: dict[str, object], expectations: dict[str, object]) -> list[object]:
        from mlflow.entities import Feedback

        from setlister.pipeline.recognition_observability import (
            ExpectedQuery,
            RetrievalPrediction,
            assess_retrieval,
        )

        assessment = assess_retrieval(
            ExpectedQuery.model_validate(expectations["recognition_target"]),
            RetrievalPrediction.model_validate(outputs),
        )
        return [
            Feedback(
                name=name,
                value=value,
                rationale=(
                    "Deterministic comparison against explicit legacy development labels; "
                    "null fields are excluded."
                ),
            )
            for name, value in assessment.model_dump().items()
            if value is not None
        ]

    return retrieval_assessment


def evaluate(work: Path, experiment_id: str, model: str) -> None:
    import mlflow
    from mlflow.entities import Feedback, Trace
    from mlflow.genai.datasets import get_dataset

    assert model in MODELS and (work / "smoke-verified.json").exists()
    receipt_path = work / f"evaluation-{model}.json"
    if receipt_path.exists():
        raise ValueError("evaluation receipt already exists; verify it instead of repeating it")
    datasets = json.loads((work / "datasets.json").read_text(encoding="utf-8"))
    dataset = get_dataset(dataset_id=datasets["development"]["dataset_id"])
    assert dataset.digest == datasets["development"]["native_digest"]
    record_snapshot = work / "development-records.json"
    assert digest(record_snapshot) == datasets["development"]["records_sha256"]
    records = json.loads(record_snapshot.read_text(encoding="utf-8"))
    expected_by_index = {
        record["inputs"]["query_index"]: ExpectedQuery.model_validate(
            record["expectations"]["recognition_target"]
        )
        for record in records
    }
    predictor = make_predictor(model, "evaluation")
    cache = ROOT / "data" / "spike-033" / "vectors" / model / "w20h10"
    source = Results.model_validate_json(
        (ROOT / "data" / "spike-033" / "results.json").read_text(encoding="utf-8")
    )
    assert digest(ROOT / "data" / "spike-017" / "answers.csv") == source.answers.sha256
    assert digest(ROOT / "data" / "catalog.csv") == source.catalog.sha256
    measurement = source.runs[0].models[model]
    assert isinstance(measurement, Measurement)
    with mlflow.start_run(run_name=f"035-cache-replay-{model}", tags=run_tags(model, "evaluation")) as run:
        files = {
            "catalog.csv": ROOT / "data" / "catalog.csv",
            "answers.csv": ROOT / "data" / "spike-017" / "answers.csv",
            "results.json": ROOT / "data" / "spike-033" / "results.json",
            "development-records.json": record_snapshot,
            "datasets.json": work / "datasets.json",
            "observe_035.py": Path(__file__),
            "recognition_eval.py": ROOT / "src" / "setlister" / "pipeline" / "recognition_eval.py",
            "recognition_observability.py": ROOT
            / "src"
            / "setlister"
            / "pipeline"
            / "recognition_observability.py",
            "experiment_tracking.py": ROOT / "src" / "setlister" / "pipeline" / "experiment_tracking.py",
            **{name: cache / name for name in ("refs.npz", "queries.npz", "state.json")},
        }
        for path in files.values():
            mlflow.log_artifact(str(path), artifact_path="inputs")
        mlflow.log_dict(
            {name: {"sha256": digest(path), "bytes": path.stat().st_size} for name, path in files.items()},
            "input-manifest.json",
        )
        mlflow.log_dict(
            {dist.metadata["Name"]: dist.version for dist in importlib.metadata.distributions()},
            "environment.json",
        )
        mlflow.log_params(
            {
                "model": model,
                "execution_mode": "cached_vector_replay",
                "distance": "max_chunk_pair_cosine_on_normalized_cached_vectors",
                "threshold": measurement.rejection.threshold,
                "window": measurement.chunk.window,
                "hop": measurement.chunk.hop,
                "dataset_id": dataset.dataset_id,
                "dataset_digest": dataset.digest,
                "model_inference_executed": False,
                "independent_service_evaluation": False,
            }
        )
        evaluation = mlflow.genai.evaluate(data=dataset, predict_fn=predictor, scorers=[make_scorer()])
        assert evaluation.run_id == run.info.run_id and evaluation.result_df is not None
        frame = evaluation.result_df
        frame.to_json(work / f"evaluation-{model}-rows.json", orient="records", force_ascii=False, indent=2)
        mlflow.log_artifact(str(work / f"evaluation-{model}-rows.json"))
        print(json.dumps({"model": model, "rows": len(frame), "columns": frame.columns.tolist()}))
        assert len(frame) == 52
        mlflow.flush_trace_async_logging()
        # Evaluation rows are the authoritative IDs; no trace search or second prediction call.
        trace_ids = [Trace.from_json(value).info.trace_id for value in frame["trace"]]
        assert len(set(trace_ids)) == 52
        outcomes: list[QueryOutcome] = []
        assessments: list[dict[str, JsonValue]] = []
        for trace_id in trace_ids:
            trace = mlflow.get_trace(trace_id)
            assert trace is not None and str(trace.info.state) == "OK"
            assert trace.info.trace_location.mlflow_experiment.experiment_id == experiment_id
            root = trace.data.spans[0]
            index = root.inputs["query_index"]
            prediction = RetrievalPrediction.model_validate(root.outputs)
            expected = expected_by_index[index]
            assessed = assess_retrieval(expected, prediction)
            feedback = {
                item.name: item.value for item in trace.info.assessments if isinstance(item, Feedback)
            }
            wanted = {key: value for key, value in assessed.model_dump().items() if value is not None}
            assert feedback == wanted
            outcomes.append(
                QueryOutcome(
                    expected_song_id=expected.expected_song_id,
                    predicted_song_id=prediction.candidates[0].song_id,
                    accepted=prediction.accepted,
                )
            )
            assessments.append(
                {"trace_id": trace_id, "query_index": index, **assessed.model_dump(mode="json")}
            )
        summary = service_metrics(outcomes)
        top1 = sum(item["top1_correct"] is True for item in assessments) / 46
        top5 = sum(item["top5_correct"] is True for item in assessments) / 46
        assert top1 == measurement.rank.top1 and top5 == measurement.rank.top5
        mlflow.log_metrics(
            {f"service.{key}": value for key, value in summary.model_dump().items() if value is not None}
        )
        mlflow.log_dict(
            {"assessments": assessments, "service_metrics": summary.model_dump(mode="json")},
            "verified-assessments.json",
        )
        receipt: dict[str, JsonValue] = {
            "model": model,
            "run_id": run.info.run_id,
            "experiment_id": experiment_id,
            "trace_ids": trace_ids,
            "native_metrics": evaluation.metrics,
            "service_metrics": summary.model_dump(mode="json"),
            "top1": top1,
            "top5": top5,
            "verified_assessment_count": sum(
                5 if item["none_rejected"] is None else 4 for item in assessments
            ),
        }
        write_json(receipt_path, receipt)
        mlflow.log_artifact(str(receipt_path))
        print(
            json.dumps(
                {key: value for key, value in receipt.items() if key != "trace_ids"}, ensure_ascii=False
            )
        )


def verify(work: Path, experiment_id: str) -> None:
    import tempfile

    from mlflow.genai.datasets import get_dataset
    from mlflow.tracking import MlflowClient

    client = MlflowClient()
    datasets = json.loads((work / "datasets.json").read_text(encoding="utf-8"))
    development = get_dataset(dataset_id=datasets["development"]["dataset_id"])
    draft = get_dataset(dataset_id=datasets["draft_unreviewed"]["dataset_id"])
    assert len(development.to_df()) == 52 and len(draft.to_df()) == 62
    assert all(not value for value in draft.to_df()["expectations"])
    legacy = client.get_run("9c2fc734745a4357ad535e4d39dfc5f1")
    runs: list[dict[str, JsonValue]] = []
    trace_ids: set[str] = set()
    verified_files = 0
    for model in MODELS:
        receipt = json.loads((work / f"evaluation-{model}.json").read_text(encoding="utf-8"))
        run = client.get_run(receipt["run_id"])
        assert run.info.experiment_id == experiment_id and run.info.status == "FINISHED"
        assert run.data.tags["model_inference_executed"] == "false"
        assert run.data.params["dataset_id"] == development.dataset_id
        assert len(set(receipt["trace_ids"])) == 52
        trace_ids.update(receipt["trace_ids"])
        prefix = "development." + model.replace("@", "_").replace("-", "_") + "."
        for key, value in receipt["service_metrics"].items():
            assert value == legacy.data.metrics[prefix + "actual_" + key]
            assert value == run.data.metrics["service." + key]
        assert receipt["top1"] == legacy.data.metrics[prefix + "rank_top1"]
        assert receipt["top5"] == legacy.data.metrics[prefix + "rank_top5"]
        with tempfile.TemporaryDirectory(prefix="035-readback-") as temporary:
            manifest_path = client.download_artifacts(run.info.run_id, "input-manifest.json", temporary)
            manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
            for name, metadata in manifest.items():
                # Initial execution used a logical alias for the source results.
                filename = "results.json" if name == "original-results.json" else name
                downloaded = Path(client.download_artifacts(run.info.run_id, "inputs/" + filename, temporary))
                assert digest(downloaded) == metadata["sha256"]
                assert downloaded.stat().st_size == metadata["bytes"]
                verified_files += 1
        runs.append(
            {
                "model": model,
                "run_id": run.info.run_id,
                "legacy_metrics_match": True,
                "service_metrics": receipt["service_metrics"],
                "top1": receipt["top1"],
                "top5": receipt["top5"],
            }
        )
    assert len(trace_ids) == 208
    result: dict[str, JsonValue] = {
        "experiment_id": experiment_id,
        "development_records": 52,
        "unreviewed_records": 62,
        "evaluation_traces": len(trace_ids),
        "verified_feedback": 1016,
        "verified_input_artifacts": verified_files,
        "runs": runs,
    }
    write_json(work / "verified.json", result)
    print(json.dumps(result, ensure_ascii=False))


def register_judge(work: Path, experiment_id: str) -> None:
    # Both server registration and local reconstruction require explicit opt-in.
    os.environ["MLFLOW_SERVER_ENABLE_CUSTOM_SCORERS"] = "true"
    from mlflow.genai.scorers import get_scorer, list_scorers

    name = "retrieval_assessment_v1"
    if name in [item.name for item in list_scorers(experiment_id=experiment_id)]:
        registered = get_scorer(name=name, experiment_id=experiment_id)
    else:
        registered = make_scorer().register(name=name, experiment_id=experiment_id)
    saved = get_scorer(name=name, experiment_id=experiment_id)
    assert saved.name == name and saved.scorer_version == registered.scorer_version
    examples = [
        ({"expected_song_id": "a"}, {"candidates": [{"song_id": "a", "score": 0.8}], "accepted": True}),
        ({"expected_song_id": None}, {"candidates": [{"song_id": "a", "score": 0.8}], "accepted": False}),
    ]
    for target, prediction in examples:
        expected = assess_retrieval(
            ExpectedQuery.model_validate(target), RetrievalPrediction.model_validate(prediction)
        )
        feedback = saved(outputs=prediction, expectations={"recognition_target": target})
        assert {item.name: item.value for item in feedback} == {
            key: value for key, value in expected.model_dump().items() if value is not None
        }
    receipt: dict[str, JsonValue] = {
        "name": saved.name,
        "version": saved.scorer_version,
        "kind": saved.kind.value,
        "automatic_monitoring_started": False,
        "external_llm_used": False,
        "collector_revision": git("rev-parse", "HEAD"),
        "scorer_dependency_sha256": digest(ROOT / "src/setlister/pipeline/recognition_observability.py"),
    }
    write_json(work / "judge.json", receipt)
    print(json.dumps(receipt))


def link_issues(work: Path, experiment_id: str) -> None:
    import mlflow
    from mlflow.entities import AssessmentSource, AssessmentSourceType
    from mlflow.entities.assessment import IssueReference
    from mlflow.entities.issue import IssueCategory, IssueSeverity
    from mlflow.entities.issue_evidence import IssueEvidence, IssueEvidenceStep

    receipt = json.loads((work / "evaluation-clews.json").read_text(encoding="utf-8"))
    rows = json.loads((work / "evaluation-clews-rows.json").read_text(encoding="utf-8"))
    records = json.loads((work / "development-records.json").read_text(encoding="utf-8"))
    expected_by_index = {
        row["inputs"]["query_index"]: row["expectations"]["recognition_target"] for row in records
    }
    linked: list[dict[str, JsonValue]] = []
    for row in rows:
        if row.get("false_accepted/value") is not True:
            continue
        assert row["trace_id"] in receipt["trace_ids"]
        trace = mlflow.get_trace(row["trace_id"])
        assert trace is not None
        index = trace.data.spans[0].inputs["query_index"]
        prediction = RetrievalPrediction.model_validate(trace.data.spans[0].outputs)
        expected = ExpectedQuery.model_validate(expected_by_index[index])
        assert assess_retrieval(expected, prediction).false_accepted
        retrieval = next(span for span in trace.data.spans if span.name == "rank_songs_by_max_cosine")
        decision = next(span for span in trace.data.spans if span.name == "apply_frozen_threshold")
        name = f"CLEWS 개발셋 오답 수락 — query {index}"
        existing = mlflow.genai.search_issues(
            experiment_id=experiment_id,
            filter_string=f"source_run_id = '{receipt['run_id']}'",
            name=name,
        )
        predicted = prediction.candidates[0]
        description = (
            f"캐시 벡터 검색에서 legacy 정답 `{expected.expected_song_id}` 대신 "
            f"`{predicted.song_id}`를 1위로 수락했다. score={predicted.score:.10f}, "
            f"고정 threshold={decision.inputs['threshold']:.10f}.\n\n"
            f"개발셋 row {index}, run `{receipt['run_id']}`, trace `{trace.info.trace_id}`. "
            "정답의 독립 청취 검수는 미완료다. 원인·라벨 타당성은 추가 검수가 필요하다. "
            "서비스/독립 test 오류율은 미확정이다. 모델 추론·SEG는 이번에 실행하지 않았다."
        )
        issue = (
            existing[0]
            if existing
            else mlflow.genai.create_issue(
                name,
                severity=IssueSeverity.MEDIUM,
                description=description,
                categories=[IssueCategory.CORRECTNESS],
                source_run_id=receipt["run_id"],
                experiment_id=experiment_id,
                last_seen_timestamp=trace.info.request_time,
                metadata={
                    "origin": "deterministic_label_comparison",
                    "dataset_role": "development",
                    "independent_review": "unverified_legacy_labels",
                },
            )
        )
        references = [item for item in trace.info.assessments if isinstance(item, IssueReference)]
        if not any(item.issue_id == issue.issue_id for item in references):
            mlflow.log_issue(
                trace_id=trace.info.trace_id,
                issue_id=issue.issue_id,
                run_id=receipt["run_id"],
                source=AssessmentSource(source_type=AssessmentSourceType.CODE, source_id="tracksync-035"),
                evidence=IssueEvidence(
                    summary="개발셋 정답과 다른 1위 후보를 고정 임계값으로 수락했다. 독립 청취 검수 전이다.",
                    primary_span_id=decision.span_id,
                    steps=[
                        IssueEvidenceStep(
                            span_id=retrieval.span_id,
                            text=f"1위 {predicted.song_id}; legacy 정답 {expected.expected_song_id}.",
                            highlights=[predicted.song_id, str(expected.expected_song_id)],
                            highlight_tone="error",
                        ),
                        IssueEvidenceStep(
                            span_id=decision.span_id,
                            text=(
                                f"score {predicted.score:.10f} >= threshold "
                                f"{decision.inputs['threshold']:.10f}; accepted=true."
                            ),
                            highlights=["accepted=true"],
                            highlight_tone="error",
                        ),
                    ],
                ),
            )
        saved = mlflow.genai.get_issue(issue.issue_id, experiment_id=experiment_id)
        updated = mlflow.get_trace(trace.info.trace_id)
        assert str(saved.status) == "pending" and saved.source_run_id == receipt["run_id"]
        references = [item for item in updated.info.assessments if isinstance(item, IssueReference)]
        assert any(item.issue_id == issue.issue_id for item in references)
        linked.append(
            {
                "issue_id": saved.issue_id,
                "trace_id": trace.info.trace_id,
                "query_index": index,
                "expected_song_id": expected.expected_song_id,
                "predicted_song_id": predicted.song_id,
                "score": predicted.score,
                "threshold": decision.inputs["threshold"],
                "status": str(saved.status),
            }
        )
    assert len(linked) == receipt["service_metrics"]["incorrect_accepted"]
    write_json(work / "issues.json", linked)
    print(json.dumps(linked, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--storage", type=Path, required=True)
    parser.add_argument(
        "--stage",
        choices=("datasets", "smoke", "verify-smoke", "evaluate", "verify", "judge", "issues"),
        required=True,
    )
    parser.add_argument("--model", choices=MODELS, default="clews")
    options = parser.parse_args()
    os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"
    os.environ["MLFLOW_DISABLE_AGENT_HINT"] = "1"
    os.environ["MLFLOW_ENABLE_ASYNC_TRACE_LOGGING"] = "false"
    os.environ["MLFLOW_GENAI_EVAL_MAX_WORKERS"] = "1"
    import mlflow

    mlflow.set_tracking_uri(DEV_MLFLOW_URI)
    experiment = mlflow.set_experiment(EXPERIMENT)
    work = options.storage.resolve() / "observability-035"
    work.mkdir(parents=True, exist_ok=True)
    if options.stage == "datasets":
        register_datasets(work, experiment.experiment_id)
    elif options.stage == "smoke":
        smoke(work, experiment.experiment_id)
    elif options.stage == "verify-smoke":
        verify_smoke(work, experiment.experiment_id)
    elif options.stage == "evaluate":
        evaluate(work, experiment.experiment_id, options.model)
    elif options.stage == "verify":
        verify(work, experiment.experiment_id)
    elif options.stage == "judge":
        register_judge(work, experiment.experiment_id)
    else:
        link_issues(work, experiment.experiment_id)


if __name__ == "__main__":
    main()
