---
id: "095"
title: 곡명 추천 격리 런타임 (기본 OFF, 권한 확인 시에만 CPU SUGGEST 초기화)
status: Done
milestone: Post-MVP
domains: [REC]
prd: [FR-15, NFR-10]
depends_on: ["070", "071", "093"]
---

# 095 — 곡명 추천 격리 런타임

담당 E(설계 Claude, 구현 Codex). 브랜치 `feature/song-recognition-integration`, 선행 093-T1 `179b1bd`.
조사 근거는 [093 RESEARCH.md](../093-song-recognition-integration/RESEARCH.md)에 있다.

093은 순위기(`SongRanker`)와 정책(`RecognitionPolicy`)을 받아 추천을 저장하는 단계를 만들었다. 095는 그 순위기를 **언제, 어떻게 한 번만 준비하는지** 정한다.
기본값은 OFF다. 사용자가 사용권을 확인하고 CLEWS 번들을 준비했을 때에만 로컬 CPU SUGGEST 순위기를 초기화한다.
준비에 실패하면 추천만 꺼지고 원래 분석은 계속된다. `pipeline.py` 연결, 앱 수명주기, 제품 의존성은 이번 스펙에서 편집하지 않고 연결 계약만 남긴다.

## 요구사항

- R1 (FR-15, NFR-10). 런타임은 설정이 SUGGEST이고, 체크포인트와 카탈로그 사용권이 모두 확인됐고, 번들이 있고, 번들 검증과 모델 로드가 성공했을 때만 순위기를 준다. 그 밖의 경우에는 사유가 있는 OFF 상태이며 원래 분석에 오류를 던지지 않는다.
- R2 (FR-15). 준비는 프로세스마다 한 번만 한다. 동시에 여러 작업이 요청해도 검증과 로드는 한 번이고, 실패 결과도 캐시해 다시 시도하지 않는다.
- R3 (NFR-10). 준비 시간, 순위기 모델 ID, 상태, 실패 종류를 보고서로 돌려준다. 측정하지 않은 값은 결측이다. 경로·예외 메시지·사용자 정보는 보고서와 로그에 넣지 않는다.
- R4 (FR-15). 창 하나의 순위 계산에 **호출자 대기 상한**을 두고 추론은 한 번에 하나만 실행한다. 상한을 넘기면 그 호출은 실패로 처리하고 이 프로세스의 추천을 한 번만 끈다. 그 뒤에는 새 추론을 시작하지 않는다. 같은 프로세스에서는 실행 중인 연산을 강제로 끊을 수 없으므로, 실제 연산·종료 상한은 활성화 관문 4번으로 남긴다.
- R5 (FR-15). 연구 스크립트의 CLEWS 순위 계산을 `SongRanker`로 감싸고, CPU 장치를 명시적으로 고를 수 있게 한다. 기존 연구 기본값(CUDA 필수)과 autofill·review 동작은 그대로 둔다.

## 수용 기준

| ID | Given / When / Then | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | 기본 설정이면 상태는 OFF이고, 검증·로드 함수를 부르지 않고, 정책은 OFF·K 3이다. SUGGEST라도 사용권 확인이 하나라도 빠지면 `rights_unconfirmed`, 번들 경로가 없거나 디렉터리가 아니면 `bundle_missing`이며 검증·로드를 부르지 않는다. | R1 | unit |
| AC-2 | 검증이 예외를 던지면 `bundle_invalid`이고 로드를 부르지 않는다. 로드가 예외(ImportError 포함)를 던지면 `load_failed`다. 두 경우 모두 순위기는 None, 정책은 OFF이고 경고 로그가 한 번만 남으며 로그와 보고서에 경로·예외 메시지가 없다. 성공하면 `ready`, 정책은 SUGGEST·K 3이다. | R1, R3 | unit |
| AC-3 | 여러 스레드가 동시에 처음 준비를 요청해도 검증과 로드는 각각 한 번만 불린다. 실패한 뒤 다시 요청해도 다시 부르지 않는다. 보고서에는 상태·모델 ID·준비 초(clock 주입)·실패 종류 이름이 들어가고, 메모리 측정기를 주지 않으면 메모리 값은 결측이다. | R2, R3 | unit |
| AC-4 | 순위 계산이 대기 상한 안에 끝나면 결과나 예외를 그대로 돌려준다. 동시 호출에서도 실행 중인 추론은 최대 1개다. 상한을 넘기면 `RecognitionTimeout`을 던지고 상태가 `timed_out`으로 바뀐다. 여러 호출자가 동시에 시간을 넘겨도 트립·`on_timeout`·경고는 한 번이고, 감싼 순위기는 처음 시작한 1회 외에 다시 불리지 않는다. 추론 스레드는 daemon이고 `ThreadPoolExecutor`를 쓰지 않는다. 093 `recognize_candidates`에서는 FAILED로 세어진다. | R4 | unit |
| AC-5 | 연구 번들 형식의 임시 번들과 가짜 임베딩으로 만든 순위기는 모델 ID `clews_raw@045`와 점수 내림차순 `RankedSong` 최대 3개를 돌려준다. 무효한 창이면 `[]`이다. CPU 장치를 요청하면 CUDA 단언 없이 `cpu`를 고르고, 장치를 지정하지 않으면 기존대로 CUDA를 요구한다. 기존 `make_recognizer`·`make_recommender` 테스트는 그대로 통과한다. | R5 | unit |

## 범위 밖

- `pipeline.py`의 `finalize_source` 연결과 `LOCAL_RECOGNIZER` 대체(A 소유), 앱 시작·종료 수명주기(총괄), 공용 API·DB 스키마, 제품 의존성(nnAudio·einops·omegaconf)과 락파일 — 연결 계약과 소유권 요청만 [contract.md](contract.md) 4절에 기록한다.
- 운영 자동 확정(AUTOFILL), 임계값 변경, 봉인 정답과 연구 번들 파일 변경, 경량 체크포인트 파생.
- 실제 모델 로드·CPU 실측·Dev 접속·대용량 다운로드·패키지 설치. 아래 활성화 관문을 통과한 뒤 별도로 승인받아 Claude가 측정한다.

### 실제 활성화 관문 (이 스펙 완료 후에도 기본 OFF 유지)

1. 사용자가 CLEWS 체크포인트 파일의 사용권과 iTunes 프리뷰 파생 카탈로그 벡터의 사용 조건(DESIGN.md:412)을 확인한다.
2. Dev VM(4 vCPU·8GB)에서 모델 로드 초, 창당 초, 최대 메모리, PANNs 청크 워커 2개와 겹칠 때의 메모리 최대치, 분석 1건의 finalize 지연을 실측한다. 이 PC 참고값은 093 RESEARCH.md 3절이다.
3. A가 `finalize_source` 연결과 분석 시점 기록(`recognition.mode`·`recognition.runtime_status`)을 구현한다. 090은 이 기록만 읽고, 기록이 없는 과거 분석은 "기록 없음"으로 둔다.
4. **실제 연산·종료 상한**: 둘 중 하나를 갖춰야 한다.
   - 강제 종료할 수 있는 격리 런타임. 예를 들어 별도 프로세스에서 추론하고, 상한을 넘기면 그 프로세스를 끝내 CPU와 메모리를 회수한다.
   - 검증된 종료 정책. 막힌 추론이 남았을 때 서버 재시작 절차와 그 영향을 Dev에서 실측해 문서로 승인받는다.

   사용권 확인(1번)만으로는 활성화할 수 없다. 1~4번을 모두 통과해야 한다. 그 전까지 Dev 기본값은 OFF다.

미결 사항: 없음.

## 검증 기록

2026-12-23, Claude가 로컬에서 직접 실행했다(spec-verify). 커밋 범위 `206ec10..d4e91fe`: 구현 `47b6f8c`(T1)·`bdd0032`(T2)·`a3cfd82`(T3), 나머지는 specs/만 바꿨다.
기존 uv 잠금 환경, `uv run --no-sync`, `PYTHONUTF8=1`. Windows 10, Python 3.12.10, pytest 9.1.1, ruff 0.16.3. 패키지 설치·다운로드 없음.
실제 CLEWS 모델·번들·카탈로그·GPU·Dev·외부 서비스는 쓰지 않았고, 테스트는 모두 합성(가짜 순위기·검증·로드·embed·ffmpeg·`inference_device`)이다.
원본 출력은 `.agent-reports/095-spec-verify/`(git 제외)에 있다.

| test-pipeline 단계 | 결과 |
|---|---|
| 1 `ruff check .` | All checks passed! |
| 2 `ruff format --check .` | 699 files already formatted |
| 3 `mypy` | Success: no issues found in 94 source files |
| 4 `pytest -m unit --no-cov -v` | 924 passed, 324 deselected, 8 warnings in 17.62s |
| 5 `pytest -m integration --no-cov -v` | 323 passed, 925 deselected, 2 warnings in 22.99s. unit·integration 표시가 함께 있는 기존 7개가 4·5단계에 모두 잡힌다(924+323−7=1240) |
| 6 `pytest -q`(e2e 제외, 100% 게이트) | 1240 passed, 8 deselected, 8 warnings in 49.37s. `TOTAL 4615 0 910 0 100%`, "Required test coverage of 100% reached. Total coverage: 100.00%". `recognition/runtime.py` 169문·28분기 누락 0, `recognition/candidates.py` 89문·20분기 누락 0 |
| 7 `pytest -m e2e --no-cov -v -rs` | 7 passed, 1 skipped, 1240 deselected, 2 warnings in 15.12s. 이 명령의 하위 프로세스 환경에만 `SETLISTER_DATABASE_URL=sqlite:///data/e2e.db`, `SETLISTER_DATA_ROOT=data/e2e-sources` |

경고는 기존 의존성 경고(starlette·authlib의 httpx 폐기 예고, librosa 짧은 입력)이며 095와 무관하다.

e2e 메모:

- skip 1건 `tests/test_e2e_panns.py::test_panns_classifier_runs_on_the_real_checkpoint` — `SKIPPED [1] tests\test_e2e_panns.py:23: no PANNs checkpoint at C:\Users\user\panns_data\Cnn14_DecisionLevelMax.pth`. 기존 skipif이고 체크포인트를 내려받지 않았다.
- 포트 3000·8000·8099는 실행 전후 모두 LISTENING 없음(TIME_WAIT만). 8099 uvicorn은 픽스처가 종료했다.
- 기존 `data/setlister.db`는 `mode=ro`로만 열었다. `sources` 0행, `chunks` 0행으로 미완료 처리가 없었다. 파일 수정 시각(2026-12-22 17:49)은 실행 후에도 같다.
- 실행 전 `data/e2e.db`·`data/e2e-sources`는 없었다. 실행 중 생긴 `data/e2e.db`만 지워 `data/` 목록을 실행 전과 같게 돌렸다.
- 095는 프론트엔드·화면을 바꾸지 않아 프론트엔드 단계와 브라우저 확인은 해당 없음이다.

AC 대조(4단계 `-v` 출력에서 이름으로 확인, 모두 PASSED):

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | `test_default_config_is_off_and_never_touches_bundle`, `test_missing_rights_or_bundle_stays_off`(6건) | 통과 |
| AC-2 | `test_verify_or_load_failure_disables_only_suggestions`(3건), `test_ready_runtime_returns_suggest_policy_and_report`(4건) | 통과 |
| AC-3 | `test_prepare_runs_once_across_threads_and_caches_failure`, `test_ready_runtime_returns_suggest_policy_and_report` | 통과 |
| AC-4 | `test_timed_ranker_passes_results_and_errors_through`, `test_calls_run_one_at_a_time`, `test_timeout_trips_once_across_concurrent_callers`(2건), `test_tripped_ranker_starts_no_new_inference`, `test_inference_thread_is_daemon_without_executor`, `test_timeout_counts_as_failed_in_recognize_candidates` | 통과 |
| AC-5 | `test_bundle_song_ranker_returns_ranked_songs`, `test_load_suggest_ranker_requests_cpu_embed`, `test_cpu_device_skips_cuda_requirement`, `test_cuda_device_still_required_by_default`, 기존 `test_frozen_recognizer`·`test_frozen_recommender`·`test_experiment_directory` | 통과 |

`tests/test_recognition_runtime.py` 27건, `tests/test_local_recognition_launcher.py`·`tests/test_raw_045_device.py` 9건이 모두 통과했다.

계약·설계 대조:

- `RuntimeConfig` 기본값(OFF, 사용권 둘 다 False, `top_k` 3, 대기 상한 30초)과 `prepare()` 반환 규칙이 contract.md 1절과 같다. 2절 `TimedRanker`·3절 `BundleSongRanker`·`resolve_device`는 T2·T3 독립 검토에서 대조했고 그 뒤 구현 변경이 없다.
- `206ec10..d4e91fe` 추가 줄에 `Any`·`# type: ignore`·`setlister.api` import·`ThreadPoolExecutor` 사용이 없다(`ThreadPoolExecutor`는 부재를 확인하는 테스트 단언 1줄뿐).
- 변경 파일은 `src/setlister/recognition/runtime.py`, `scripts/local_recognition.py`, `scripts/raw_045_adapter.py`, 테스트 3개, tasks.md뿐이다. `pipeline.py`·`db/`·`api/`·`pyproject.toml`·`uv.lock`은 바뀌지 않았다.
- `src/`에서 `setlister.recognition.runtime`·`BundleSongRanker`·`load_suggest_ranker`를 import하는 곳이 없다. 따라서 서비스 동작은 바뀌지 않았고 곡명 추천은 **기본 OFF**로 남는다.

### 아직 통과하지 않은 활성화 관문 (095 Done과 별개)

095 Done은 격리 런타임 코드와 합성 테스트가 끝났다는 뜻이다. 실제 활성화 승인이 아니다. 위 "실제 활성화 관문" 1~4는 모두 미충족이다.

1. CLEWS 체크포인트와 iTunes 프리뷰 파생 카탈로그 벡터의 사용권 확인 — 미확인.
2. Dev VM(4 vCPU·8GB) 실측(로드 초, 창당 초, 최대 메모리, PANNs 워커와 겹칠 때 메모리, finalize 지연) — 미실측. 이번 검증은 실제 모델을 로드하지 않았다.
3. A의 `finalize_source` 연결과 `recognition.mode`·`recognition.runtime_status` 기록 — 미구현(contract.md 4절 요청 상태).
4. 실제 연산·종료 상한(강제 종료 가능한 격리 프로세스, 또는 Dev에서 실측해 승인받은 종료 정책) — 미충족. 현재 `TimedRanker`는 호출자 대기만 끊는다.

결론: AC-1~AC-5와 고정 파이프라인(백엔드 1~7단계)을 통과했다. 095는 Done이다. 곡명 추천은 활성화 관문 1~4를 모두 통과하기 전까지 기본 OFF다. `specs/README.md` 현황 갱신은 통합 담당자가 맡는다.
