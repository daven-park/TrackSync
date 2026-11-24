"""Text search suggestions never supply musical ground truth."""

import pytest

from setlister.catalog.models import CatalogEntry, CatalogOrigin
from setlister.pipeline.review_search import SearchMatchKind, search_review_catalog

pytestmark = pytest.mark.unit


def entry(song_id: str, title: str, artist: str = "Shawn Mendes") -> CatalogEntry:
    return CatalogEntry(
        song_id=song_id,
        title=title,
        artist=artist,
        itunes_track_id=1,
        duration_seconds=120,
        origin=CatalogOrigin.SEED,
    )


@pytest.mark.parametrize(
    ("query", "expected", "kind"),
    [
        ("senorita", ["duet", "live"], SearchMatchKind.TEXT),
        ("ＳＥＮＯＲＩＴＡ Shawn Mendes, Camila Cabello", ["duet"], SearchMatchKind.TEXT),
        ("cabello señorita", ["duet"], SearchMatchKind.TEXT),
        ("camila, senor", ["duet"], SearchMatchKind.TEXT),
        ("There's Noting Holdin' Me Back Shawn Mendes", ["nothing"], SearchMatchKind.SPELLING),
        ("hothing shawn", ["nothing"], SearchMatchKind.SPELLING),
        ("nothings shawn", ["nothing"], SearchMatchKind.SPELLING),
        ("nothin shawn", ["nothing"], SearchMatchKind.TEXT),
        ("nothign shawn", [], None),
        ("noting mendex", [], None),
        ("not shawn", ["nothing"], SearchMatchKind.TEXT),
        ("nox shawn", [], None),
        ("선오리타", [], None),
        ("들었다_놨다 데이브레이크", ["korean"], SearchMatchKind.TEXT),
        ("놨다 들었다", ["korean"], SearchMatchKind.TEXT),
        ("Live", ["live"], SearchMatchKind.TEXT),
        ("live Camila", [], None),
        ("1999", ["year"], SearchMatchKind.TEXT),
        ("1998", [], None),
        ("----&&", [], None),
        ("unknown song", [], None),
    ],
)
def test_search_handles_spelling_without_changing_identity(
    query: str, expected: list[str], kind: SearchMatchKind | None
) -> None:
    catalog = [
        entry("duet", "Señorita", "Shawn Mendes & Camila Cabello"),
        entry("nothing", "There's Nothing Holdin' Me Back"),
        entry("korean", "들었다 놨다", "데이브레이크"),
        entry("live", "Señorita (Live)", "Other Artist"),
        entry("year", "1999", "Numeric Artist"),
    ]
    before = [song.model_dump() for song in catalog]
    result = search_review_catalog(catalog, query)
    assert result.query == query and result.metadata_only is True
    assert result.total == len(expected)
    assert [match.song_id for match in result.matches] == expected
    for match in result.matches:
        original = next(song for song in catalog if song.song_id == match.song_id)
        assert (match.title, match.artist) == (original.title, original.artist)
        assert match.match_kind == kind
        assert set(match.model_dump()) == {"song_id", "title", "artist", "match_kind"}
    assert [song.model_dump() for song in catalog] == before


def test_search_preserves_limits_order_and_validation() -> None:
    catalog = [entry("fuzzy", "Noting"), entry("exact", "Nothing"), entry("other", "Nothing", "Other")]
    result = search_review_catalog(catalog, "nothing", 2)
    assert result.total == 3
    assert [m.song_id for m in result.matches] == ["exact", "other"]
    assert [m.song_id for m in search_review_catalog(catalog, "nothing").matches] == [
        "exact",
        "other",
        "fuzzy",
    ]
    assert search_review_catalog(catalog, "nothing other").total == 1
    many = [entry(str(i), "Nothing") for i in range(65)]
    for query in ("", "   ", "nothing"):
        page = search_review_catalog(many, query)
        assert page.total == 65 and len(page.matches) == 60
        assert [m.song_id for m in page.matches] == [str(i) for i in range(60)]
    assert search_review_catalog([], "anything").total == 0
    for query, limit, message in [
        ("x" * 201, 60, "검색어는 200자 이내로 입력해 주세요."),
        ("", 0, "검색 표시 수는 1~60이어야 해요."),
        ("", 61, "검색 표시 수는 1~60이어야 해요."),
    ]:
        with pytest.raises(ValueError, match=message):
            search_review_catalog(catalog, query, limit)
    assert search_review_catalog(catalog, "x" * 200).total == 0
