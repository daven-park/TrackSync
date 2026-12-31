from __future__ import annotations

import pytest

from setlister.catalog.setlist import SetlistEntry, is_not_song, is_songlike, parse_setlist, song_names
from setlister.catalog.text import core_title, norm, same_artist

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("TVXQ(동방신기)", ["TVXQ", "동방신기"]),
        ("삼촌 (Feat. 이적)", ["삼촌"]),
        ("Brave Heart(디지몬어드벤처OST)", ["Brave Heart", "디지몬어드벤처OST"]),
        ("OHAYO MY NIGHT", ["OHAYO MY NIGHT"]),
        ("[Live] 사랑", ["사랑"]),
        ("A (feat B) (C)", ["A", "C"]),
        (" A (C) (A) (C) () (.ver) ", ["A", "C"]),
        ("장범준.ver (장범준)", ["장범준"]),
        ("A (FEAT. B) [다른 이름] (C)", ["A", "C"]),
        ("(C)", ["C"]),
        ("", []),
        ("[Live] (feat. B) .ver", []),
    ],
)
def test_song_names_split_aliases_and_drop_featuring(text: str, expected: list[str]) -> None:
    assert song_names(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("드래곤볼z OP - 뇨롱이", True),
        ("이누야샤 오프닝", True),
        ("애니 ED", True),
        ("애니 ost", True),
        ("애니 엔딩", True),
        ("Butter-Fly - 모두", False),
        ("HOPE", False),
        ("LOST", False),
        ("디지몬어드벤처OST", False),
        ("", False),
    ],
)
def test_is_not_song_marks_anime_theme_lines(text: str, expected: bool) -> None:
    assert is_not_song(text) is expected


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("17:49 Drama(IU) - 공주님", [SetlistEntry(1069, "Drama", "IU", "Drama(IU) - 공주님")]),
        (
            "01:33:29 아픈 건 딱 질색이니까((여자)아이들) - 공주님",
            [
                SetlistEntry(
                    5609,
                    "아픈 건 딱 질색이니까",
                    "(여자)아이들",
                    "아픈 건 딱 질색이니까((여자)아이들) - 공주님",
                )
            ],
        ),
        (
            "02:18:18 OHAYO MY NIGHT (디핵 외 1명) - 너불",
            [SetlistEntry(8298, "OHAYO MY NIGHT", "디핵", "OHAYO MY NIGHT (디핵 외 1명) - 너불")],
        ),
        (
            "02:24:14 그리워하다(비투비) 김뿡 ★",
            [SetlistEntry(8654, "그리워하다", "비투비", "그리워하다(비투비) 김뿡")],
        ),
        (
            "04:41:10 밤의 여왕 아리아 - 탬기세",
            [SetlistEntry(16870, "밤의 여왕 아리아", None, "밤의 여왕 아리아 - 탬기세")],
        ),
        (
            "05:37:04 고백(장범준.ver) - 김뿡",
            [SetlistEntry(20224, "고백", "장범준", "고백(장범준.ver) - 김뿡")],
        ),
        (
            "1:02:55 Yesterday(블락비) - 너불",
            [SetlistEntry(3775, "Yesterday", "블락비", "Yesterday(블락비) - 너불")],
        ),
        ("안녕하세요 오늘도 감사합니다", []),
    ],
)
def test_parses_every_contract_example(line: str, expected: list[SetlistEntry]) -> None:
    assert parse_setlist(line) == expected


def test_sorts_by_time_and_skips_empty_titles() -> None:
    assert parse_setlist(
        "\n".join(
            [
                "  02:01 늦은 곡 (가수 VER.)  ",
                "00:01 ()",
                "00:02 ★☆♥♡",
                "00:03 (가수)",
                "00:04 - 가수",
                "00:05 첫 곡(외 2명)",
                "00:06 두 번째 곡(.ver)",
                "00:07 세 번째 곡()",
                "00:08 괄호 없는 곡 - 방송자",
                "00:09 짝 없는 곡(가수 - 방송자",
                "00:10 ★ 네 번째 곡 ♡ ( 가수 ) ☆",
                "00:11 제목) (가수)",
                "123:00 세 자리 분은 건너뜀",
                "1:2 잘못된 초",
                "00:00제목 앞 공백 없음",
                "00:01:02:03 네 구간",
            ]
        )
    ) == [
        SetlistEntry(4, "- 가수", None, "- 가수"),
        SetlistEntry(5, "첫 곡", None, "첫 곡(외 2명)"),
        SetlistEntry(6, "두 번째 곡", None, "두 번째 곡(.ver)"),
        SetlistEntry(7, "세 번째 곡", None, "세 번째 곡()"),
        SetlistEntry(8, "괄호 없는 곡", None, "괄호 없는 곡 - 방송자"),
        SetlistEntry(9, "짝 없는 곡(가수", None, "짝 없는 곡(가수 - 방송자"),
        SetlistEntry(10, "네 번째 곡", "가수", "네 번째 곡  ( 가수 )"),
        SetlistEntry(11, "제목)", "가수", "제목) (가수)"),
        SetlistEntry(121, "늦은 곡", "가수", "늦은 곡 (가수 VER.)"),
    ]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("곡(가수) - 부른 사람", True),
        ("가수 - 곡  부른 사람", True),
        ("곡 - 부른 사람", True),
        ("곡(가수)", True),
        ("재미있는 장면", False),
        ("곡()", False),
    ],
)
def test_is_songlike_distinguishes_highlights(raw: str, expected: bool) -> None:
    (entry,) = parse_setlist(f"00:01 {raw}")
    assert entry.raw == raw
    assert is_songlike(entry) is expected


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("거리에서 (feat. ASH ISLAND)", "거리에서"),
        ("To. X", "tox"),
        ("제목 (Feat 가수) [Live] - 버전", "제목"),
        ("제목 [버전] [Live]", "제목"),
        ("제목 (feat. 가수(그룹))", "제목"),
        ("제목 (Live)", "제목live"),
        ("제목 (feat. 가수", "제목feat가수"),
        ("제목 [버전", "제목버전"),
        ("제목 )", "제목"),
        ("제목 ]", "제목"),
        ("", ""),
        ("  ＡＢＣ１２３ 가 나 カタカナ ひらがな 漢字 ♡!", "abc123가나カタカナひらがな漢字"),
    ],
)
def test_core_title_strips_feat_and_tails(title: str, expected: str) -> None:
    assert core_title(title) == expected


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        ("IU", "iu", True),
        ("아이유 IU", "IU", True),
        ("IU", "아이유 IU", True),
        ("(여자)아이들", "여자아이들", True),
        ("가수 A", "가수 B", False),
        ("IU", "아이유", False),
        ("", "IU", False),
        ("IU", "★", False),
        ("", "", False),
    ],
)
def test_same_artist_needs_containment(left: str, right: str, expected: bool) -> None:
    assert same_artist(left, right) is expected
    assert norm(" Ｔｏ． Ｘ! ") == "tox"
