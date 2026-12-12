from pathlib import Path

import pytest

from setlister.pipeline.experiment_tracking import (
    DatasetRole,
    EvaluationProtocol,
    EvaluationSplit,
    QueryOutcome,
    ReviewStatus,
    service_metrics,
    snapshot_input,
    validate_protocol,
)

pytestmark = pytest.mark.unit


def test_snapshot_input_preserves_bytes_and_versions(tmp_path: Path) -> None:
    import hashlib

    root = tmp_path / "inputs"
    root.mkdir()
    source = root / "catalog.csv"
    source.write_bytes(b"song_id,title\r\ns001,First\r\n")
    destination = tmp_path / "snapshots"

    snapshot = snapshot_input(root, Path("catalog.csv"), destination, role="catalog")
    original_bytes = source.read_bytes()

    assert snapshot.role == "catalog"
    assert snapshot.source == "catalog.csv"
    assert snapshot.sha256 == hashlib.sha256(original_bytes).hexdigest()
    assert snapshot.size == len(original_bytes)
    assert snapshot.path == f"{snapshot.sha256}/catalog.csv"
    assert (destination / snapshot.path).read_bytes() == original_bytes
    assert snapshot_input(root, source, destination, role="catalog") == snapshot

    source.write_bytes(b"song_id,title\ns001,Changed\n")
    changed = snapshot_input(root, source, destination, role="catalog")

    assert changed.sha256 != snapshot.sha256
    assert (destination / snapshot.path).read_bytes() == original_bytes
    assert (destination / changed.path).read_bytes() == source.read_bytes()


@pytest.mark.parametrize(
    "case", ["audio", "env", "env_json", "env_upper", "outside", "corrupt", "empty_role"]
)
def test_snapshot_input_rejects_forbidden_or_corrupt_inputs(tmp_path: Path, case: str) -> None:
    root = tmp_path / "inputs"
    root.mkdir()
    destination = tmp_path / "snapshots"
    source = root / "input.json"
    source.write_text('{"public": true}', encoding="utf-8")
    role = "metadata"
    if case == "audio":
        source = root / "source.wav"
    elif case == "env":
        source = root / ".env"
    elif case == "env_json":
        source = root / ".env.production.json"
    elif case == "env_upper":
        source = root / ".ENV.production.json"
    elif case == "outside":
        source = tmp_path / "outside.json"
    elif case == "empty_role":
        role = ""
    else:
        snapshot = snapshot_input(root, source, destination, role=role)
        (destination / snapshot.path).write_bytes(b"tampered")

    with pytest.raises(ValueError):
        snapshot_input(root, source, destination, role=role)

    if case == "corrupt":
        assert (destination / snapshot.path).read_bytes() == b"tampered"


def _protocol() -> EvaluationProtocol:
    return EvaluationProtocol(
        name="recognition",
        version=1,
        hypothesis="A frozen recognizer works on unseen videos",
        distance="raw_nsqeuc",
        window=20,
        hop=10,
        unit="segment_candidate",
        evaluation_config_sha256="a" * 64,
        calibration_reference="runs:/calibration/config.json",
        splits=[
            EvaluationSplit(
                role=DatasetRole.DEVELOPMENT,
                video_ids=["A"],
                review_status=ReviewStatus.UNREVIEWED,
                label_snapshot_sha256="b" * 64,
            ),
            EvaluationSplit(
                role=DatasetRole.CALIBRATION,
                video_ids=["B"],
                review_status=ReviewStatus.REVIEWED,
                label_snapshot_sha256="c" * 64,
                review_evidence="reviews/B.json",
            ),
            EvaluationSplit(
                role=DatasetRole.TEST,
                video_ids=["D"],
                review_status=ReviewStatus.REVIEWED,
                label_snapshot_sha256="d" * 64,
                review_evidence="reviews/D.json",
            ),
        ],
    )


def test_protocol_digest_is_stable_for_valid_splits() -> None:
    import hashlib
    import json

    protocol = _protocol()
    encoded = json.dumps(
        protocol.model_dump(mode="json"), sort_keys=True, ensure_ascii=False, separators=(",", ":")
    )

    assert validate_protocol(protocol) == hashlib.sha256(encoded.encode()).hexdigest()
    assert validate_protocol(EvaluationProtocol.model_validate_json(encoded)) == validate_protocol(protocol)
    legacy = protocol.model_copy(update={"splits": protocol.splits[:1]})
    assert len(validate_protocol(legacy)) == 64
    changed = protocol.model_copy(update={"evaluation_config_sha256": "f" * 64})
    assert validate_protocol(changed) != validate_protocol(protocol)


@pytest.mark.parametrize(
    "case",
    [
        "empty_splits",
        "duplicate_role",
        "duplicate_video",
        "overlap",
        "empty_video",
        "no_videos",
        "unreviewed_test",
        "missing_review",
        "blank_review",
        "window",
        "hop",
        "version",
        "bad_hash",
        "bad_label_hash",
        "blank_reference",
    ],
)
def test_protocol_rejects_leakage_and_unreviewed_tests(case: str) -> None:
    value = _protocol().model_dump(mode="json")
    if case == "empty_splits":
        value["splits"] = []
    elif case == "duplicate_role":
        value["splits"][1]["role"] = "development"
    elif case == "duplicate_video":
        value["splits"][0]["video_ids"] = ["A", "A"]
    elif case == "overlap":
        value["splits"][1]["video_ids"] = ["A"]
    elif case == "empty_video":
        value["splits"][0]["video_ids"] = [" "]
    elif case == "no_videos":
        value["splits"][0]["video_ids"] = []
    elif case == "unreviewed_test":
        value["splits"][2]["review_status"] = "unreviewed"
    elif case == "missing_review":
        value["splits"][1]["review_evidence"] = None
    elif case == "blank_review":
        value["splits"][2]["review_evidence"] = " "
    elif case == "window":
        value["window"] = 0
    elif case == "hop":
        value["hop"] = 0
    elif case == "version":
        value["version"] = 0
    elif case == "bad_hash":
        value["evaluation_config_sha256"] = "not-a-hash"
    elif case == "bad_label_hash":
        value["splits"][0]["label_snapshot_sha256"] = "BAD"
    else:
        value["calibration_reference"] = " "

    with pytest.raises(ValueError):
        validate_protocol(EvaluationProtocol.model_validate(value))


def test_service_metrics_count_all_accepted_queries() -> None:
    outcomes = [
        QueryOutcome(expected_song_id="a", predicted_song_id="a", accepted=True),
        QueryOutcome(expected_song_id="b", predicted_song_id="wrong", accepted=True),
        QueryOutcome(expected_song_id="c", predicted_song_id="c", accepted=False),
        QueryOutcome(expected_song_id=None, predicted_song_id="guess", accepted=False),
        QueryOutcome(expected_song_id=None, predicted_song_id="guess", accepted=True),
    ]

    metrics = service_metrics(outcomes)

    assert metrics.model_dump() == {
        "total": 5,
        "song_queries": 3,
        "none_queries": 2,
        "correct_accepted": 1,
        "incorrect_accepted": 2,
        "rejected": 2,
        "accepted_precision": 1 / 3,
        "correct_song_recall": 1 / 3,
        "none_rejection": 1 / 2,
    }


@pytest.mark.parametrize("case", ["empty", "none_only", "song_only"])
def test_service_metrics_keep_empty_denominators_null(case: str) -> None:
    outcomes = []
    if case != "empty":
        outcomes.append(
            QueryOutcome(
                expected_song_id=None if case == "none_only" else "a", predicted_song_id="a", accepted=False
            )
        )

    metrics = service_metrics(outcomes)

    assert metrics.total == len(outcomes)
    assert metrics.accepted_precision is None
    assert metrics.correct_song_recall == (0 if case == "song_only" else None)
    assert metrics.none_rejection == (1 if case == "none_only" else None)
