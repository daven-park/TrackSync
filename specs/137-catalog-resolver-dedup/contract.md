# 137 계약

## 1. 이름 나누기·곡명 아닌 줄 (`src/setlister/catalog/setlist.py`)

```python
NOT_SONG = re.compile(r"\b(?:OP|ED|OST)\b|오프닝|엔딩", re.IGNORECASE)


def song_names(text: str) -> list[str]:
    """(feat. …)를 빼고, 괄호 밖 이름 다음에 괄호 안 이름들을 별칭으로. 빈 값·'.ver'는 뺀다. 순서 유지, 중복 제거."""


def is_not_song(text: str) -> bool:
    """줄 원문(raw)에 NOT_SONG이 있으면 True."""
```

| 입력 | `song_names` |
|---|---|
| `"TVXQ(동방신기)"` | `["TVXQ", "동방신기"]` |
| `"삼촌 (Feat. 이적)"` | `["삼촌"]` |
| `"Brave Heart(디지몬어드벤처OST)"` | `["Brave Heart", "디지몬어드벤처OST"]` |
| `"OHAYO MY NIGHT"` | `["OHAYO MY NIGHT"]` |

- `feat` 판정은 대소문자 무시, `feat.`·`feat`·`Feat.` 모두. `[ … ]` 대괄호는 지운다(별칭으로 쓰지 않는다).
- `is_not_song("Butter-Fly - 모두")` → False(`OP` 등은 단어 경계로만).

## 2. 해석 (`src/setlister/catalog/resolve.py`)

```python
@dataclass(frozen=True)
class ResolvedSong:
    song_id: str
    title: str          # 한국 상점 이름(없으면 미국)
    artist: str         # 한국 상점 이름(없으면 미국)
    itunes_track_id: int
    duration_seconds: float
    preview_url: str
    match: Literal["artist", "title"]
    us_title: str = ""  # 미국 상점 이름(기본값으로 기존 생성자 호환)
    us_artist: str = ""


class TrackSource(Protocol):
    def search_tracks(self, term: str, country: str = "US") -> list[ItunesTrack]: ...
    def lookup_tracks(self, ids: Sequence[int], country: str = "KR") -> list[ItunesTrack]: ...


def attempts(entry: SetlistEntry) -> list[tuple[list[str], list[str]]]:
    """(제목 후보들, 가수 후보들) 시도 순서. 가수 후보가 빈 목록이면 제목만."""


def resolve(entry: SetlistEntry, client: TrackSource) -> ResolvedSong | None:
```

`attempts` 규칙(`entry.raw`가 `is_not_song`이면 호출하지 않는다 — 3절):
1. `entry.artist`가 있으면: `[(song_names(entry.title), song_names(entry.artist)), (song_names(entry.title), [])]`.
2. 아니고 `" - "`가 있으면: `left, rest = raw.split(" - ", 1)`, `right = re.split(r"\s{2,}|\s+-\s+|\s+/\s*", rest)[0].strip()`.
   두 칸 띄움(`\s{2,}`)이 `rest`에 있으면 `fallback = right`, 아니면 `fallback = left`.
   `[(song_names(right), song_names(left)), (song_names(left), song_names(right)), (song_names(fallback), [])]`.
3. 아니면: `[(song_names(entry.title), [])]`.
- 제목 후보가 빈 시도는 뺀다.

`resolve` 규칙 — 시도마다:
1. 검색어 = `[f"{가수} {제목}" for 가수 in 가수들 for 제목 in 제목들] + 제목들`, 앞에서 4개까지. 각 검색어로 `client.search_tracks(term)`(미국), `trackId`로 중복 제거(처음 순서 유지). `ItunesError`는 그 검색어만 건너뛴다.
2. 후보가 있으면 `client.lookup_tracks([ids], country="KR")`로 한국 이름을 얻는다(`ItunesError`면 한국 이름 없음으로 본다).
3. 후보를 순서대로 보고 처음으로 모두 맞는 곡을 받는다:
   - 미국 또는 한국 곡명의 `core_title`이 제목 후보 중 하나의 `core_title`과 같다.
   - `usable(track, 제목들[0])`이고 `previewUrl`이 문자열이다.
   - 가수 후보가 있으면 미국 또는 한국 가수명이 가수 후보 중 하나와 `same_artist`.
4. 받으면 `ResolvedSong(f"it{id}", 한국곡명 or 미국곡명, 한국가수 or 미국가수, id, trackTimeMillis/1000, previewUrl, "artist" if 가수 후보 else "title", 미국곡명, 미국가수)`.
- 모든 시도에서 못 받으면 `None`.
- 기존 `candidates`·`FindTrack`은 지운다(이 모듈 밖에서 쓰지 않는다 — `history.py`는 3절대로 바꾼다).

## 2-1. 해석 규칙 수정 (2026-12-30, T5 비교에서 발견)

129 셋리스트로 비교했더니 가수 확인이 61 → 35줄로 줄고 엉뚱한 곡(TWICE → Little Dragon, 거북이 → DAVICHI)이 다시 들어왔다. 고친다:

1. **하이픈 우선**: `entry.raw`에 `" - "`가 있으면 괄호(`entry.artist`)보다 하이픈 규칙을 먼저 쓴다. 하이픈이 없을 때만 `entry.artist` 규칙.
2. **붙은 부른 사람 이름**: 하이픈 오른쪽 `right`를 제목으로 쓸 때, 두 칸 띄움이 없으면 `right`와 `right.rsplit(" ", 1)[0]`(마지막 단어를 뺀 것, 단어가 하나면 생략) **둘 다** 제목 후보로 넣는다(`song_names`를 각각 적용해 이어 붙이고 중복 제거).
3. **제목만 찾기는 셋리스트 형식으로**: `attempts(entry, title_side)`의 둘째 인자 `title_side: Literal["left", "right"] | None`.
   - `None`이면 가수 확인 시도만 돌려준다(제목만 시도 없음).
   - `"left"`/`"right"`면 가수 확인 시도 뒤에 그쪽을 제목으로 한 제목만 시도(`(제목 후보들, [])`)를 더한다. 하이픈 없는 줄은 `entry.title`.
   - `resolve(entry, client, title_side=None)`도 같은 인자를 받는다.
4. 2절의 `fallback`(두 칸 띄움으로 고르기)은 지운다.

## 3-1. 해석 CLI 두 단계 (`history.py _resolve`, 3절에 더함)

1. 1단계: 모든 줄을 `resolve(entry, client, title_side=None)`(가수 확인만).
2. 셋리스트마다 형식을 정한다: 1단계에서 받아들인 줄 중 가수가 하이픈 **왼쪽**이었던 줄 수(`artist_left`)와 **오른쪽**이었던 줄 수(`artist_right`)를 센다
   (`ResolvedSong`에 어느 쪽이었는지 남기지 않으므로, `resolve`가 돌려준 곡이 어느 시도에서 나왔는지 알 수 있게 `resolve_with_side(...) -> tuple[ResolvedSong, Literal["left", "right", "paren", "title"]] | None`을 `resolve.py`에 두고 `resolve`는 그것을 감싼다).
   `artist_left > artist_right`면 그 셋리스트의 제목 쪽은 `"right"`, 아니면 `"left"`.
3. 2단계: 1단계에서 못 찾은 줄(곡명 아닌 줄 제외)만 `resolve(entry, client, title_side=그 셋리스트의 제목 쪽)`.
- 같은 원문이 여러 셋리스트에 있으면 처음 나온 셋리스트의 형식을 쓴다.

## 3. 해석 CLI (`src/setlister/recognition/history.py` `_resolve`)

- 줄마다 `is_not_song(entry.raw)`면 해석하지 않고 `not_song`으로 센다.
- `resolve(entry, client)`(client는 기존 `ItunesClient`).
- `resolved.json` 항목: `asdict(song)` + `"count"`(지금과 같음) → `us_title`·`us_artist`·`match`가 함께 나온다.
- 요약 출력: `{"artist": n, "title": n, "not_song": n, "unresolved": n, "resolved": 고유 곡 수}`(지금의 `resolved`·`unresolved` 키는 유지).

## 4. 중복 곡 검사 (`src/setlister/recognition/extend.py` `build_bundle`)

기존 항목(`base` catalog.json)과 이번에 더하는 곡을 같은 규칙으로 본다. 곡을 하나씩 볼 때:

| 순서 | 조건 | 이유 이름 |
|---|---|---|
| 1 | `itunes_track_id`가 이미 있음 | `same_id` |
| 2 | `song_key(artist, title)` 또는 `song_key(us_artist, us_title)`(값이 있을 때)가 이미 있음 | `same_song` |
| 3 | `core_title(title)`(또는 `us_title`)이 같은 기존 곡 중 `same_artist`인 가수가 있음 | `same_song` |

- 걸리면 더하지 않는다. 안 걸리면 더하고, 그 곡의 번호·키·(core_title → 가수) 정보를 "이미 있음" 쪽에 넣어 뒤에 오는 곡과도 비교한다.
- 같은 제목이라도 가수가 다르면 더한다(리메이크).
- `BuildReport`: `skipped_existing`(지금 필드, `same_id`만)는 그대로 두고 `skipped_same_song: list[str]`(곡 id)을 마지막 필드로 더한다(기본값 없이 — 생성하는 곳은 `build_bundle` 하나).
- 기존 항목끼리 겹치는 것은 지우지 않는다(069·129 번들의 기존 항목은 그대로).
- `history build` 출력 JSON에 `skipped_same_song`이 나온다(`asdict` 그대로).
