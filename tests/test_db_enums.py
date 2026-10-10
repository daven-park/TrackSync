import pytest

from setlister.db.models import ChunkStatus, Platform, SourceStatus

pytestmark = pytest.mark.unit


def test_status_and_platform_enums_match_the_erd_value_sets() -> None:
    assert [status.value for status in SourceStatus] == [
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
