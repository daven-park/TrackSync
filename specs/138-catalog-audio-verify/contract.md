# 138 계약

## 1. 해석 줄 기록 (`src/setlister/recognition/history.py` `_resolve`)

`args.out / "lines.json"` — 셋리스트(`CollectedSetlist`) 순서·줄 순서대로 한 줄씩:

```json
[{"video_id": "KiG6asLfoJ8", "seconds": 938, "next_seconds": 1188, "raw": "내 이름 맑음 - 뇨롱이", "song_id": "it1769572156", "match": "title"}]
```

- `next_seconds`: 같은 셋리스트의 다음 줄 시각, 마지막 줄은 `null`.
- 곡명 아닌 줄·못 찾은 줄은 `song_id`·`match`가 `null`.
- 같은 원문이 여러 번 나오면 줄마다 남긴다(해석 결과는 원문당 한 번 — 지금처럼 캐시해도 된다).

## 2. 검증 규칙 (`src/setlister/recognition/verify.py` 새 파일)

```python
SPAN_LEAD_SECONDS = 15.0
SPAN_MAX_SECONDS = 300.0
WINDOW_SECONDS = 20.0
WINDOW_HOP_SECONDS = 10.0
VERIFIED_SCORE = 0.70
KEEP_SCORE = 0.50
REPLACE_SCORE = 0.80
MAX_ALTERNATIVES = 12


class Verdict(StrEnum):
    VERIFIED = "verified"
    UNCLEAR = "unclear"
    WRONG = "wrong"
    SKIPPED = "skipped"  # 검증할 줄이 없거나 오디오를 못 받음


def span_for(seconds: float, next_seconds: float | None) -> tuple[float, float]:
    """(시작, 길이). 시작 = max(0, seconds - 15). 길이 = min(300, (next_seconds 또는 seconds + 300) - 시작)."""


def window_starts(length: float) -> list[tuple[float, float]]:
    """구간 안 (시작, 끝) 20초 창, 10초 간격: [(0,20), (10,30), …] 중 끝 <= length. 길이 < 20이면 [(0, length)]."""


def best_score(queries: npt.NDArray[np.float32], references: npt.NDArray[np.float32]) -> float:
    """둘 다 normalized(recognition.clews.normalized) 뒤 (queries @ references.T).max()."""


def judge(scores: Sequence[float]) -> Verdict:
    """빈 목록 SKIPPED, max >= 0.70 VERIFIED, max >= 0.50 UNCLEAR, 아니면 WRONG."""


def pick_replacement(scored: Sequence[tuple[ResolvedSong, float]]) -> tuple[ResolvedSong, float] | None:
    """점수 최고 곡이 0.80 이상이면 그 곡(동점이면 먼저 온 것), 아니면 None."""


def alternatives(titles: Sequence[str], client: TrackSource, exclude_id: int) -> list[ResolvedSong]:
    """titles 앞 2개로 search_tracks(미국), trackId 중복 제거. core_title이 titles 중 하나와 같고 previewUrl이 문자열이며
    trackId != exclude_id인 곡을 순서대로 최대 12개. lookup_tracks(KR)로 한국 이름(ItunesError면 미국 이름).
    ResolvedSong(..., match="audio", us_title=미국, us_artist=미국)."""
```

- `ResolvedSong.match`(137, `catalog/resolve.py`)의 Literal에 `"audio"`를 더한다.
- `TrackSource`는 137의 `catalog.resolve.TrackSource`를 쓴다.

## 3. 검증 CLI (`history verify`)

```
history verify --setlists SETLISTS --lines LINES --resolved RESOLVED --base BUNDLE
               --audio-dir DIR --out OUT [--all] [--yt-dlp-arg ARG ...]
```

1. `--all`이 없으면 `match == "title"` 곡만, 있으면 모든 곡. 곡마다 그 곡을 고른 `lines.json` 줄들.
2. 영상마다 방송 오디오를 `DIR/<video_id>.*`로 한 번만 받는다(있으면 다시 받지 않음):
   `yt-dlp -f "bestaudio[ext=m4a]/bestaudio" -o "DIR/<video_id>.%(ext)s" [--yt-dlp-arg …] -- https://www.youtube.com/watch?v=<video_id>`.
   실패하면 그 영상의 줄은 점수 없이 둔다(경고 로그, 곡은 다른 줄로 판정, 줄이 하나도 없으면 SKIPPED).
3. 줄마다 `span_for` → ffmpeg로 그 구간을 22050Hz 모노 wav로 자르고 `window_starts`로 임베딩(`load_embed(base)`).
4. 곡 미리듣기 벡터: 기존 `_download`·`_decode`·`extend.preview_windows`로 임베딩(빌드와 같은 방식).
5. `judge(줄 점수들)`. WRONG이면 `alternatives(song_names(title) + [us_title], client, id)`의 미리듣기 벡터를 같은 줄들과 비교해 `pick_replacement`.
6. 출력:
   - `verified.json`: 입력 순서대로 — VERIFIED·UNCLEAR·SKIPPED는 그대로, WRONG은 대체 곡(`match="audio"`) 또는 빠짐. 검증 대상이 아닌 곡(`--all` 없을 때 `match="artist"`)도 그대로 둔다.
   - `verify-report.json`: `[{"song_id", "title", "artist", "verdict", "scores": [줄별 점수], "replacement": song_id|null, "replacement_score": float|null}]`.
   - 표준 출력 요약: `{"verified": n, "unclear": n, "replaced": n, "dropped": n, "skipped": n}`.
### 3-1. 실제 실행에서 드러난 견고성 (2026-12-31 수정)

채널 방송 30편 검증이 `ValueError("empty CLEWS window")`로 멈췄다(셋리스트 시각이 방송 끝 근처·밖이라 자른 오디오가 요청 길이보다 짧음). 고친다:

1. **창은 실제 자른 길이로**: ffmpeg로 자른 뒤 wav 길이(`_duration(clip)`)를 읽어 `window_starts(실제 길이)`로 임베딩한다. 실제 길이가 1초 미만이면 그 줄은 점수 없이 건너뛴다(경고 로그 `"검증 구간이 너무 짧아 건너뜁니다: %s %s"` — 영상 id, 시각).
2. **받는 중이던 파일은 쓰지 않는다**: `DIR/<video_id>.*` 중 이름이 `.part`·`.ytdl`·`.temp.`를 포함하거나 크기가 0인 파일은 기존 오디오로 보지 않는다.
3. **곡 미리듣기 실패는 그 곡만 건너뛴다**: 검증할 곡의 미리듣기 받기·임베딩이 실패하면 그 곡은 `skipped`(점수 빈 목록)로 두고 계속한다. 대체 후보 하나가 실패하면 그 후보만 뺀다. `alternatives`가 `ItunesError`를 내면 대체 후보 없음으로 본다.

- 다운로드·ffmpeg·임베딩·iTunes는 CLI 함수 인자로 주입 가능하게 만든다(테스트는 가짜). 기본값은 실제 구현.
