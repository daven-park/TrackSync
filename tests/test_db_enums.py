import pytest

from setlister.db.models import (
    ChunkStatus,
    CorrectionAction,
    Platform,
    SegmentLabel,
    SourceStatus,
    TrackMethod,
)

pytestmark = pytest.mark.unit


def test_status_and_platform_enums_match_the_erd_value_sets() -> None:
    assert [status.value for status in SourceStatus] == [
        "recording",
        "queued",
        "downloading",
        "extracting_audio",
        "segmenting",
        "done",
        "partial",
        "failed",
    ]
    assert [status.value for status in ChunkStatus] == ["pending", "processing", "done", "failed"]
    assert [platform.value for platform in Platform] == ["youtube", "upload"]


def test_track_method_enum_matches_the_erd_value_set() -> None:
    assert [method.value for method in TrackMethod] == ["manual", "segment", "embedding"]


def test_segment_label_enum_matches_the_erd_value_set() -> None:
    assert [label.value for label in SegmentLabel] == ["singing", "humming", "talk", "bgm"]


def test_correction_action_enum_matches_the_erd_value_set() -> None:
    assert [action.value for action in CorrectionAction] == ["update", "delete"]
