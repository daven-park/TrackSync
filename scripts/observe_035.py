"""Connect native MLflow datasets and live, offline retrieval evaluations (035)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

from pydantic import BaseModel, ConfigDict, JsonValue

from setlister.pipeline.recognition_eval import AnswerKind, load_answers

ROOT = Path(__file__).resolve().parent.parent
EXPERIMENT = "TrackSync/recognition-validation"
URI = "http://127.0.0.1:5050"
MODELS = ("chroma@0", "discogs-vinet", "cqtnet", "clews")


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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--storage", type=Path, required=True)
    parser.add_argument("--stage", choices=("datasets",), default="datasets")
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
    register_datasets(work, experiment.experiment_id)


if __name__ == "__main__":
    main()
