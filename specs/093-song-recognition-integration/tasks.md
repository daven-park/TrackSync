# 093 태스크 (Draft)

## 공통

- VERIFY (백엔드): `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` — 라인·브랜치 100%.
- 백엔드 테스트 파일 맨 위 `pytestmark = pytest.mark.unit`(또는 integration). DB는 `make_engine("sqlite:///:memory:")` + `Base.metadata.create_all`
  (tests/test_local_recognition_pipeline.py:26-30과 같은 방식). 실제 `data/`·번들·GPU를 쓰지 않는다.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 새 의존성 금지(T3 제외, 총괄 지정 후).
- 실측 항목(CPU 벤치마크·069 재임베딩)은 Claude가 로컬에서 따로 돌리고 검증 기록에 남긴다. Codex 태스크의 VERIFY에 넣지 않는다.

| 수용 기준 | 태스크 | 상태 |
| --- | --- | --- |
| AC-1, AC-2, AC-3, AC-4 | T1 | 인계 가능 |
| AC-5 | T2, T3 | T2 인계 가능 · T3 Draft(의존성 Q4) |
| AC-6 | T4 | Draft(Q1·Q4) |
| AC-7 | T5 | Draft(Q2, A 계약) |
| AC-8 | T6 | Draft(Q2, A 계약) |

### T1 정책에 따라 후보를 인식하고 집계한다

- 담당: Codex
- AC: AC-1, AC-2, AC-3, AC-4
- 테스트: unit — `tests/test_recognition_candidates.py`
  - `test_suggest_saves_distinct_top_k_without_naming` — 가짜 순위기가 [A 0.9, A 0.8, B 0.7, C 0.4, D 0.3] 반환, `top_k=3` → 추천 rank 1..3 = A, B, C. title/artist None, method SEGMENT, confidence 그대로. 문턱 무관(contract 1절 SUGGEST).
  - `test_autofill_needs_threshold_and_fills_only_above_it` — `RecognitionPolicy(mode=AUTOFILL)`는 ValueError, `SUGGEST`+threshold도 ValueError. 문턱 0.5에서 1위 0.6 후보만 title/artist·EMBEDDING·confidence None, 0.4 후보는 그대로, 추천 행 0.
  - `test_off_policy_never_calls_ranker` — 기본 `RecognitionPolicy()`와 `ranker=None` 각각에서 순위기 호출 0, 반환 `mode=OFF, model=None, skipped={}, window_seconds=None, candidates=len(후보)`.
  - `test_skips_are_counted_by_reason_and_sum_to_candidates` — 창 없음(FAILED 청크·끝 초과·파일 없음·시작/끝 None 청크), 빈 결과, 예외(경고 로그 1건) 후보를 섞고 다음 후보는 처리됨. `ranked + sum(skipped) == candidates`, `skipped` 키 3개 모두 존재.
  - `test_stats_report_window_seconds_per_ranker_call` — `clock`에 고정 증가 값(예: 0,1.5,1.5,3.75…)을 주고 `window_seconds`가 호출마다의 차이(EMPTY·FAILED 포함, NO_WINDOW 제외)인지, `model`이 순위기의 `model`인지, `suggestions_saved` 행 수가 맞는지.
- 수정 파일: `src/setlister/recognition/__init__.py`, `src/setlister/recognition/candidates.py`, `tests/test_recognition_candidates.py`
- 커밋: `feat(recognition): recognize candidates under an explicit policy`
- 메모:
  - 시그니처·규칙은 contract.md 1절을 그대로 복사한다. 창 선택 로직은 `src/setlister/ingest/pipeline.py:118-135`와 같게 하되 **pipeline.py는 고치지 않는다**(A 소유, T5에서 연결).
  - 순환 import를 피하려고 `RECOGNITION_WINDOW_SECONDS = 20.0`을 candidates.py에 새로 둔다(pipeline.py:42의 같은 값은 T5에서 이 상수로 바꾼다).
  - 저장은 `setlister.tracklist.service.save_track_suggestions(session, track, songs)`를 쓴다. 커밋하지 않는다(`session.flush()`까지만 필요하면 테스트에서).
  - `Song`은 `setlister.catalog.models.Song`. torch·numpy·`setlister.api` import 금지.
  - 예외 로그는 `logger.warning("Song recognition failed for track %d", track.id, exc_info=True)`.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T2 CLEWS 순위기를 장치 설정과 함께 SongRanker로 감싼다 (가짜 임베딩)

- 담당: Codex
- AC: AC-5 (unit 부분)
- 테스트: unit — `tests/test_local_recognition_launcher.py`
  - `test_ranker_returns_ranked_songs_with_model_id` — 기존 `test_frozen_recommender`의 가짜 embed·임시 번들 구성을 재사용. `rank()`가 `RankedSong` 내림차순(최대 5), `model == "clews_raw@045"`.
  - `test_ranker_rejects_invalid_windows` — 길이 가드 밖·shape 불일치·비유한·영벡터면 `[]`.
  - `test_recognizer_and_recommender_keep_their_behaviour` — 기존 `make_recognizer`/`make_recommender` 결과가 바뀌지 않음(확인 테스트일 수 있음).
- 수정 파일: `scripts/local_recognition.py`, `tests/test_local_recognition_launcher.py`
- 커밋: `refactor(recognition): expose the CLEWS ranker as a SongRanker`
- 메모: `_make_ranker`(scripts/local_recognition.py:47-101)를 `ClewsRanker` 클래스로 바꾸고 기존 두 팩토리는 그 위에서 동작. 장치 인자는 아직 넣지 않는다(T3). 점수·문턱 값은 그대로.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T3 CPU 장치로 임베딩한다 — Draft

- 담당: Codex · 선행: 총괄의 `pyproject.toml`·`uv.lock` 담당 지정(nnAudio·einops·omegaconf), Q3 결정
- 테스트: unit — 가짜 torch 모듈 monkeypatch로 `device="cpu"`면 CUDA 단언 없이 로드, `threads` 적용. 실측(Claude): 069 복구 WAV 8개 CPU 재임베딩 vs 저장 GPU raw cosine·순위.
- 수정 파일(후보): `src/setlister/recognition/clews.py`, `scripts/raw_045_adapter.py`, `tests/test_recognition_clews.py`

### T4 시작 시 번들을 검증하고 실패하면 끈다 — Draft

- 담당: Codex · 선행: Q1, Q4(`api/main.py` 수명주기 담당)
- 테스트: unit+integration — 번들 없음·해시 불일치·ImportError → 앱 시작, 모드 off, 경고 1회. 정상 → 로드 1회.

### T5 finalize_source에 정책 인식과 기록 포트를 연결한다 — Draft

- 담당: Codex(또는 A 담당자) · 선행: Q2(A 기록 포트), `pipeline.py` 편집 담당 지정
- 내용: `LOCAL_RECOGNIZER` 전역을 정책+순위기 설정으로 바꾸고 `recognize_candidates` 결과를 기록 포트에 넘긴다. 기록 실패가 끝 상태·오디오 정리를 막지 않는다. 기존 tests/test_local_recognition_pipeline.py 동작 유지.

### T6 정답 있는 표본만 정확도를 계산한다 — Draft

- 담당: Codex · 선행: Q2
- 내용: contract.md 5절 `eval.*` 계산, 정답 없음 → `not_evaluable`. 058·069는 개발/진단 표시. 봉인 원문 읽기 전용.
