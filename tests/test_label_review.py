import copy

import pytest

from setlister.pipeline.label_review import ReviewChapter, ReviewDocument, validate_review

pytestmark = pytest.mark.unit

PACKET_SHA = "a" * 64


def review_payload() -> dict[str, object]:
    spans = [
        {
            "start": 0,
            "end": 20,
            "kind": "singing",
            "target": "catalog_song",
            "expected_song_id": "song-a",
            "evidence": "heard song-a",
        },
        {
            "start": 20,
            "end": 40,
            "kind": "singing",
            "target": "out_of_catalog",
            "expected_song_id": None,
            "title": "Other song",
            "artist": "Other artist",
            "evidence": "heard other song; checked frozen catalog",
        },
        {
            "start": 40,
            "end": 60,
            "kind": "talk",
            "target": "not_applicable",
            "expected_song_id": None,
            "evidence": "spoken conversation",
        },
        {
            "start": 60,
            "end": 70,
            "kind": "bgm",
            "target": "not_applicable",
            "expected_song_id": None,
            "evidence": "instrumental background",
        },
        {
            "start": 70,
            "end": 80,
            "kind": "uncertain",
            "target": "unresolved",
            "expected_song_id": None,
            "evidence": "ambiguous humming",
        },
        {
            "start": 80,
            "end": 100,
            "kind": "singing",
            "target": "unresolved",
            "expected_song_id": None,
            "evidence": "singing audible; song unknown",
        },
    ]
    return {
        "schema_version": 1,
        "packet_sha256": PACKET_SHA,
        "reviewer": "synthetic-reviewer",
        "reviewed_at": "2026-11-18T00:00:00+09:00",
        "listened_independently": True,
        "predictions_seen": False,
        "chapters": [
            {"video_id": "demo-video", "chapter_index": 0, "reviewed": True, "spans": spans},
        ],
    }


def test_review_digest_preserves_explicit_none_and_uncertainty() -> None:
    chapter = ReviewChapter(video_id="demo-video", chapter_index=0, start=0, end=100, title="demo")
    review = ReviewDocument.model_validate(review_payload())
    result = validate_review(review, PACKET_SHA, [chapter], {"song-a"})
    assert len(result) == 64
    assert (
        validate_review(
            ReviewDocument.model_validate_json(review.model_dump_json()), PACKET_SHA, [chapter], {"song-a"}
        )
        == result
    )
    assert review.chapters[0].spans[1].expected_song_id is None
    assert review.chapters[0].spans[1].target != review.chapters[0].spans[4].target
    changed = review.model_copy(update={"reviewer": "another-reviewer"})
    assert validate_review(changed, PACKET_SHA, [chapter], {"song-a"}) != result


@pytest.mark.parametrize(
    "case",
    [
        "packet",
        "no_attestation",
        "predictions",
        "blank_reviewer",
        "naive_time",
        "missing_label",
        "empty",
        "duplicate",
        "wrong_chapter",
        "unreviewed",
        "no_spans",
        "gap",
        "overlap",
        "reversed",
        "overflow",
        "incomplete_end",
        "negative_time",
        "nonfinite",
        "unknown_id",
        "catalog_null",
        "singing_target",
        "outside_id",
        "outside_title",
        "outside_artist",
        "unresolved_id",
        "uncertain_target",
        "uncertain_id",
        "talk_target",
        "talk_id",
        "no_expected_chapters",
        "duplicate_expected_chapters",
    ],
)
def test_review_rejects_incomplete_or_biased_labels(case: str) -> None:
    payload = copy.deepcopy(review_payload())
    chapters = payload["chapters"]
    assert isinstance(chapters, list)
    spans = chapters[0]["spans"]
    expected = [ReviewChapter(video_id="demo-video", chapter_index=0, start=0, end=100, title="demo")]
    match case:
        case "packet":
            payload["packet_sha256"] = "b" * 64
        case "no_attestation":
            payload["listened_independently"] = False
        case "predictions":
            payload["predictions_seen"] = True
        case "blank_reviewer":
            payload["reviewer"] = "  "
        case "naive_time":
            payload["reviewed_at"] = "2026-11-18T00:00:00"
        case "missing_label":
            del spans[0]["expected_song_id"]
        case "empty":
            chapters.clear()
        case "duplicate":
            chapters.append(copy.deepcopy(chapters[0]))
        case "wrong_chapter":
            chapters[0]["chapter_index"] = 2
        case "unreviewed":
            chapters[0]["reviewed"] = False
        case "no_spans":
            spans.clear()
        case "gap":
            spans[1]["start"] = 21
        case "overlap":
            spans[1]["start"] = 19
        case "reversed":
            spans[1]["end"] = 19
        case "overflow":
            spans[-1]["end"] = 101
        case "incomplete_end":
            spans[-1]["end"] = 99
        case "negative_time":
            spans[0]["start"] = -1
        case "nonfinite":
            spans[0]["start"] = float("nan")
        case "unknown_id":
            spans[0]["expected_song_id"] = "not-in-catalog"
        case "catalog_null":
            spans[0]["expected_song_id"] = None
        case "singing_target":
            spans[0]["target"] = "not_applicable"
        case "outside_id":
            spans[1]["expected_song_id"] = "song-a"
        case "outside_title":
            spans[1]["title"] = " "
        case "outside_artist":
            spans[1]["artist"] = " "
        case "unresolved_id":
            spans[-1]["expected_song_id"] = "song-a"
        case "uncertain_target":
            spans[4]["target"] = "not_applicable"
        case "uncertain_id":
            spans[4]["expected_song_id"] = "song-a"
        case "talk_target":
            spans[2]["target"] = "catalog_song"
        case "talk_id":
            spans[2]["expected_song_id"] = "song-a"
        case "no_expected_chapters":
            expected.clear()
        case "duplicate_expected_chapters":
            expected.append(expected[0])
    with pytest.raises(ValueError):
        validate_review(ReviewDocument.model_validate(payload), PACKET_SHA, expected, {"song-a"})
