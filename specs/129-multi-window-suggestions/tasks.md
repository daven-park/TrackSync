# 129 태스크

공통 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && PYTHONUTF8=1 uv run pytest -q` (커버리지 100%).
Windows는 `PYTHONUTF8=1` 필수. `tests/test_live_tracking_activation.py`·`tests/test_outbox_requeue_open.py`가 전체 실행에서만 실패하면 단독 3번 통과 시 간헐로 본다.
`Any`·`# type: ignore`·`cast` 금지. 문서(`*.md`, `specs/`, `docs/`) 수정 금지. 새 의존성 금지.
`SongRanker` 프로토콜, `clews.py`, `isolation.py`, `runtime.py`, `ingest/pipeline.py`는 바꾸지 않는다(contract 1절).

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T1 |
| AC-4 | T2 |
| AC-5 | T1 |
| AC-6 | T4 |
| AC-7 | T3 |
| AC-8 | T5 |
| AC-9 | T1~T5 |
| AC-10 | T6 |
| AC-11 | T7 |
| AC-12 | T8 |

### T1 트랙 앞 2분의 20초 창마다 ranker를 부른다

- 담당: Codex
- AC: AC-1, AC-2, AC-3, AC-5
- 테스트: unit — tests/test_recognition_candidates.py — `test_windows_cover_the_first_two_minutes_of_a_track`(parametrize: 트랙 끝 `t+300` → offset 6개, `t+70` → 3개(0·20·40), `t+15` → 1개, None → 6개; 조각 0~600초, 트랙 시작 100 → contract 1절 표의 값), `test_windows_use_the_chunk_that_ends_last_and_stay_inside_it`(겹치는 두 조각 중 끝이 늦은 조각, 조각 끝이 `t+50`이면 offset 0·20만; 시작 20초를 담는 조각이 없으면 `no_window`), `test_a_failing_window_fails_the_track`(두 번째 창 예외 → `failed`, 저장 없음, 세 번째 창 안 부름, `window_seconds` 2개, 경고 문구 원문 그대로; 모든 창 `[]` → `empty`); tests/test_recognition_service.py — 기존 기대값만 새 규칙에 맞춤(아래 메모)
- 수정 파일: src/setlister/recognition/candidates.py
- 커밋: `feat(recognition): rank the first two minutes of a track in 20-second windows`
- 메모:
  - contract 1절 그대로: `RECOGNITION_SPAN_SECONDS = 120.0`, `WINDOW_OFFSETS = (0.0, 20.0, 40.0, 60.0, 80.0, 100.0)`, `_select_windows(chunks, track) -> list[tuple[Path, float]]`. `_select_window`(단수)는 지운다.
  - 트랙 처리 순서는 contract 1절 1~4번. 창마다 `clock()` 두 번으로 시간을 재고 예외여도 `window_seconds`에 남긴다. 예외면 남은 창을 부르지 않는다.
  - 여러 창의 결과를 합치는 규칙(곡별 최고값 정렬)은 T2에서 한다. 이 태스크에서는 결과 리스트들을 순서대로 이어 붙여 `_top_songs`에 넘겨도 된다(T2가 바꾼다).
  - `FakeRanker`(테스트 48줄)는 `results[start]`로 답한다. 새 테스트에서 창마다 키를 넣는다. `_tracks`에 끝 시각을 줄 수 있게 고친다(예: `ends: Sequence[float | None] | None = None` 키워드). `TrackRecord.end_time`은 nullable float다.
  - **기존 테스트 변경** (새 규칙 때문에 창 수·조각이 바뀜):
    - `test_suggest_saves_distinct_top_k_without_naming`: 조각 (2~32, audio)과 (0~40, other_audio) 중 끝이 늦은 other_audio를 쓴다 → `ranker.calls == [(other_audio, 12.0)]`, FakeRanker 키 `12`.
    - `test_skips_are_counted_by_reason_and_sum_to_candidates`, `test_window_seconds_records_each_ranker_call`: 기존 기대값(호출 목록·스킵 수·`window_seconds`)을 그대로 두기 위해 그 트랙들에 `end_time = start + 15`를 준다(창 1개).
    - 나머지 기존 테스트는 조각 끝이 시작+20초 안이라 창 1개로 그대로 통과한다.
    - `tests/test_recognition_service.py`(fixture 트랙이 40초라 창 2개): `test_finalize_saves_top3_per_candidate_without_naming` 193줄 기대를 `ranker.calls == [10, 30, 100, 120]`로,
      `test_ranker_runs_without_pending_writes` 225줄을 `writes == [0, 1, 2, 3]`로 바꾼다. 호출 중 pending write가 없다는 `write()` 안의 검사와 저장 결과(A·B·C) 검사는 그대로 둔다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T2 창별 결과를 곡별 최고 점수로 합친다

- 담당: Codex
- AC: AC-4
- 테스트: unit — tests/test_recognition_candidates.py — `test_window_results_merge_by_each_song_best_score`(창1 `[A 0.6, B 0.5, C 0.4]`, 창2 `[C 0.9, A 0.7, D 0.3]`, 창3 `[]` → top_k 3 저장 순서 C 0.9, A 0.7, B 0.5; 같은 점수 두 곡은 song_id 오름차순; 같은 곡은 한 번)
- 수정 파일: src/setlister/recognition/candidates.py
- 커밋: `feat(recognition): merge window rankings by each song's best score`
- 메모: contract 1절 `_merge(results: Sequence[list[RankedSong]]) -> list[RankedSong]`, 정렬 키 `(-score, song_id)`, 곡별 최고 점수의 `RankedSong`을 남긴다. `recognize_candidates`는 `_top_songs(_merge(results), policy.top_k)`. 저장 점수는 `list_track_suggestions`의 `score`로 확인한다(기존 `test_suggestions_store_ranker_scores` 방식).
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T3 clews-129 번들 해시를 고정한다

- 담당: Codex
- AC: AC-7
- 테스트: unit — tests/test_recognition_bundle_rules.py — `test_bundle_tables_pin_069_and_127`를 `test_bundle_tables_pin_069_127_and_129`로 바꿔 `list(BUNDLE_HASHES) == ["clews-069", "clews-127", "clews-129"]`, `BUNDLE_HASHES["clews-129"] is CLEWS_129_HASHES`, 129 표는 069와 키 순서가 같고 `references.npz`·`catalog.json` 두 값만 다름(contract 2절 값); `test_verify_named_bundle_picks_the_table_by_name` parametrize에 `"clews-129"` 추가(다른 이름 고르는 줄은 이름별로 다른 표가 되게 고친다); `test_bundle_catalog_sha256`에 `("/opt/tracksync/recognition/clews-129", "29ab684afb83495603c7b9c5bbe5b7bfabe2a2b6e92d0ffdcd1087ac07689c5d")` 추가
- 수정 파일: src/setlister/recognition/bundle.py
- 커밋: `feat(recognition): pin the clews-129 bundle`
- 메모: contract 2절 값 그대로. `CLEWS_127_HASHES` 아래에 `CLEWS_129_HASHES`를 두고 `BUNDLE_HASHES`에 세 번째로 넣는다. `SUGGESTION_CONFIDENCE`는 T4에서 바꾼다(이 태스크에서 건드리지 말 것). `FILE_HASHES`·`CATALOG_SHA256`·`verify_bundle`·`THRESHOLD`는 그대로.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T4 "확신 낮음" 기준을 0.75로 올린다

- 담당: Codex
- AC: AC-6
- 테스트: unit — tests/test_recognition_bundle_rules.py — `test_suggestion_confidence_is_070`을 `test_suggestion_confidence_is_075`로(`== 0.75`, `THRESHOLD`는 그대로 0.5815728306770325); tests/test_api_track_suggestions.py 138줄 parametrize를 `(None, False), (0.5, True), (0.74, True), (SUGGESTION_CONFIDENCE, False), (0.9, False)`로
- 수정 파일: src/setlister/recognition/bundle.py
- 커밋: `feat(api): flag suggestions under 0.75 as low confidence`
- 메모: 값 하나만 바꾼다. 같은 파일 `test_timeline_suggestions_carry_score_and_low_confidence`(점수 0.9·0.7·0.5)의 128줄 `lowConfidence` 기대를 `[False, True, True]`로 바꾼다(0.7 < 0.75). `api/schemas.py`는 이미 `SUGGESTION_CONFIDENCE`를 쓴다. 프런트엔드는 `lowConfidence`만 읽으므로 바꾸지 않는다. `tests/test_recognition_history_eval.py`·`tests/test_tracking_artifacts.py`의 0.70은 다른 값이라 건드리지 않는다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T5 배포: clews-129 우선 선택과 설치 이름

- 담당: Codex
- AC: AC-8
- 테스트: integration — tests/check_recognition_release.sh — contract 4절 검사 항목 전부(`bash tests/check_recognition_release.sh`가 `recognition release checks passed`)
- 수정 파일: deploy/compose.recognition.yaml, deploy/gcp/release-compose.sh, deploy/gcp/install-recognition-bundle.sh, tests/check_recognition_release.sh
- 커밋: `feat(deploy): prefer the clews-129 recognition bundle`
- 메모: contract 4절. 기존 127 검사(65~78줄, 90~98줄)를 본떠 129를 더한다. 사용법 문구 검사(107줄)는 새 문구 `' <staging-dir> [clews-069|clews-127|clews-129]'`로 바꾼다. 셋 다 있을 때 129, 127·069만 있을 때 127(기존 검사 유지). `clews-129` 해시 표는 069 표 순서 그대로 두 줄만 바꾼다. VERIFY는 공통 명령 + `bash tests/check_recognition_release.sh`(Git Bash, docker compose 필요). `tests/check_sqlite_release.sh`는 Windows에서 원래 실패하므로 돌리지 않는다. `production` 가지·다른 오버레이는 건드리지 않는다. 수정 파일이 4개인 이유: 오버레이·선택·설치가 한 동작(129 번들 붙이기)이고 검사 스크립트가 셋을 함께 본다(128-T5와 같다).
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T6 로컬에서 129 규칙으로 2024-09-18 재현

- 담당: Claude
- AC: AC-10
- 테스트: 수동 — `load_suggest_ranker(E:/TrackSync/runtime/verify59/clews-verified)`를 `clews-129` 이름 폴더로 읽고, T1·T2의 `_select_windows`·`_merge` 규칙으로 2024-09-18 트랙 120개(끝 = 트랙 자체 끝)를 돌린다. 기대: 1위 19/21, 0.75 기준 정답 21 / 오답 0
- 수정 파일: specs/129-multi-window-suggestions/spec.md
- 커밋: `docs(spec): record the 129 local reproduction`
- 메모: 측정 스크립트는 저장소 밖(`E:/TrackSync/runtime/verify59/scripts`). 오디오 조각은 실제 분석처럼 600초·15초 겹침으로 나눠 `_select_windows`에 넘긴다.
- [x] 로컬 재현 (2026-12-30: 1위 19/21, 0.75 정답 21 / 오답 0, 창 469개 0.68초/창 — 조각은 방송 전체 1개로 넘김)
- [x] 기록

### T8 MLflow 창 시간 기록이 트랙당 창 1~6개를 받는다

- 담당: Codex
- AC: AC-12
- 테스트: unit — tests/test_tracking_payload.py — `test_recognition_window_accepts_one_to_six_windows_per_attempt`(parametrize: fixture `live_full_facts()`는 ranked 1·empty 1 → 시도 2. `window_seconds` 길이 2·4·12 → `recognition.window_seconds.{p50,p95,max,sum}` 기록(값은 `_percentile`·`math.fsum`으로 계산한 기대값), 길이 1·13 → `{"recognition.window": "inconsistent"}`이고 `_COUNTS` 값은 그대로); `test_max_windows_per_track_matches_window_offsets`(`payload.MAX_WINDOWS_PER_TRACK == len(candidates.WINDOW_OFFSETS) == 6` — 테스트 파일에서만 두 모듈을 import); 기존 `test_recognition_inconsistent_counts`의 `("window_seconds", (), "window")` 경우는 그대로 통과해야 한다
- 수정 파일: src/setlister/tracking/payload.py
- 커밋: `fix(tracking): accept one to six recognition windows per attempted track`
- 메모: contract 1-2절 그대로. `payload.py`는 `setlister.recognition`을 import하지 않는다(`tests/test_recognition_facts.py`가 tracking → recognition 의존을 막는다). 바꿀 곳은 `len(windows) != ranked + skipped["empty"] + skipped["failed"]` 한 줄과 상수 하나. 다른 MissingReason 분기·키 이름·기록 순서는 그대로. 기대값 계산은 기존 `_WINDOW`(테스트 772줄) 방식처럼 숫자로 적는다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T7 Dev 설치·릴리스·확인

- 담당: Claude
- AC: AC-11
- 테스트: 수동 — contract 6절. 백엔드 `ready`·환경값 `.../clews-129`, 컨테이너 안 `verify_named_bundle`·517곡, 새 분석 1건, MLflow `recognition.catalog_sha256 = 29ab684a…`·`window_seconds` 개수·분석 시간
- 수정 파일: specs/129-multi-window-suggestions/spec.md, deploy/README.md
- 커밋: `docs(spec): record 129 Dev rollout`
- 메모: 사용자 승인 뒤에만 VM·Dev를 건드린다. 운영 VM은 건드리지 않는다. 롤백: `clews-129` → `clews-129.off` 후 재릴리스(127로), 코드 롤백은 이전 릴리스.
- [x] 설치·릴리스 (2026-12-30: `6c4d068` Dev 릴리스, 컨테이너 5개 healthy, health 200, 백엔드 `clews-129`·517곡·0.75·창 6개)
- [x] 확인·기록 (2026-12-30: 작업 4 — 4.5시간, 114개 중 113개 추천, catalog `29ab684a…`, 창 시간 기록 누락 발견 → T8. 작업 6 — 45분, `c6d3e5a`, 창 시간 p50 0.82초·max 8.66초 기록 확인)
