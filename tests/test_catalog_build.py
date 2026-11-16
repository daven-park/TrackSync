import pytest

from setlister.catalog.build import stream_songs

pytestmark = pytest.mark.unit

# The 017 manifest's shape: per video a song pattern and the chapters whose original length was (not) found.
MANIFEST = {
    "videos": [
        {
            "id": "A",
            "rules": {"song_pattern": r"^(?P<artist>[^|]+?) - (?P<title>[^|]+?)(?: \|.*)?$"},
            "durations": {
                "도경수(D.O.) - Popcorn": 181.0,
                "도경수(D.O.) - Popcorn / -1key": 181.0,  # the same song a key lower
                "YENA (최예나) - 캐치 캐치 | A/S": 200.0,
                "마무리": 1.0,  # talk: does not match the song pattern
            },
            "durationsNotFound": ["NAO(나오) - Bad blood"],
        },
        {
            "id": "C",
            "rules": {"song_pattern": "(?!)"},  # a video without song chapters
            "durations": {"새벽 저챗": 1.0},
        },
        {
            "id": "D",
            "rules": {"song_pattern": r"^(?:PJX 3인 싱크룸|앵콜) \| \S+ (?P<title>.+?) - (?P<artist>.+)$"},
            "durations": {
                "PJX 3인 싱크룸 | 💛🩷 Make Up (Feat. Crush) - 샘김": 207.5,
                "앵콜 | 👽👽👽 Rain Drop - 아이유": 227.4,
                "PJX 3인 싱크룸 | 💙 Popcorn - 도경수(D.O.)": 181.0,  # sung in another video too
            },
            "durationsNotFound": ["앵콜 | 💛 Missing Song - 누군가"],
        },
    ]
}


def test_stream_songs_parses_song_chapters_in_order_once():
    assert stream_songs(MANIFEST) == [
        ("도경수(D.O.)", "Popcorn"),
        ("YENA (최예나)", "캐치 캐치"),
        ("NAO(나오)", "Bad blood"),
        ("샘김", "Make Up (Feat. Crush)"),
        ("아이유", "Rain Drop"),
        ("누군가", "Missing Song"),
    ]
