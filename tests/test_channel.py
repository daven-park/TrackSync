import json
import subprocess
from unittest.mock import patch

import pytest

from setlister.ingest.channel import ChannelReadError, ChannelVideo, normalize_channel_url, recent_streams

pytestmark = pytest.mark.unit


def test_recent_streams_can_read_the_videos_tab(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SETLISTER_FAKE_CHANNEL_STREAMS", raising=False)
    channel = "https://www.youtube.com/@fixture"
    with patch(
        "subprocess.run", return_value=subprocess.CompletedProcess([], 0, stdout='{"entries": []}')
    ) as run:
        assert recent_streams(channel, 7, tab="videos") == []
        run.assert_called_once_with(
            ["yt-dlp", "--flat-playlist", "-J", "--playlist-end", "7", f"{channel}/videos"],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (" youtube.com/@Ine_Ch ", "https://www.youtube.com/@Ine_Ch"),
        ("https://WWW.YOUTUBE.COM/@some.name-한글/?q=1#live", "https://www.youtube.com/@some.name-한글"),
        ("http://youtube.com/channel/UCabcdefghij/", "https://www.youtube.com/channel/UCabcdefghij"),
        ("m.youtube.com/c/x", "https://www.youtube.com/c/x"),
        ("www.youtube.com/user/name_1", "https://www.youtube.com/user/name_1"),
        ("https://evil.com/@x", None),
        ("https://youtube.com/watch?v=1", None),
        ("abc", None),
        ("", None),
        ("https://youtube.com/channel/UCshort", None),
        ("https://youtube.com/@x/streams", None),
        ("https://youtube.com.evil.com/@x", None),
        ("https://[invalid/@x", None),
    ],
)
def test_normalize_channel_url(value: str, expected: str | None) -> None:
    assert normalize_channel_url(value) == expected


def test_recent_streams_reads_one_flat_listing_and_handles_failures(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SETLISTER_FAKE_CHANNEL_STREAMS", raising=False)
    channel = "https://www.youtube.com/@Ine_Ch"
    payload = {
        "entries": [
            None,
            {"id": 123},
            {
                "id": "a",
                "title": "Live",
                "duration": 123,
                "thumbnails": [{"url": "http://old"}, {"url": "https://last"}],
            },
            {
                "id": "b",
                "title": 1,
                "duration": "123",
                "thumbnails": [{"url": "https://old"}, {"url": "http://last"}],
            },
            {"id": "c", "duration": 1.5},
            {"id": "d", "duration": True, "thumbnails": []},
            {"id": "e", "thumbnails": [{"url": 123}]},
            {"id": "f", "thumbnails": [None]},
        ]
    }
    raw = json.dumps(payload)
    with patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, stdout=raw)) as run:
        videos = recent_streams(channel)
        run.assert_called_once_with(
            ["yt-dlp", "--flat-playlist", "-J", "--playlist-end", "5", f"{channel}/streams"],
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    assert videos == [
        ChannelVideo("a", "Live", "https://www.youtube.com/watch?v=a", "https://last", 123.0),
        ChannelVideo("b", None, "https://www.youtube.com/watch?v=b", None, None),
        ChannelVideo("c", None, "https://www.youtube.com/watch?v=c", None, 1.5),
        ChannelVideo("d", None, "https://www.youtube.com/watch?v=d", None, None),
        ChannelVideo("e", None, "https://www.youtube.com/watch?v=e", None, None),
    ]
    monkeypatch.setenv("SETLISTER_FAKE_CHANNEL_STREAMS", raw)
    with patch("subprocess.run") as run:
        assert recent_streams(channel, 2) == videos[:2]
        assert len(recent_streams(channel, 6)) == 6
        run.assert_not_called()
    for body in [None, {}, {"entries": None}, {"entries": {}}, {"entries": [{"id": "a", "thumbnails": {}}]}]:
        monkeypatch.setenv("SETLISTER_FAKE_CHANNEL_STREAMS", json.dumps(body))
        with patch("subprocess.run") as run:
            result = recent_streams(channel)
            assert len(result) == (1 if body == {"entries": [{"id": "a", "thumbnails": {}}]} else 0)
            run.assert_not_called()
    monkeypatch.setenv("SETLISTER_FAKE_CHANNEL_STREAMS", "not JSON")
    with pytest.raises(ChannelReadError), patch("subprocess.run") as run:
        recent_streams(channel)
    run.assert_not_called()
    monkeypatch.delenv("SETLISTER_FAKE_CHANNEL_STREAMS")
    for response in [
        subprocess.CompletedProcess([], 1, stdout=""),
        subprocess.CompletedProcess([], 0, stdout="not JSON"),
    ]:
        with patch("subprocess.run", return_value=response), pytest.raises(ChannelReadError):
            recent_streams(channel)
    with (
        patch("subprocess.run", side_effect=subprocess.TimeoutExpired("yt-dlp", 60)),
        pytest.raises(ChannelReadError),
    ):
        recent_streams(channel)
