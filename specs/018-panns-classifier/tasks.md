# 018 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- 백엔드 중심. 프론트엔드는 `frontend/e2e/e2e-env.ts` 한 줄(T11)만 바뀐다 — 그래도 spec-verify는 프론트엔드 파이프라인을 전부 돌린다.
- VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` (라인+브랜치 100%). e2e(`-m e2e`)는 T12·검증에서.
- 테스트는 네트워크·`data/setlister.db`·실제 체크포인트를 쓰지 않는다(T12의 e2e만 체크포인트가 있을 때 돈다). torch·panns_inference는 **테스트에서
  import하지 않는다**: `PannsScorer`는 `monkeypatch.setitem(sys.modules, "panns_inference", 가짜 모듈)`로, `panns_classifier`는 가짜 `AudioSetScorer`로 검사한다.
- 합성 오디오는 017과 같이 시드 고정 `numpy.random.default_rng`, `tmp_path`에 `soundfile`로 쓴다(22050Hz — 분류기가 32kHz로 리샘플하는 경로를 탄다).
- `Any`·맨 컬렉션·`# type: ignore` 금지. numpy 반환값은 `npt.NDArray[np.float32]`로 감싼다. 새 모듈이 numpy·librosa를 모듈 수준에서 import해도 되는 곳은
  `segmentation/panns.py`·`audioset.py`·`pipeline/`만이다. `ingest/orchestrator.py`의 분류기 import는 함수 안에서(AC-10).
- T3 전에 `data/spike-017/audio/`에 `*.panns.*.json` 캐시(37개)가 보여야 한다(심볼릭 링크). 없으면 멈추고 보고.
- T4(`uv sync`)·T13(영상 D 다운로드) 전 `df -h /` 여유 500MB 이상 확인. uv cache prune·새 venv 금지.
- 영상 D 실행(T13)은 `uv run python scripts/spike_017.py --video D` 하나로 끝나지만 다운로드 + 휴리스틱(600초당 약 36초) + PANNs(600초당 약 6초)로
  10분 안팎이다. 청크별로 재개되므로 끊기면 같은 명령을 다시 돌린다. 끝나면 스크립트가 원본 오디오를 지운다.

## 기존 테스트 변경

- T7: `MERGE_GAP_SECONDS`가 2.0에서 바뀌면 `tests/test_segment_spans.py`의 기본값 의존 단언(2.0초 합침·2.01초 안 합침·`2.4→4.4`)은
  `gap=2.0`을 명시해 015의 경계 규칙 테스트로 유지한다. 기본값으로 바뀐 간격을 확인하는 단언을 하나 더한다.
- T9: `tests/test_jobs_youtube.py`·`tests/test_jobs_video.py`(업로드)의 `patch("…jobs.run_youtube_job")`/`run_upload_job` 단언에 `processor=` kwarg가 생긴다.
  `assert_called_once_with(...)`를 쓰는 곳은 kwarg를 더한다.
- T10: `CHUNK_EXECUTOR_FACTORY`를 `ProcessPoolExecutor`와 비교하는 단언이 있으면 `partial` 결과를 보도록 바꾼다(없으면 변경 없음).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 (데이터), T14 (문서) |
| AC-4 | T7 |
| AC-5 | T5 |
| AC-6 | T6 |
| AC-7 | T8 |
| AC-8 | T9 |
| AC-9 | T9 |
| AC-10 | T8 (확인 테스트) |
| AC-11 | T10 |
| AC-12 | T4 |
| AC-13 | T12 |
| AC-14 | T13 (데이터), T14 (문서) |
| AC-15 | T11, T14 |
| AC-16 | T11 (확인 테스트) |

## 태스크

### T1 그룹 점수에 이동 중앙값 평활화를 적용한 뒤 라벨을 정한다
- AC: AC-1
- 테스트: unit — tests/test_segment_audioset.py::test_labels_from_audioset_smooths_group_scores_with_a_median_window, ::test_labels_from_audioset_rejects_even_or_non_positive_smoothing
- 수정 파일: src/setlister/segmentation/audioset.py
- 커밋: feat(segmentation): smooth AudioSet group scores before labeling
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 튜닝 셀 목록에서 결정 규칙으로 설정 하나를 고른다
- AC: AC-2
- 테스트: unit — tests/test_segment_eval_metrics.py::test_choose_setting_prefers_recall_under_the_false_candidate_cap, ::test_choose_setting_falls_back_to_the_looser_cap_or_fails
- 수정 파일: src/setlister/pipeline/segment_eval.py (`CandidateRule`, `TuningCell`, `TuningChoice`, `choose_setting`)
- 커밋: feat(pipeline): choose a classifier setting from tuning cells
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2a 목표 미달이면 거짓 후보 ≤ 2.0 전체에서 고른다 (T3 격자에서 발견한 규칙 모호성 수정)
- AC: AC-2
- 테스트: unit — tests/test_segment_eval_metrics.py::test_choose_setting_falls_back_when_the_capped_best_misses_the_recall_target
- 수정 파일: src/setlister/pipeline/segment_eval.py
- 커밋: fix(pipeline): fall back to the looser cap when the target is missed
- 메모: 실제 격자에서 ≤ 1.0 셀의 최대 재현율이 0.09라 옛 규칙은 쓸모없는 셀을 골랐다. spec R1·AC-2·contract를 먼저 고쳤다(docs 커밋).
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 캐시된 확률로 R1 격자를 재채점하고 설정을 고른다
- AC: AC-3
- 테스트: 없음 (스크립트·데이터 태스크, mypy·커버리지 밖. `ruff check .`는 적용)
- 수정 파일: scripts/spike_017.py (`--tune`: 017 `rescore`를 일반화해 162셀 + `choose_setting`), data/spike-017/results.json (`tuning`)
- 커밋: feat(spike): tune the 018 classifier setting on cached probabilities
- 메모: 선택 셀(규칙·singing·speech·평활화·간격·재현율·거짓 후보·목표 달성)을 터미널에 출력하고 T7·T14가 그 값을 쓴다. 목표 미달이면 그대로 진행하고 보고서에 적는다.
- [x] RED N/A (스크립트·데이터 태스크)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 torch와 panns-inference를 ml 그룹에 넣고 Linux는 CPU 인덱스를 쓴다
- AC: AC-12
- 테스트: unit — tests/test_architecture.py::test_ml_libraries_live_in_the_ml_dependency_group (확장: torch·panns-inference·pytorch-cpu 소스), ::test_api_ingest_and_db_do_not_import_ml_libraries (`ML_LIBRARIES`에 torch·panns_inference)
- 수정 파일: pyproject.toml, uv.lock (`uv add --group ml torch panns-inference` 뒤 `[tool.uv.sources]`·`[[tool.uv.index]]`·mypy override 수기)
- 커밋: build(ml): add torch and panns-inference to the ml group
- 메모: `uv sync` 전 디스크 확인. 맥 휠은 PyPI, Linux만 CPU 인덱스. 설치 후 `uv run python -c "import torch, panns_inference"`가 되는지 본다(`~/panns_data/class_labels_indices.csv`가 있어야 import가 wget을 부르지 않는다).
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 PannsScorer가 30초 창으로 추론해 초당 최대 확률을 돌려준다
- AC: AC-5
- 테스트: unit — tests/test_segment_panns.py::test_panns_scorer_pools_100fps_frames_to_seconds_over_30s_windows (가짜 `panns_inference` 모듈을 `sys.modules`에 끼움)
- 수정 파일: src/setlister/segmentation/panns.py (새 파일: 상수, `AudioSetScorer`, `PannsScorer`)
- 커밋: feat(segmentation): score audio with PANNs CNN14 behind a scorer protocol
- [x] RED (import 실패: 모듈 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 체크포인트가 없으면 내려받기 안내와 함께 실패하고, 점수기는 프로세스당 한 번만 만든다
- AC: AC-6
- 테스트: unit — tests/test_segment_panns.py::test_panns_scorer_names_the_missing_checkpoint_and_env_var, ::test_panns_classifier_builds_the_scorer_once
- 수정 파일: src/setlister/segmentation/panns.py (`DEFAULT_CHECKPOINT`, `CHECKPOINT_ENV`, `_scorer()` 캐시, `panns_classifier` 뼈대)
- 커밋: feat(segmentation): load the PANNs checkpoint once per worker
- 메모: 두 번째 테스트는 `monkeypatch.setattr(panns, "PannsScorer", 세는 가짜)`와 `monkeypatch.setattr(panns, "_SCORER", None)`로 전역을 격리한다.
- [x] RED (import 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 분류기가 청크를 운영 매핑으로 라벨해 빈틈없는 panns@1 스팬을 낸다
- AC: AC-4
- 테스트: unit — tests/test_segment_panns.py::test_classify_covers_the_chunk_with_production_labels_and_mean_confidence (가짜 점수기, 3초 22050Hz wav)
- 수정 파일: src/setlister/segmentation/panns.py (`PANNS_THRESHOLDS`·`PANNS_SMOOTH_SECONDS`·`PANNS_MUSIC_IS_SINGING` = T3 선택값, `frame_labels`, `classify`), src/setlister/segmentation/spans.py (`MERGE_GAP_SECONDS` = T3 선택값; 2.0이면 변경 없음)
- 커밋: feat(segmentation): classify chunks with the tuned PANNs mapping
- 메모: 기존 테스트 변경(위) 참고. 가짜 점수기는 `class_names`에 017 `audioset.py`의 그룹 이름을 모두 포함해야 한다.
- [x] RED (import 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 환경 변수로 분류기를 고르고 API·수집 모듈은 ML 라이브러리 없이 import된다
- AC: AC-7, AC-10
- 테스트: unit — tests/test_orchestrator.py::test_configured_processor_reads_the_classifier_env (parametrize: 없음·panns·stub·other); integration — tests/test_architecture_runtime.py::test_api_and_ingest_import_without_ml_libraries (서브프로세스 `python -c`, `sys.modules` 검사)
  - 유형: 두 번째는 확인 테스트 — T8 이후에도 통과해야 하는 가드(함수 안 import). RED는 첫 번째로 잡는다.
- 수정 파일: src/setlister/ingest/orchestrator.py (`CLASSIFIER_ENV`, `configured_processor`)
- 커밋: feat(ingest): pick the chunk classifier from the environment
- [x] RED (import 실패; 서브프로세스 가드는 처음부터 통과 — 확인 테스트)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 작업 라우터와 재시작 재처리가 고른 분류기를 넘긴다
- AC: AC-8, AC-9
- 테스트: integration — tests/test_jobs_youtube.py::test_create_job_schedules_the_configured_processor, tests/test_jobs_video.py::test_upload_schedules_the_configured_processor; unit — tests/test_resume.py::test_reprocess_in_background_uses_the_configured_processor
- 수정 파일: src/setlister/api/routers/jobs.py, src/setlister/ingest/resume.py
- 커밋: feat(ingest): run jobs and recovery with the configured classifier
- 메모: 기존 테스트 변경(위) 참고.
- [x] RED (5개 실패: processor kwarg 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 프로덕션 청크 실행기는 워커 2개다
- AC: AC-11
- 테스트: unit — tests/test_upload_pipeline.py::test_production_executor_uses_two_workers
- 수정 파일: src/setlister/ingest/pipeline.py (`MAX_CHUNK_WORKERS`, `CHUNK_EXECUTOR_FACTORY = partial(...)`)
- 커밋: feat(ingest): cap chunk workers at two for the PANNs classifier
- [x] RED (워커 수 단언 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T11 e2e 백엔드는 스텁 분류기로 뜨고 환경 변수 예시가 갱신된다
- AC: AC-15, AC-16
- 테스트: e2e — frontend/e2e의 기존 업로드 흐름(`pnpm --dir frontend test:e2e`), tests/test_e2e_server.py (기존)
  - 유형: 확인 테스트 — T9 이후 `stub` 없이는 체크포인트 없는 환경에서 업로드 작업이 `failed`가 되므로 이 태스크가 그것을 막는다
- 수정 파일: frontend/e2e/e2e-env.ts (`SETLISTER_SEGMENT_CLASSIFIER: "stub"`), .env.example (두 변수), tests/test_e2e_server.py(서버 env에 `stub`; 업로드를 안 하면 변경 없음)
- 커밋: chore(e2e): run the e2e backend with the stub classifier
- [x] RED N/A (확인 테스트: 기존 e2e 25개 통과)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T12 실제 체크포인트로 합성 20초 wav를 분류하면 panns@1 스팬이 파일을 덮는다
- AC: AC-13
- 테스트: e2e — tests/test_e2e_panns.py::test_panns_classifier_runs_on_the_real_checkpoint (`pytest.mark.skipif(not DEFAULT_CHECKPOINT.exists())`)
- 수정 파일: 없음 (테스트만; 실패하면 T5~T7을 고친다)
- 커밋: test(segmentation): run the PANNs classifier on the real checkpoint
- 메모: 라벨 값은 단언하지 않는다(합성 톤이 무엇으로 나올지는 모델 몫). 덮는 범위·모델·라벨 타입·실행 시간(< 60초)만 본다.
- [x] RED N/A (구현이 T5~T7에 있는 e2e 확인; 처음부터 통과, 4.5초)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T13 홀드아웃 영상 D를 운영 매핑으로 측정한다
- AC: AC-14
- 테스트: unit — tests/test_spike_manifest.py::test_manifest_d_labels_songs_and_closing_talk (D 챕터 제목 샘플로 `weak_labels` 규칙 확인; 017 A·B·C 테스트와 같은 방식)
- 수정 파일: data/spike-017/manifest.json (D 항목), scripts/spike_017.py (PANNs 행이 `panns.frame_labels`·`PANNS_MODEL`을 씀), data/spike-017/labels/Dx3uh5yxPnU.csv, data/spike-017/results.json (D)
- 커밋: feat(spike): measure the tuned classifier on a held-out video
- 메모: 디스크 확인 → `uv run python scripts/spike_017.py --video D`. 원곡 길이 조회(iTunes KR→US→MusicBrainz)는 1초 간격이라 몇 분 걸린다. 끝나면 `data/spike-017/audio/Dx3uh5yxPnU.*` 중 오디오가 지워졌는지 본다.
- [x] RED (매니페스트에 D 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T14 설계·계약·README에 확정값과 홀드아웃 수치를 적는다
- AC: AC-3, AC-14, AC-15
- 테스트: 없음 (문서; spec-verify가 코드 상수와 대조)
- 수정 파일: DESIGN.md (3장 "018 확정값"), docs/contracts/domains/segmentation.md (상태, 규칙 표 병합 간격, 포트 주석, ML 경계 표 018 완료), README.md (체크포인트 curl·환경 변수), specs/README.md (018 Done, ML 보류 표, 다음 차례 019), docs/prd.md (FR-14 행 018 링크)
- 커밋: docs(design): record the 018 classifier settings and holdout result
- [x] RED N/A (문서 태스크)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
