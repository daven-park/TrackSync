from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from html import unescape

from pydantic import JsonValue, TypeAdapter

from setlister.catalog.collect import CollectedSetlist
from setlister.catalog.setlist import SetlistEntry

TJ_CHART_URL = "https://www.tjmedia.com/legacy/api/topAndHot100"
TJ_GENRES = ("1", "2", "3")
KY_CHART_URL = "https://kysing.kr/popular/"
KY_PERIODS = ("", "w", "m", "y")
REQUEST_INTERVAL_SECONDS = 1.2

_KY_PAIR = re.compile(
    r'<span\b(?=[^>]*\bclass="tit")[^>]*\btitle="([^"]*)"[^>]*>[^<]*</span>\s*'
    r'<span\b(?=[^>]*\bclass="tit mo-art")[^>]*\btitle="([^"]*)"[^>]*>[^<]*</span>',
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ChartRow:
    title: str
    artist: str


def tj_chart_rows(body: bytes) -> list[ChartRow]:
    response = TypeAdapter(dict[str, JsonValue]).validate_json(body)
    if response["resultCode"] != "99":
        return []
    data = TypeAdapter(dict[str, JsonValue]).validate_python(response["resultData"])
    items = TypeAdapter(list[dict[str, JsonValue]]).validate_python(data["items"])
    return [
        ChartRow(
            TypeAdapter(str).validate_python(item["indexTitle"]).replace("\u200b", "").strip(),
            TypeAdapter(str).validate_python(item["indexSong"]).replace("\u200b", "").strip(),
        )
        for item in items
    ]


def ky_chart_rows(html: str) -> list[ChartRow]:
    return [
        ChartRow(unescape(title).strip(), unescape(artist).strip())
        for title, artist in _KY_PAIR.findall(html)
    ]


def month_ranges(first: date, today: date) -> list[tuple[str, str]]:
    start = first.replace(day=1)
    end = today.replace(day=1)
    ranges: list[tuple[str, str]] = []
    while start < end:
        next_month = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
        ranges.append((start.isoformat(), (next_month - timedelta(days=1)).isoformat()))
        start = next_month
    return ranges


def chart_setlist(rows: Sequence[ChartRow], video_id: str = "charts") -> CollectedSetlist:
    entries = [
        SetlistEntry(index, row.title, row.artist, f"{row.title}({row.artist})")
        for index, row in enumerate(dict.fromkeys(rows))
    ]
    return CollectedSetlist(video_id, None, "chart", entries)
