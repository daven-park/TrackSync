from __future__ import annotations

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict
from datetime import date
from pathlib import Path

import httpx
import pytest
from pydantic import JsonValue, TypeAdapter

from setlister.catalog.charts import KY_CHART_URL, TJ_CHART_URL, ChartRow, chart_setlist
from setlister.catalog.collect import CollectedSetlist
from setlister.catalog.itunes import CHART_URL, LOOKUP_URL, USER_AGENT, ItunesError
from setlister.catalog.models import ItunesTrack
from setlister.recognition import history

pytestmark = pytest.mark.unit


class ChartFixture:
    def __init__(self, monkeypatch: pytest.MonkeyPatch, failure: str = "") -> None:
        self.calls: list[tuple[str, str, Mapping[str, str] | None]] = []
        self.events: list[str | float] = []
        self.failure = failure

        fixture = self

        class FakeItunesClient:
            def __init__(self, http: httpx.Client, sleep: Callable[[float], None]) -> None:
                assert http.headers["User-Agent"] == USER_AGENT

            def chart_track_ids(self) -> tuple[str, list[int]]:
                fixture.events.append("itunes-chart")
                if fixture.failure == "itunes":
                    raise ItunesError("가짜 차트 실패")
                return "2024-02-15", [1, 2]

            def lookup_tracks(self, ids: Sequence[int], country: str = "KR") -> list[ItunesTrack]:
                fixture.events.append("itunes-lookup")
                assert list(ids) == [1, 2] and country == "KR"
                return [
                    ItunesTrack(trackId=i, trackName=title, artistName="가수", artistId=7)
                    for i, title in [(1, "공통"), (2, "iTunes 곡")]
                ]

        monkeypatch.setattr(history, "ItunesClient", FakeItunesClient)

    def request(self, method: str, url: str, data: Mapping[str, str] | None) -> bytes:
        self.calls.append((method, url, data))
        self.events.append(f"{method} {url}")
        if method == "POST":
            assert url == TJ_CHART_URL and data is not None
            assert dict(data) == {
                "chartType": "TOP",
                "searchStartDate": "2024-01-01",
                "searchEndDate": "2024-01-31",
                "strType": data["strType"],
            }
            if data["strType"] == "2":
                if self.failure == "http":
                    raise httpx.ConnectError("가짜 연결 실패")
                if self.failure == "json":
                    return b"invalid JSON"
                if self.failure == "shape":
                    return b'{"resultCode":"99"}'
            return json.dumps(
                {
                    "resultCode": "99",
                    "resultData": {
                        "items": [
                            {"indexTitle": title, "indexSong": "가수"}
                            for title in ["공통", f"TJ{data['strType']}"]
                        ]
                    },
                }
            ).encode("utf-8")
        assert method == "GET" and data is None
        period = url.rsplit("=", 1)[-1]
        return "".join(
            f'<span title="{title}" class="tit">{title}</span>'
            '<span title="가수  " class="tit mo-art">가수</span>'
            for title in ["공통", f"KY{period}"]
        ).encode("utf-8")

    def invoke(self, out: Path, *extra: str) -> None:
        history.main(
            ["charts", "--out", str(out), "--tj-from", "2024-01", *extra],
            request=self.request,
            sleep=self.events.append,
            today=date(2024, 2, 15),
        )


def test_charts_cli_writes_one_chart_setlist(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fixture = ChartFixture(monkeypatch)
    fixture.invoke(tmp_path)
    rows = TypeAdapter(list[CollectedSetlist]).validate_json((tmp_path / "setlists.json").read_bytes())
    titles = ["공통", "TJ1", "TJ2", "TJ3", "KY", "KYw", "KYm", "KYy", "iTunes 곡"]
    assert rows == [chart_setlist([ChartRow(title, "가수") for title in titles])]
    assert json.loads(capsys.readouterr().out) == {"tj": 6, "ky": 8, "itunes": 2, "unique": 9}
    assert [call[2]["strType"] for call in fixture.calls[:3] if call[2] is not None] == ["1", "2", "3"]
    assert [call[1] for call in fixture.calls[3:]] == [
        f"{KY_CHART_URL}?period={period}" for period in ["", "w", "m", "y"]
    ]
    assert len(fixture.events) == 17
    assert fixture.events[1::2] == [1.2] * 8
    assert fixture.events[-3:] == ["itunes-chart", 1.2, "itunes-lookup"]


@pytest.mark.parametrize("failure", ["http", "json", "shape", "itunes"])
def test_charts_cli_skips_a_failed_request(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    caplog: pytest.LogCaptureFixture,
    failure: str,
) -> None:
    fixture = ChartFixture(monkeypatch, failure)
    fixture.invoke(tmp_path)
    assert caplog.records
    summary = json.loads(capsys.readouterr().out)
    assert summary == (
        {"tj": 6, "ky": 8, "itunes": 0, "unique": 8}
        if failure == "itunes"
        else {"tj": 4, "ky": 8, "itunes": 2, "unique": 8}
    )
    assert (tmp_path / "setlists.json").is_file()
    assert fixture.events[1::2] == [1.2] * (7 if failure == "itunes" else 8)


def test_charts_cli_can_disable_other_charts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fixture = ChartFixture(monkeypatch)
    fixture.invoke(tmp_path, "--no-ky", "--no-itunes")
    assert len(fixture.calls) == 3
    assert fixture.events[1::2] == [1.2, 1.2]
    assert json.loads(capsys.readouterr().out) == {"tj": 6, "ky": 0, "itunes": 0, "unique": 4}


def test_resolve_origin_marks_chart_songs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    track = ItunesTrack(
        trackId=1, trackName="곡", artistName="가수", artistId=7, trackTimeMillis=180000, previewUrl="fixture"
    )

    class FakeItunesClient:
        def __init__(self, http: httpx.Client) -> None:
            pass

        def search_tracks(self, term: str, country: str = "US") -> list[ItunesTrack]:
            return [track]

        def lookup_tracks(self, ids: Sequence[int], country: str = "KR") -> list[ItunesTrack]:
            return [track]

    monkeypatch.setattr(history, "ItunesClient", FakeItunesClient)
    source = tmp_path / "setlists.json"
    source.write_text(json.dumps([asdict(chart_setlist([ChartRow("곡", "가수")]))]), encoding="utf-8")
    history.main(["resolve", "--setlists", str(source), "--out", str(tmp_path), "--origin", "chart"])
    rows = TypeAdapter(list[dict[str, JsonValue]]).validate_json((tmp_path / "resolved.json").read_bytes())
    assert len(rows) == 1
    assert (rows[0]["song_id"], rows[0]["origin"], rows[0]["match"]) == ("it1", "chart", "artist")
    assert json.loads(capsys.readouterr().out)["artist"] == 1


@pytest.mark.parametrize("title_only", [False, True])
def test_resolve_chart_origin_keeps_ost_titles(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    title_only: bool,
) -> None:
    calls: list[str] = []
    track = ItunesTrack(
        trackId=1,
        trackName="천상연",
        artistName="다른가수" if title_only else "이창섭",
        artistId=7,
        trackTimeMillis=180000,
        previewUrl="fixture",
    )

    class FakeItunesClient:
        def __init__(self, http: httpx.Client) -> None:
            pass

        def search_tracks(self, term: str, country: str = "US") -> list[ItunesTrack]:
            calls.append(term)
            return [track]

        def lookup_tracks(self, ids: Sequence[int], country: str = "KR") -> list[ItunesTrack]:
            return [track]

    monkeypatch.setattr(history, "ItunesClient", FakeItunesClient)
    source = tmp_path / "setlists.json"
    source.write_text(
        json.dumps([asdict(chart_setlist([ChartRow("천상연(웹툰 OST)", "이창섭")]))]),
        encoding="utf-8",
    )
    for origin in ["chart", "channel", "artist"]:
        calls.clear()
        out = tmp_path / origin
        history.main(["resolve", "--setlists", str(source), "--out", str(out), "--origin", origin])
        summary = json.loads(capsys.readouterr().out)
        rows = TypeAdapter(list[dict[str, JsonValue]]).validate_json((out / "resolved.json").read_bytes())
        lines = TypeAdapter(list[dict[str, JsonValue]]).validate_json((out / "lines.json").read_bytes())
        if origin == "chart":
            assert summary == {
                "artist": int(not title_only),
                "title": int(title_only),
                "not_song": 0,
                "unresolved": 0,
                "resolved": 1,
            }
            assert len(rows) == 1
            assert (rows[0]["song_id"], rows[0]["origin"], rows[0]["match"]) == (
                "it1",
                "chart",
                "title" if title_only else "artist",
            )
            assert lines[0]["song_id"] == "it1"
            assert calls
        else:
            assert summary == {"artist": 0, "title": 0, "not_song": 1, "unresolved": 0, "resolved": 0}
            assert rows == [] and lines[0]["song_id"] is None
            assert calls == []


@pytest.mark.parametrize("with_tj", [False, True])
def test_charts_cli_default_dependencies_use_existing_http_client(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    with_tj: bool,
) -> None:
    real_client = httpx.Client
    calls: list[httpx.Request] = []
    sleeps: list[float] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert request.headers["User-Agent"] == USER_AGENT
        if request.method == "POST":
            assert str(request.url) == TJ_CHART_URL
            assert b"chartType=TOP" in request.content
            assert b"searchStartDate=2024-01-01" in request.content
            assert b"searchEndDate=2024-01-31" in request.content
            return httpx.Response(
                200,
                json={
                    "resultCode": "99",
                    "resultData": {
                        "items": [
                            {"indexTitle": "곡", "indexSong": "가수"},
                        ]
                    },
                },
            )
        if str(request.url) == CHART_URL:
            return httpx.Response(200, json={"feed": {"updated": "fixture", "results": [{"id": "1"}]}})
        if str(request.url).startswith(LOOKUP_URL):
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "wrapperType": "track",
                            "trackId": 1,
                            "trackName": "곡",
                            "artistName": "가수",
                            "artistId": 7,
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            text='<span title="곡" class="tit">곡</span><span title="가수" class="tit mo-art">가수</span>',
        )

    def factory(*, headers: dict[str, str]) -> httpx.Client:
        return real_client(headers=headers, transport=httpx.MockTransport(handler))

    monkeypatch.setattr(history.httpx, "Client", factory)
    monkeypatch.setattr(history.time, "sleep", sleeps.append)
    if with_tj:
        history.main(["charts", "--out", str(tmp_path), "--tj-from", "2024-01"], today=date(2024, 2, 15))
    else:
        history.main(["charts", "--out", str(tmp_path), "--tj-from", "9999-12"])
    offset = 3 if with_tj else 0
    assert len(calls) == 6 + offset
    assert all(str(request.url).startswith(KY_CHART_URL) for request in calls[offset : offset + 4])
    assert sleeps.count(1.2) == 5 + offset
    assert all(seconds >= 1.2 for seconds in sleeps)
    assert json.loads(capsys.readouterr().out) == {"tj": offset, "ky": 4, "itunes": 1, "unique": 1}


def test_charts_cli_rejects_invalid_first_month(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit, match="2"):
        history.main(["charts", "--out", str(tmp_path), "--tj-from", "2024-13"])
    assert "--tj-from" in capsys.readouterr().err
