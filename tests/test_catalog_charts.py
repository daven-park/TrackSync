from __future__ import annotations

import json
from datetime import date

import pytest
from pydantic import TypeAdapter

from setlister.catalog.charts import (
    ChartRow,
    chart_setlist,
    ky_chart_rows,
    month_ranges,
    tj_chart_rows,
)
from setlister.catalog.collect import CollectedSetlist
from setlister.catalog.setlist import SetlistEntry

pytestmark = pytest.mark.unit


def test_tj_chart_rows_strip_zero_width_spaces() -> None:
    body = json.dumps(
        {
            "resultCode": "99",
            "resultData": {
                "itemsTotalCount": 100,
                "items": [
                    {
                        "rank": "1",
                        "indexTitle": " \u200bDrowning\u200b ",
                        "indexSong": " WOODZ(조승연)\u200b",
                    },
                    {
                        "rank": "2",
                        "indexTitle": "\u200b 사랑\u200b 노래 ",
                        "indexSong": "\t가수\u200b 이름\n",
                    },
                ],
            },
        }
    ).encode("utf-8")
    assert tj_chart_rows(body) == [ChartRow("Drowning", "WOODZ(조승연)"), ChartRow("사랑 노래", "가수 이름")]
    assert tj_chart_rows(b'{"resultCode":"98"}') == []
    assert tj_chart_rows(b'{"resultCode":"99","resultData":{"items":[]}}') == []


def test_ky_chart_rows_pair_title_and_artist() -> None:
    html = """
        <span title="빠진 가수" class="tit mo-art">별도 가수</span>
        <span title="짝 없는 제목" class="tit">별도 제목</span><div>다른 내용</div>
        <span title="꿈꾸던 어른이 되었나요?" class="tit">화면에서 잘린 제목</span>
        <span title="머무르" class="tit mo-art">머무르</span>
        <span class="tit" title="A &amp; B">A &amp; B</span>
        <span class="tit mo-art" title="C &amp; D">C &amp; D</span>
        <span title="&#49324;&#46993; &quot;노래&quot;" class="tit">사랑 노래</span>
        <span title="가수" class="tit mo-art">가수</span>
        <span title="  안동역에서&nbsp; " class="tit">안동역에서</span>
        <span title=" 진성  " class="tit mo-art">진성</span>
        <span title="뒤에 남은 제목" class="tit">남은 제목</span>
    """
    assert ky_chart_rows(html) == [
        ChartRow("꿈꾸던 어른이 되었나요?", "머무르"),
        ChartRow("A & B", "C & D"),
        ChartRow('사랑 "노래"', "가수"),
        ChartRow("안동역에서", "진성"),
    ]
    assert chart_setlist([ChartRow("안동역에서", "진성"), ky_chart_rows(html)[-1]]).entries == [
        SetlistEntry(0, "안동역에서", "진성", "안동역에서(진성)")
    ]
    assert ky_chart_rows("<p>차트 없음</p>") == []


@pytest.mark.parametrize(
    ("first", "today", "expected"),
    [
        (
            date(2024, 1, 1),
            date(2024, 4, 15),
            [
                ("2024-01-01", "2024-01-31"),
                ("2024-02-01", "2024-02-29"),
                ("2024-03-01", "2024-03-31"),
            ],
        ),
        (
            date(2023, 12, 19),
            date(2024, 2, 1),
            [
                ("2023-12-01", "2023-12-31"),
                ("2024-01-01", "2024-01-31"),
            ],
        ),
        (date(2023, 2, 3), date(2023, 3, 25), [("2023-02-01", "2023-02-28")]),
        (date(2024, 4, 1), date(2024, 4, 15), []),
        (date(2024, 5, 1), date(2024, 4, 15), []),
    ],
)
def test_month_ranges_end_last_month(
    first: date,
    today: date,
    expected: list[tuple[str, str]],
) -> None:
    assert month_ranges(first, today) == expected


def test_chart_setlist_deduplicates_rows() -> None:
    rows = [
        ChartRow("곡B", "가수B"),
        ChartRow("곡A", "가수A"),
        ChartRow("곡B", "가수B"),
        ChartRow("곡B", "리메이크 가수"),
    ]
    expected = CollectedSetlist(
        "charts",
        None,
        "chart",
        [
            SetlistEntry(0, "곡B", "가수B", "곡B(가수B)"),
            SetlistEntry(1, "곡A", "가수A", "곡A(가수A)"),
            SetlistEntry(2, "곡B", "리메이크 가수", "곡B(리메이크 가수)"),
        ],
    )
    result = chart_setlist(rows)
    assert result == expected
    assert chart_setlist(rows, video_id="custom") == CollectedSetlist(
        "custom", None, "chart", expected.entries
    )
    assert chart_setlist([]) == CollectedSetlist("charts", None, "chart", [])
    assert (
        TypeAdapter(CollectedSetlist).validate_python(
            {
                "video_id": result.video_id,
                "title": result.title,
                "source": result.source,
                "entries": result.entries,
            }
        )
        == result
    )
