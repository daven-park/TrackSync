# 129 계약

## 1. 여러 창 추천 (`src/setlister/recognition/candidates.py`)

`SongRanker` 프로토콜(`rank(audio, start)`, 20초 창 하나)과 `clews.py`·`isolation.py`·`runtime.py`는 **바꾸지 않는다**.
추천 코드가 창마다 `rank`를 부르고 결과를 합친다. 창마다 Top 3를 곡별 최고값으로 합치면 전체 창의 최고값 Top 3와 같다
(전체 Top 3 안의 곡은 자기 최고 창에서 반드시 그 창의 Top 3 안에 있다).

```python
RECOGNITION_WINDOW_SECONDS = 20.0  # 그대로
RECOGNITION_SPAN_SECONDS = 120.0  # 새 상수
WINDOW_OFFSETS = (0.0, 20.0, 40.0, 60.0, 80.0, 100.0)


def _select_windows(chunks: list[ChunkRecord], track: TrackRecord) -> list[tuple[Path, float]]:
    """트랙 앞 min(트랙 끝, 2분)의 20초 창들. 각 값은 (조각 오디오, 조각 안 offset)."""
```

규칙:
1. 조각 고르기: `status is DONE`, `start_time`·`end_time`이 있음, `start <= t`, `t + 20 <= end`, 파일이 있음(`audio.is_file()`).
   그중 `end_time`이 가장 큰 조각(같으면 목록에서 먼저 나온 것). 없으면 `[]`.
2. `span = min(RECOGNITION_SPAN_SECONDS, chunk_end - t, (track.end_time - t) if track.end_time is not None else RECOGNITION_SPAN_SECONDS)`.
3. offset: `WINDOW_OFFSETS` 중 `o == 0` 이거나 `o + RECOGNITION_WINDOW_SECONDS <= span`인 것, 오름차순.
4. 반환: `[(Path(chunk.audio_path), t - chunk_start + o) for o in offsets]`.

예(조각 0~600초, `t` = 100):

| 트랙 끝 | offset (조각 안) |
|---|---|
| 400 | 100, 120, 140, 160, 180, 200 |
| 170 (길이 70) | 100, 120, 140 |
| 115 (길이 15) | 100 |
| None | 100, 120, 140, 160, 180, 200 |

조각 끝이 `t + 50`이면 offset 0·20(40+20 > 50).

```python
def _merge(results: Sequence[list[RankedSong]]) -> list[RankedSong]:
    """곡별 최고 점수의 RankedSong 하나씩, (-score, song_id) 순."""
```

`recognize_candidates` 트랙 처리 순서:
1. `windows = _select_windows(chunks, track)`; 비면 `no_window` +1, 다음 트랙.
2. 창마다 `t0 = clock()` → `ranker.rank(audio, offset)` → `window_seconds.append(clock() - t0)`(예외여도 남긴다).
   예외면 기존 경고 로그(`"Song recognition failed for track %d"`), `failed` +1, **남은 창은 부르지 않고** 다음 트랙.
3. 모든 창 결과가 `[]`면 `empty` +1.
4. 아니면 `_top_songs(_merge(results), policy.top_k)`를 기존처럼 `save_track_suggestions`로 저장, `ranked` +1, `suggestions_saved` += 개수.

`_select_window`(단수)는 지운다. 통계 모델·MLflow 키는 바꾸지 않는다(`window_seconds`는 이제 창 호출마다 한 값).

### 1-2. MLflow 창 시간 검사 (`src/setlister/tracking/payload.py`, R8)

```python
# before
if len(windows) != ranked + skipped["empty"] + skipped["failed"]:
    missing["recognition.window"] = MissingReason.INCONSISTENT
# after
attempted = ranked + skipped["empty"] + skipped["failed"]
if not attempted <= len(windows) <= MAX_WINDOWS_PER_TRACK * attempted:
    missing["recognition.window"] = MissingReason.INCONSISTENT
```

`MAX_WINDOWS_PER_TRACK = 6`은 `payload.py` 모듈 상수로 둔다(`tracking`은 `recognition`을 import하지 않는다 — `tests/test_recognition_facts.py` 규칙. 값은 `len(candidates.WINDOW_OFFSETS)`와 같아야 하며 테스트가 이를 확인한다). `attempted == 0`이면 `0 <= 0 <= 0`으로 통과해 기존처럼 `()` → `no_values`. 그 밖의 분기·키·`no_values` 순서는 그대로.

## 2. 번들 (`src/setlister/recognition/bundle.py`)

기존 상수·함수는 그대로 두고 더한다:

```python
CLEWS_129_HASHES: Mapping[str, str] = MappingProxyType(
    {
        **FILE_HASHES,  # 같은 키 순서
        "references.npz": "f4ef9d80bc9a130302cf19812bc7b39056f97fca92b218d48de60aa12abf6372",
        "catalog.json": "29ab684afb83495603c7b9c5bbe5b7bfabe2a2b6e92d0ffdcd1087ac07689c5d",
    }
)
BUNDLE_HASHES = MappingProxyType(
    {"clews-069": FILE_HASHES, "clews-127": CLEWS_127_HASHES, "clews-129": CLEWS_129_HASHES}
)
SUGGESTION_CONFIDENCE = 0.75
```

나머지 6개 파일 해시는 069와 같다(로컬 `E:/TrackSync/runtime/verify59/clews-verified/bundle-hashes.json`에서 확인).
`THRESHOLD`(0.5815…)는 연구 스크립트용으로 그대로 둔다.

## 3. "확신 낮음"

`api/schemas.py`는 이미 `score < SUGGESTION_CONFIDENCE`를 쓴다. 값만 0.75가 된다. 화면 문구·role·프런트엔드는 바꾸지 않는다.

## 4. 배포

- `deploy/compose.recognition.yaml` 첫 줄 주석: `# Dev only (specs/123, 128, 129). release-compose.sh adds it with the newest installed bundle.` (나머지 그대로)
- `deploy/gcp/release-compose.sh`(`test` 가지): `for name in clews-129 clews-127 clews-069; do` (본문 그대로). `production` 가지는 그대로.
- `deploy/gcp/install-recognition-bundle.sh`: 사용법 `usage: $0 <staging-dir> [clews-069|clews-127|clews-129]`. `clews-129` 표는 069 표에서
  `references.npz`·`catalog.json` 두 줄만 2절 값으로 바꾼 것(같은 순서). 모르는 이름·인자 0개·3개 이상 → 사용법을 stderr, 종료 2. 그 밖은 그대로.
- `tests/check_recognition_release.sh`: 기존 검사 유지 + `clews-129`만 있을 때 환경값·target `/opt/tracksync/recognition/clews-129`, source `$TRACKSYNC_STATE_DIR/recognition/clews-129`;
  셋 다 있을 때 129; 127·069만 있을 때 127(기존); 설치 `clews-129` + 깨진 staging → 종료 1·대상 없음.

## 5. 로컬 재현 (Claude, AC-10)

`load_suggest_ranker(clews-129)`와 이 스펙의 `_select_windows`·`_merge` 규칙으로 2024-09-18 오디오(`E:/TrackSync/runtime/eval0918`)의
트랙 120개(끝 = 트랙 자체 끝)를 돌려, 13절 측정(1위 19/21, 0.75 정답 21 / 오답 0)과 같은지 본다. 측정 스크립트는 저장소 밖에 둔다.

## 6. Dev 설치 (Claude, AC-11, 승인 뒤)

1. PC → VM 홈: `catalog.json`, `references.npz`(로컬 `E:/TrackSync/runtime/verify59/clews-verified`).
2. VM: staging = `clews-069`의 6개 파일 + 새 2개. `sudo TRACKSYNC_STATE_DIR=/srv/tracksync-state bash deploy/gcp/install-recognition-bundle.sh <staging> clews-129`.
3. 129 커밋으로 수동 릴리스. 확인: 백엔드 환경값 `.../clews-129`, 컨테이너 안 `verify_named_bundle`·517곡, 새 분석 1건, MLflow catalog_sha256·`window_seconds`·분석 시간.
