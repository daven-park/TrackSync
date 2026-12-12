import json
from pathlib import Path

import pytest

from setlister.db.models import SegmentLabel
from setlister.pipeline.segment_eval import Chapter, WeakLabelRules, weak_labels

pytestmark = pytest.mark.unit

MANIFEST = Path(__file__).resolve().parent.parent / "data" / "spike-017" / "manifest.json"

S, T, B = SegmentLabel.SINGING, SegmentLabel.TALK, SegmentLabel.BGM
SONG = "song"  # a song chapter: singing for the original length, minus the margins

# The real chapter titles of the three evaluation videos (specs/017). None = unsure, so it is not graded.
EXPECTED: dict[str, dict[str, SegmentLabel | str | None]] = {
    "A": {
        "방송 시작": None,
        "마이크 ON": None,
        "목풀기 | 🎤 Sweet As Hell - SAAY": S,
        "유람 등장 | 🎤 Sweet As Hell - SAAY": None,
        "게릴라 노래방 START": None,
        "도경수(D.O.) - Popcorn": SONG,
        "도경수(D.O.) - Popcorn / -1key": SONG,
        "YENA (최예나) - 캐치 캐치": SONG,
        "YENA (최예나) - 캐치 캐치 | A/S": SONG,
        "이무진 - 에피소드": SONG,
        "이무진 - 청혼하지 않을 이유를 못 찾았어": SONG,
        "DAY6 (데이식스) - 예뻤어 You Were Beautiful (English ver.) | 세팅 테스트": SONG,
        "DAY6 (데이식스) - 예뻤어 You Were Beautiful (English ver.)": SONG,
        "NAO(나오) - Bad blood": SONG,
        "5SOS - Youngblood": SONG,
        "Shawn Mendes - There's Nothing Holdin' Me Back": SONG,
        "Ed Sheeran - Photograph": SONG,
        "Ed Sheeran - Thinking Out Loud": SONG,
        "Daniel Caesar - Best Part | 휘파람 + 지흔브 리믹스": SONG,
        "장범준 - 노래방에서": SONG,
        "솔리드 - 이밤의 끝을 잡고 | 김조한st": SONG,
        "박화요비 - 이런밤 | 못생긴 효과": SONG,
        "박화요비 - 이런밤": SONG,
        "Adele - Someone Like You": SONG,
        "도경수(D.O.) - Popcorn | 목 풀린 ver.": SONG,
        "조유리 - 이제 안녕!": SONG,
        "015B - 이젠 안녕": SONG,
        "마무리": T,
    },
    "B": {
        "방송 시작": None,
        "마이크 ON": None,
        "유람 등장": T,
        "싱드컵 1위 소감": T,
        "Drowning 곡 선정 후기": T,
        "싱드컵 후기": T,
        "예열 저챗": T,
        "Drowning(드라우닝) Arranged Ver. 【COVER】 최초 공개": B,
        "Drowning(드라우닝) Arranged Ver. 【COVER】 같이 보기": None,
        "굿즈 같이 보기": T,
        "싱드컵 본선곡(Lost Stars) 선곡 과정": T,
        "유람콘 노래방 세팅": T,
        "사운드 체크": None,
        "방송 사고": None,
        "유람콘 노래방 | 👷‍♂️ 적외선 카메라 - 원슈타인": SONG,
        "중간 멘트": T,
        "유람콘 노래방 | 몸매 (Feat. Crush) - 박재범": SONG,
        "유람콘 노래방 | 걘 아니야 Pt.2 - 페노메코": SONG,
        "유람콘 노래방 | Boat - 죠지": SONG,
        "유람콘 노래방 | 흠칫 (Hmm-cheat) - Crush": SONG,
        "유람콘 노래방 | All I Wanna Do × Click Me(Remix ver.) - 박재범, Zion. T (Feat. 에리스)": SONG,
        "유람콘 노래방 | 👷‍♂️ Aqua Man - 빈지노": SONG,
        "유람콘 노래방 | 아마도 그건 - Crush, 로꼬": SONG,
        "마무리 멘트": T,
        "앵콜 | 잊어버리지마 (Feat. 태연) - Crush": SONG,
        "마무리": T,
    },
    "C": {
        "새벽 저챗 — 일상과 시청자 대화": T,
        "숨래방 준비와 노래": None,
        "노래를 마친 뒤 저챗": T,
        "두 번째 숨래방 준비와 노래": None,
        "노래 마무리와 저챗": T,
    },
    # The held-out video (specs/018 R8): a 3-person duet room, only the two closing chapters are talk.
    "D": {
        "방송 시작": None,
        "마이크 ON": None,
        "PJX 3인 등장": None,
        "PJX 3인 싱크룸": None,
        "PJX 3인 싱크룸 | 💛💙(🩷) 可愛くてごめん(귀여워서 미안해) - HoneyWorks": SONG,
        "PJX 3인 싱크룸 | 🩷(💛) 바라봐줘요 - 죠지": SONG,
        "PJX 3인 싱크룸 | 💛💙🩷 몸매 (트로트 ver.) - 박재범": SONG,
        "PJX 3인 싱크룸 | 💛🩷 걘?아니야 Pt.2 - 페노메코": SONG,
        "PJX 3인 싱크룸 | 💙(🎸/🎹) 벚꽃엔딩 - 버스커 버스커": SONG,
        "PJX 3인 싱크룸 | 💛💙🩷(🎸/🎹) 꿈속에 너 (Feat. 전상근) - 에이치코드": SONG,
        "PJX 3인 싱크룸 | 👽👽👽 Rain Drop - 아이유": SONG,
        "PJX 3인 싱크룸 | 💛💙🩷(🎸/🎹) 아기 상어 (발라드 ver.)": None,  # no artist: the length is unknown
        "앵콜 | 👽👽👽(🎸/🎹) 아기 상어": None,
        "마무리": T,
    },
}


@pytest.mark.parametrize("video", sorted(EXPECTED))
def test_manifest_rules_classify_the_real_chapter_titles(video: str) -> None:
    manifest = json.loads(MANIFEST.read_text())
    rules = WeakLabelRules.model_validate(next(v["rules"] for v in manifest["videos"] if v["id"] == video))

    for title, expected in EXPECTED[video].items():
        # Chapters last 400 s and songs 150 s: a song's core is [15, 135], a keyword label spans all 400 s.
        spans = weak_labels([Chapter(start=0, end=400, title=title)], rules, {title: 150.0})

        if expected is None:
            assert spans == [], title
        elif expected == SONG:
            assert [(s.start, s.end, s.label) for s in spans] == [(15, 135, S)], title
        else:
            assert [(s.start, s.end, s.label) for s in spans] == [(0, 400, expected)], title
