---
id: "018"
title: PANNs 구간 분류기 (스텁 교체 + 임계값·후보 규칙 확정)
status: Done
milestone: M3
domains: [SEG, ING]
prd: [FR-14, NFR-07]
depends_on: ["015", "017"]
---

# 018 PANNs 구간 분류기

## 배경
015가 만든 파이프라인(저장·병합·후보)은 처리기 자리에 `stub_processor`(`ingest/orchestrator.py`, 빈 목록)를 쓰고 있어 프로덕션에서는
노래 후보가 생기지 않는다. 017은 PANNs CNN14(`Cnn14_DecisionLevelMax`)를 **조건부로** 골랐다 — 어느 임계값도 017의 결정 규칙을 넘지 못했고,
그 조건(후보 규칙·singing 임계값·병합 간격 재조정, 거짓 후보 ≤ 1.0/토크시간·후보 재현율 ≥ 0.8, 다른 영상으로 재확인, torch 의존성 추가)을
018 요구로 넘겼다 ([DESIGN.md 3장](../../DESIGN.md), [017](../017-segment-classifier-spike/spec.md)).

017이 남긴 사실: PANNs의 Singing 클래스는 이 스트리머들의 가창에 약하게 반응하고(가창 프레임 중앙값 0.05~0.07), Music 클래스는 음악과 토크를
잘 가른다. 세 영상의 1초 단위 527클래스 확률이 `data/spike-017/audio/*.panns.*.json`(gitignore, 로컬)에 캐시돼 있어 재추론 없이 어떤 매핑 규칙이든
오프라인으로 재채점할 수 있다. 017의 보충 격자는 singing 임계값·병합 간격만 바꿨고, speech 임계값(토크 위 BGM을 거르는 쪽)과 프레임 평활화는
아직 안 봤다.

이 스펙은 (1) 캐시된 확률로 매핑 규칙을 **정해진 절차로** 고르고, (2) 그 규칙을 `panns@1` 분류기로 구현해 스텁과 바꿔 끼우며, (3) 평가에
쓰지 않은 영상 하나로 수치를 다시 재 기록한다. 모델·추론 방식은 017 그대로다(CPU, 30초 창, 100fps → 초당 최대 풀링).

## 사용자 스토리
- 스트리머로서 다시보기 링크만 넣으면 노래 구간이 미리 트랙으로 잡혀 있어 곡명만 채우면 된다. (FR-14)

## 요구사항
- R1. **튜닝 절차.** 캐시된 확률(세 영상, 곡 32개, 토크 2.65시간)로 아래 격자를 재채점하고, 결정 규칙으로 **설정 하나**를 고른다.
  격자: 후보 규칙 {singing만, 음악 있음(singing·humming·bgm → singing)} × singing 임계값 {0.03, 0.05, 0.07} × speech 임계값 {0.1, 0.2, 0.3} ×
  평활화 창 {1, 5, 9}초 × 병합 간격 {2, 5, 10}초. humming 0.3, music 0.5는 고정. 결정 규칙: 토크 시간당 거짓 후보 ≤ 1.0인 셀 중 후보 재현율이 가장
  높은 것(동률이면 거짓 후보 적은 쪽 → 평활화 창 작은 쪽 → 병합 간격 작은 쪽). 그 재현율이 ≥ 0.8이면 "목표 달성". 아니면(≤ 1.0 셀이 없거나 그 최대 재현율이 0.8 미만이면) 거짓 후보 ≤ 2.0 중
  재현율 최대를 고르고 "목표 미달"로 기록한다. 그래도 없으면 멈추고 보고한다. 격자 전체와 선택은 `data/spike-017/results.json`의 `tuning`에 남긴다.
- R2. **평활화.** `labels_from_audioset`는 `smooth_seconds`(홀수, 기본 1 = 없음)를 받아 네 그룹 점수(singing·humming·speech·music)에 길이
  `smooth_seconds`의 이동 중앙값(가장자리는 edge 패딩)을 적용한 뒤 규칙을 적용한다. 짝수·0 이하는 거절한다.
- R3. **분류기.** `panns_classifier(audio_path) -> list[SegmentSpan]`(모듈 최상위 함수, `ChunkProcessor`/`SegmentClassifier`)는 청크 wav를 32kHz 모노로
  읽어 점수화하고, R1에서 고른 설정(임계값·평활화·후보 규칙)으로 1초 프레임 라벨을 만들어 `spans_from_frame_labels`로 스팬을 낸다. 스팬은 청크
  전체를 빈틈없이 덮고(talk 포함), 모델은 `panns@1`, 신뢰도는 프레임 점수의 평균이다. "음악 있음" 규칙이 뽑히면 humming·bgm 프레임을 singing으로 접고,
  `panns@1`은 bgm을 내지 않는다고 계약에 적는다. 병합 간격 `MERGE_GAP_SECONDS`(015)는 R1이 고른 값으로 바꾼다.
- R4. **모델 경계.** 점수화는 Protocol `AudioSetScorer`(32kHz 샘플 → (초, 527) 초당 최대 확률 + `class_names`) 뒤에 둔다. 실제 구현 `PannsScorer`는
  `panns_inference.SoundEventDetection(device="cpu")`을 30초 창으로 돌려 100fps 프레임을 초당 최대로 푼다. torch·panns_inference는 그 클래스 안에서만
  import한다. 체크포인트 경로는 `SETLISTER_PANNS_CHECKPOINT`(기본 `~/panns_data/Cnn14_DecisionLevelMax.pth`); 없으면 내려받는 방법을 담은
  `FileNotFoundError`를 낸다(그 청크는 `failed`, 002 규칙대로 작업 상태가 정해진다). 점수기는 워커 프로세스마다 한 번만 만든다.
- R5. **진입점 선택.** `configured_processor()`(`ingest/orchestrator.py`)가 `SETLISTER_SEGMENT_CLASSIFIER`를 읽어 `panns`(기본)면 `panns_classifier`,
  `stub`면 `stub_processor`를 돌려주고 그 외 값은 `ValueError`다. 작업 라우터(`POST /jobs/youtube`, `POST /jobs/upload`)와 재시작 재처리
  (`_reprocess_in_background`)가 이것을 넘긴다. `setlister.api.main`·`setlister.ingest`를 import해도 numpy·librosa·torch·panns_inference는 로드되지
  않는다(분류기 import는 함수 안에서). e2e(Playwright, 백엔드 e2e 서버)는 `stub`으로 돈다 — CI에는 체크포인트가 없다.
- R6. **메모리.** 프로덕션 청크 실행기는 워커 2개(`MAX_CHUNK_WORKERS = 2`)다. 워커마다 torch + 체크포인트 약 330MB를 올리기 때문이다.
- R7. **의존성.** `torch`·`panns-inference`를 `ml` 그룹에 넣는다. Linux(CI)는 PyTorch CPU 인덱스(`https://download.pytorch.org/whl/cpu`)에서 받도록
  `[tool.uv.sources]`·`[[tool.uv.index]]`를 둔다(CUDA 휠 금지). mypy는 `panns_inference.*` 스텁 없음을 허용한다. README에 체크포인트·클래스 CSV
  내려받기(curl)와 환경 변수를 적고, `.env.example`에 `SETLISTER_SEGMENT_CLASSIFIER`·`SETLISTER_PANNS_CHECKPOINT`를 더한다.
- R8. **홀드아웃.** 평가에 쓰지 않은 영상 D(`Dx3uh5yxPnU`, PJX 3인 싱크룸, 2:06:38, 곡 챕터 27개)를 017 매니페스트에 더하고
  `scripts/spike_017.py --video D`로 017과 같은 수치를 잰다. PANNs 행은 018의 운영 매핑(`panns@1`, R3의 `frame_labels`)을 쓴다. 결과는 보고만 한다
  (통과 조건 없음). 음성 다운로드는 디스크 여유 500MB 이상에서만, 끝나면 지운다.
- R9. **문서.** DESIGN.md 3장에 R1의 선택(표·선택 셀·목표 달성 여부)과 R8 수치를 적는다. segmentation.md(상태·규칙 표의 병합 간격·ML 경계 표),
  specs/README.md(018 Done, 다음 차례 019), README(설치)를 갱신한다. (FR-14)

## 수용 기준
수용 기준 하나 = 테스트 하나 이상. 티어는 CONTRIBUTING.md 5.2 기준.

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 가창 점수 열 한가운데 1프레임만 낮은 확률 행렬, When `labels_from_audioset(smooth_seconds=3)`, Then 그 프레임도 singing이고 `smooth_seconds=1`이면 talk이며, 짝수·0은 `ValueError`다 | R2 | unit |
| AC-2 | Given 거짓 후보·재현율이 다른 셀 목록, When `choose_setting`, Then 거짓 후보 ≤ 1.0 중 재현율 최대(동률은 거짓 후보 → 평활화 → 간격 순)를 고르고 `target_met`는 재현율 ≥ 0.8일 때만 참이며, 그렇지 않으면(≤ 1.0 셀이 없거나 그 최대 재현율이 0.8 미만) ≤ 2.0 중 최대를 같은 순서로 `target_met=False`로 고르고, ≤ 2.0 셀도 없으면 `ValueError`다 | R1 | unit |
| AC-3 | Given 캐시된 확률, When `scripts/spike_017.py --tune`, Then `results.json["tuning"]`에 162개 셀(영상별·합산 재현율, 거짓 후보/토크시간)과 `chosen`·`targetMet`이 있고 DESIGN.md 3장에 같은 선택이 적혀 있다 | R1, R9 | 문서 (spec-verify에서 확인) |
| AC-4 | Given (초, 527) 확률을 돌려주는 가짜 점수기와 3초 합성 wav(22050Hz), When `classify`, Then 스팬이 `[0, 3)`을 빈틈없이 덮고 모델은 `panns@1`, 라벨은 운영 매핑 결과, 신뢰도는 프레임 평균이다 | R3 | unit |
| AC-5 | Given `sys.modules`에 끼운 가짜 `panns_inference`(100fps 프레임을 돌려주는 `SoundEventDetection`, 527개 `labels`), When `PannsScorer`로 70초 샘플을 점수화, Then 30초 창 3개로 나눠 호출되고 결과는 (70, 527) 초당 최대값이며 `class_names`는 그 527개다 | R4 | unit |
| AC-6 | Given 없는 체크포인트 경로, When `PannsScorer(checkpoint)`, Then `FileNotFoundError`에 `SETLISTER_PANNS_CHECKPOINT`와 내려받기 명령이 들어 있다; Given 점수기 생성을 세는 가짜, When `panns_classifier`를 두 번 호출, Then 점수기는 한 번만 만들어진다 | R4 | unit |
| AC-7 | Given `SETLISTER_SEGMENT_CLASSIFIER`가 없음·`panns`·`stub`·`other`, When `configured_processor`, Then 각각 `panns_classifier`·`panns_classifier`·`stub_processor`·`ValueError`다 | R5 | unit |
| AC-8 | Given 환경 `stub`, When `POST /jobs/youtube`와 `POST /jobs/upload`, Then 백그라운드 작업이 `processor=stub_processor`로 등록된다 (기존 `patch("…jobs.run_youtube_job")` 방식) | R5 | integration |
| AC-9 | Given 환경 `stub`과 재처리할 작업 id, When `_reprocess_in_background`, Then `reprocess_sources`가 `processor=stub_processor`로 불린다 | R5 | unit |
| AC-10 | Given 별도 파이썬 프로세스, When `setlister.api.main`·`setlister.ingest.pipeline`·`setlister.ingest.resume`를 import, Then `sys.modules`에 `numpy`·`librosa`·`torch`·`panns_inference`가 없다 | R5 | integration |
| AC-11 | Given 프로덕션 `CHUNK_EXECUTOR_FACTORY`, When 실행기를 만들면, Then `ProcessPoolExecutor`이고 `_max_workers == 2`다 | R6 | unit |
| AC-12 | Given pyproject, Then `ml` 그룹에 `torch`·`panns-inference`가 있고 `[tool.uv.sources]`의 torch가 Linux에서 `pytorch-cpu` 인덱스를 가리키며, `api`·`ingest`·`db`는 `torch`·`panns_inference`를 import하지 않는다 (`test_architecture.py` 확장) | R7 | unit |
| AC-13 | Given 실제 체크포인트(`~/panns_data`, 없으면 skip)와 20초 합성 wav(10초 톤 + 10초 잡음, 22050Hz), When `panns_classifier`, Then 스팬이 `[0, 20)`을 덮고 모델이 `panns@1`이며 라벨이 모두 `SegmentLabel`이다 | R3, R4 | e2e |
| AC-14 | Given 매니페스트에 D가 있음, When `--video D` 실행 뒤, Then `results.json`에 D의 `panns@1` 수치가 있고 DESIGN.md 3장에 홀드아웃 재현율·거짓 후보/토크시간이 적혀 있다 | R8, R9 | 문서 (spec-verify에서 확인) |
| AC-15 | Given 갱신된 문서, Then segmentation.md 상태·병합 간격·ML 경계 표, specs/README.md(018 Done·다음 차례 019), README 설치 절, `.env.example`, `frontend/e2e/e2e-env.ts`의 `stub`이 코드와 같다 | R5, R7, R9 | 문서 (spec-verify에서 확인) |
| AC-16 | Given e2e 백엔드가 `stub`으로 뜸, When Playwright 업로드 흐름, Then 015 때와 같이 `done`이 된다 | R5 | e2e (확인 테스트) |

## 계약
[contract.md](contract.md). 도메인 계약: [segmentation.md](../../docs/contracts/domains/segmentation.md), [ingestion.md](../../docs/contracts/domains/ingestion.md).

## 데이터 변경
없음(DB 스키마 변경 없음). `segments`에 처음으로 실제 모델의 `talk`·`singing` 구간이 저장된다(015가 이미 받아들이는 모양).
저장소에는 `data/spike-017/manifest.json`(영상 D), `labels/Dx3uh5yxPnU.csv`, `results.json`(`tuning`, D 행)이 더해진다.

## 범위 밖
- GPU/MPS 추론, 모델 재학습·미세조정, 다른 모델 비교(017에서 끝).
- `singing`과 `bgm`의 정밀 분리, 재생 음악 식별 → 020(핑거프린트). `humming` 탐지 품질(라벨이 없어 측정 불가).
- 수집 청크 샘플레이트 변경(22050Hz 유지; 분류기가 32kHz로 리샘플). 프론트엔드 변경 없음(`GET /timeline`은 015 모양 그대로).
- 배포·Docker·체크포인트 자동 다운로드(README의 curl로 충분).

## 미결 사항
없음. 임계값·후보 규칙은 R1의 결정 규칙이 자동으로 정한다; 목표 미달이면 기록만 하고 진행한다(사용자가 다음 스펙 전에 본다).

## 검증 기록
- 날짜: 2026-11-16. 커밋 범위: `0cf13f1..dcff625` (구현 18커밋 + 이 검증 커밋).
- 백엔드: ruff·format·mypy(50 파일) 통과. `pytest -m unit` 240 passed, `-m integration` 164 passed, 전체 `404 passed, 5 deselected`,
  `TOTAL 1502 0 222 0 100%` (`Required test coverage of 100% reached. Total coverage: 100.00%`). e2e(`-m e2e`) `5 passed` — 실제 체크포인트 테스트 포함(4.5초).
- 프론트엔드: lint·typecheck 통과, vitest `31 files, 210 passed`, 커버리지 구문 566/566·분기 530/530·함수 161/161·라인 490/490(100%), build 통과, Playwright `25 passed` (백엔드 `stub`).
- 수용 기준:

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | test_segment_audioset.py::test_labels_from_audioset_smooths_group_scores_with_a_median_window, ::..._rejects_even_or_non_positive_smoothing[0,-1,2,4] | 통과 |
| AC-2 | test_segment_eval_metrics.py::test_choose_setting_prefers_recall_under_the_false_candidate_cap, ::..._falls_back_to_the_looser_cap_or_fails, ::..._falls_back_when_the_capped_best_misses_the_recall_target | 통과 |
| AC-3 | `--tune` 재실행(162셀, `chosen`·`targetMet`), DESIGN.md 3장 "018 확정값" | 확인 |
| AC-4 | test_segment_panns.py::test_classify_covers_the_chunk_with_production_labels_and_mean_confidence (+ `frame_labels` 접힘 테스트) | 통과 |
| AC-5 | test_segment_panns.py::test_panns_scorer_pools_100fps_frames_to_seconds_over_30s_windows | 통과 |
| AC-6 | test_segment_panns.py::test_panns_scorer_names_the_missing_checkpoint_and_env_var, ::test_panns_classifier_builds_the_scorer_once | 통과 |
| AC-7 | test_orchestrator.py::test_configured_processor_reads_the_classifier_env[None,panns,stub], ::..._rejects_an_unknown_classifier | 통과 |
| AC-8 | test_jobs_youtube.py::test_create_job_schedules_the_configured_processor, test_jobs_video.py::test_upload_schedules_the_configured_processor | 통과 |
| AC-9 | test_resume.py::test_reprocess_in_background_uses_the_configured_processor | 통과 |
| AC-10 | test_architecture_runtime.py::test_api_and_ingest_import_without_ml_libraries | 통과 |
| AC-11 | test_upload_pipeline.py::test_production_executor_uses_two_workers | 통과 |
| AC-12 | test_architecture.py::test_ml_libraries_live_in_the_ml_dependency_group, ::test_torch_comes_from_the_cpu_index_on_linux, ::test_api_ingest_and_db_do_not_import_ml_libraries; uv.lock에 Linux `torch 2.15.0+cpu`(download.pytorch.org/whl/cpu), nvidia·triton 없음 | 통과 |
| AC-13 | test_e2e_panns.py::test_panns_classifier_runs_on_the_real_checkpoint | 통과 |
| AC-14 | results.json `holdout.Dx3uh5yxPnU`, DESIGN.md 3장 | 확인 |
| AC-15 | segmentation.md·specs/README.md·README·`.env.example`·e2e-env.ts 대조 | 확인 |
| AC-16 | Playwright 업로드 흐름(submit·job-progress 등 25개) | 통과 |

- 계약 대조: contract.md의 시그니처·상수·환경 변수가 코드와 같다. 다른 점 둘은 계약을 먼저 고쳤다(`run_youtube_job`·`run_upload_job`의 `processor` 키워드, 음악 있음 규칙의 humming 접힘).
  diff에 `Any`·`# type: ignore`·api 방향 import 없음.
- R1 선택: 후보 규칙 singing만, singing 0.05, speech 0.1, 평활화 1초(없음), 병합 간격 10초 → 후보 재현율 0.94(30/32), 토크 시간당 거짓 후보 1.89. **목표 미달**(폴백 셀).
- R8 홀드아웃(영상 D): panns@1 후보 재현율 0.77(17/22), 토크 시간당 거짓 후보 0.0(토크 라벨 2.3분뿐이라 변별력 없음); 휴리스틱 1.00·0.0.
- 화면 확인: UI 변경 없음. Playwright e2e가 업로드·진행·결과 화면을 `stub` 분류기로 지나간다.
