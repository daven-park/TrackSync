import pytest
from pydantic import JsonValue

from setlister.pipeline.review_youtube import music_song

pytestmark = pytest.mark.unit


def details() -> dict[str, JsonValue]:
    return {
        "videoId": "_ZfT3M6ZKEM",
        "title": "I stan U",
        "author": "IU",
        "channelId": "UC" + "a" * 22,
        "lengthSeconds": "193",
        "musicVideoType": "MUSIC_VIDEO_TYPE_ATV",
        "isPrivate": False,
        "isLiveContent": False,
    }


def test_music_audio() -> None:
    song = music_song(
        {"videoDetails": details(), "playabilityStatus": {"status": "UNPLAYABLE", "reason": "Premium"}}
    )
    assert song.song_id == "yt:_ZfT3M6ZKEM" and song.title == "I stan U" and song.artist == "IU"
    assert song.duration_seconds == 193 and song.source_evidence == "youtube_music_audio"
    assert song.music_url == "https://music.youtube.com/watch?v=_ZfT3M6ZKEM"


@pytest.mark.parametrize(
    "changes",
    [
        {"musicVideoType": "MUSIC_VIDEO_TYPE_OMV"},
        {"musicVideoType": "MUSIC_VIDEO_TYPE_UGC"},
        {"musicVideoType": "MUSIC_VIDEO_TYPE_PODCAST_EPISODE"},
        {"musicVideoType": None},
        {"isPrivate": True},
        {"isLiveContent": True},
        {"videoId": "bad"},
        {"title": ""},
        {"author": " "},
        {"channelId": "bad"},
        {"lengthSeconds": "0"},
    ],
)
def test_reject_non_music_audio(changes: dict[str, JsonValue]) -> None:
    with pytest.raises(ValueError):
        music_song({"videoDetails": details() | changes})
