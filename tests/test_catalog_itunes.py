import pytest

from setlister.catalog.itunes import is_other_version, song_key, usable
from setlister.catalog.models import ItunesTrack

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("name", "collection", "wanted", "expected"),
    [
        pytest.param("Hype Boy", "NewJeans", "Hype Boy", False, id="plain"),
        pytest.param("Hype Boy (Inst.)", "NewJeans", "Hype Boy", True, id="inst"),
        pytest.param("Hype Boy - Instrumental", "NewJeans", "Hype Boy", True, id="instrumental"),
        pytest.param("Hype Boy (Karaoke Version)", "", "Hype Boy", True, id="karaoke"),
        pytest.param("Hype Boy (MR)", "", "Hype Boy", True, id="mr-as-a-word"),
        pytest.param("Mr. Taxi", "", "Mr. Taxi", False, id="mr-in-the-wanted-title"),
        pytest.param("Smr Song", "", "Smr Song", False, id="mr-inside-a-word-is-not-a-flag"),
        pytest.param("Hype Boy (Remix)", "", "Hype Boy", True, id="remix"),
        pytest.param("Hype Boy (Sped Up)", "", "Hype Boy", True, id="sped-up"),
        pytest.param("Hype Boy", "Hype Boy (Slowed + Reverb) - Single", "Hype Boy", True, id="album-name"),
        pytest.param("Hype Boy (Live)", "", "Hype Boy", True, id="live"),
        pytest.param("Alive", "", "Hype Boy", False, id="live-inside-a-word-is-not-a-flag"),
        pytest.param("Hype Boy (Acoustic Ver.)", "", "Hype Boy", True, id="acoustic-ver"),
        pytest.param("Hype Boy (Acoustic Version)", "", "Hype Boy", True, id="acoustic-version"),
        pytest.param("Hype Boy (Commentary)", "", "Hype Boy", True, id="commentary"),
        pytest.param("Hype Boy 語る", "", "Hype Boy", True, id="cjk-commentary-needs-no-word-boundary"),
        pytest.param("Hype Boy (Remix)", "", "Hype Boy (Remix)", False, id="wanted-has-the-mark-too"),
        pytest.param("Love (Live)", "", "love live", False, id="wanted-title-mentions-live"),
        pytest.param(
            "Hype (Acoustic Version)", "", "Hype (Acoustic Ver.)", False, id="same-mark-spelled-longer"
        ),
    ],
)
def test_is_other_version_flags_versions_the_wanted_title_lacks(name, collection, wanted, expected):
    assert is_other_version(name, collection, wanted) is expected


@pytest.mark.parametrize(
    ("left", "right", "same"),
    [
        pytest.param(("IU", "Good Day"), ("iu", "good day (feat. X)"), True, id="case-and-feat-in-brackets"),
        pytest.param(("BLACKPINK", "Kill This Love"), ("blackpink", "Kill  This  Love!"), True, id="spaces"),
        pytest.param(("IU", "Good Day"), ("IU", "Good Day feat. Someone"), True, id="feat-without-brackets"),
        pytest.param(
            ("YENA (최예나)", "캐치 캐치"), ("yena", "캐치캐치"), True, id="hangul-and-artist-brackets"
        ),
        pytest.param(("Vaundy", "踊り子 (무희)"), ("vaundy", "踊り子"), True, id="kanji-and-kana-kept"),
        pytest.param(("IU", "Good Day"), ("IU", "Palette"), False, id="other-title"),
        pytest.param(("IU", "Good Day"), ("BTS", "Good Day"), False, id="other-artist"),
        pytest.param(("A B", "C"), ("A", "B C"), False, id="artist-title-boundary-is-kept"),
    ],
)
def test_song_key_ignores_case_brackets_and_features(left, right, same):
    assert (song_key(*left) == song_key(*right)) is same


def _track(**fields) -> ItunesTrack:
    base = {
        "trackId": 1,
        "trackName": "Hype Boy",
        "artistName": "NewJeans",
        "artistId": 9,
        "collectionName": "NewJeans 1st EP",
        "trackTimeMillis": 179_000,
        "previewUrl": "https://audio.example/p.m4a",
    }
    return ItunesTrack.model_validate(base | fields)


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        pytest.param({}, True, id="usable"),
        pytest.param({"previewUrl": None}, False, id="no-preview"),
        pytest.param({"trackTimeMillis": 59_999}, False, id="too-short"),
        pytest.param({"trackTimeMillis": 60_000}, True, id="exactly-a-minute"),
        pytest.param({"trackName": "Hype Boy (Inst.)"}, False, id="other-version"),
    ],
)
def test_usable_needs_a_preview_a_minute_and_the_original(fields, expected):
    assert usable(_track(**fields), "Hype Boy") is expected
