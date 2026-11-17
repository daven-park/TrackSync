# 033 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- 기능은 백엔드만 바뀐다. 프론트 앱 코드는 그대로이며 T6b·T6c는 기존 E2E의 Windows 표기·픽스처만 정렬한다. VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` (라인+브랜치 100%).
- **어디서 하나**: T1–T2는 맥에서 끝냈다(캐시가 맥에만 있음). T3부터는 GPU 컴퓨터에서 한다 — 환경·순서·멈출 지점은 [HANDOFF.md](HANDOFF.md).
- 테스트는 네트워크·실제 `data/`·실제 오디오·torch를 쓰지 않는다. 벡터는 손으로 만든 작은 단위 벡터(`np.float32`).
- `recognition_eval`은 numpy·pydantic·표준 라이브러리만. torch·모델 코드는 `scripts/spike_033.py`와 `data/spike-033/models/`(gitignore)에서만.
  pyproject·uv.lock은 바꾸지 않는다. CUDA torch와 모델 전용 패키지는 GPU 컴퓨터의 `.venv-gpu`에만 넣고 results의 `extraPackages`에 적는다.
- `scripts/spike_033.py`는 mypy·커버리지 밖이지만 ruff는 적용된다.
- 실행(T7~T10)은 디스크 여유 5GB 미만이면 멈춘다(CLEWS 준비 전에는 25GB). 오디오·벡터·체크포인트는 커밋하지 않는다. 프리뷰는 임베딩 직후 지운다.
- 한 명령이 10분을 넘길 것 같으면 모델별·단계별로 나눠 돌린다(스크립트 캐시로 재개).
- R9 재측정은 청크 설정 한 번 바꾸기까지. 시도마다 results.json `runs`에 남긴다.

## 기존 테스트 변경

033 기능의 기존 단언은 그대로 둔다. `tests/test_catalog_build.py`는 T1이 테스트를 더하고,
T5는 `tests/test_architecture.py`에 테스트 함수를 하나 더한다. Windows PC 선행 검증을 위해
T2a·T6a·T6b는 경로·서버 준비 대기·클립보드 표기만 정렬하고, T6c는 썸네일 픽스처의 외부 재생을 제거한다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T3 |
| AC-6 | T4 |
| AC-7 | T4 |
| AC-8 | T6 |
| AC-9 | T6 |
| AC-10 | T5 |
| AC-11 | T7, T8, T9 (스크립트), T10 (실행·데이터), T11 (문서) |

## 태스크

### T1 아티스트 확장은 확장 대상 아티스트 본인의 곡만 고른다
- AC: AC-1, AC-2
- 테스트: unit — tests/test_catalog_build.py::test_artist_finds_keep_only_the_expanded_artists_own_tracks (커버·다른 artistId 제외, `usable` 아닌 곡 제외, 순서 유지), 기존 `assemble_catalog` 테스트 통과로 AC-2
- 수정 파일: src/setlister/catalog/build.py (`artist_finds` 추가, main의 확장 루프가 사용)
- 커밋: feat(catalog): expand an artist only with that artist's own tracks
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 카탈로그와 정답표를 다시 만들고 바뀐 곡을 기록한다
- AC: AC-3
- 테스트: 데이터 — 단위 테스트 없음. 확인: `uv run python -m setlister.catalog.build`(캐시 사용) → `uv run python -m setlister.catalog.answers` 뒤
  400곡, `artist` 곡 제목에 `[Cover]`·`covered by` 없음, 032 스트림 41곡 `song_id` 유지, answers.csv가 032와 같은 53행·같은 정답(`git diff data/spike-017/answers.csv` 비어 있음).
  빠진/들어온 곡 목록을 spec.md "실행 결과"에 적는다
- 수정 파일: data/catalog.csv, data/catalog.meta.json, (바뀌면) data/spike-017/answers.csv, specs/033-embedding-bakeoff/spec.md
- 커밋: feat(catalog): rebuild the catalog without other singers' covers
- [x] RED N/A (데이터 태스크)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2a Windows에서 기존 검증을 실행할 수 있게 경로 표기를 맞춘다
- AC: — (선행 환경 정렬: GPU PC가 Windows이며, 기존 구조 검사가 POSIX 경로 문자열을 가정해 실패함)
- 테스트: unit — tests/test_architecture.py::test_job_ownership_is_checked_in_one_dependency (기존 실패를 RED로 사용)
- 수정 파일: tests/test_architecture.py (파일 경로 비교는 OS와 무관한 POSIX 표기로 정규화), specs/033-embedding-bakeoff/HANDOFF.md (실제 GPU·드라이브·설치 환경)
- 커밋: test(architecture): normalize ownership paths on Windows
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 정답표를 읽고 오디오 길이를 청크 창으로 나눈다
- AC: AC-4, AC-5
- 테스트: unit — tests/test_recognition_eval.py::test_load_answers_reads_song_none_and_skip_rows (tmp_path CSV), ::test_chunk_windows_align_the_last_window_to_the_end (parametrize: 45/20/10, 12/20/10, 40/20/10, 잘못된 인자 → ValueError)
- 수정 파일: src/setlister/pipeline/recognition_eval.py (새 파일: `AnswerKind`, `Answer`, `load_answers`, `chunk_windows`)
- 커밋: feat(pipeline): read the answer key and cut audio into chunk windows
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 청크 벡터로 곡 점수를 내고 정답 순위로 top-1·top-5·MRR을 낸다
- AC: AC-6, AC-7
- 테스트: unit — tests/test_recognition_eval.py::test_song_scores_take_the_best_chunk_pair_per_song (동점 → song_id 오름차순 포함), ::test_rank_metrics_count_song_queries_only (`rank_of` 없음 → None, 빈 입력 → None)
- 수정 파일: src/setlister/pipeline/recognition_eval.py (`song_scores`, `rank_of`, `RankMetrics`, `rank_metrics`)
- 커밋: feat(pipeline): rank catalog songs by their best chunk match
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 채점 모듈이 API·수집·DB·torch에 의존하지 않음을 지킨다
- AC: AC-10
- 테스트: unit — tests/test_architecture.py::test_recognition_eval_imports_no_api_ingest_db_or_torch (기존 import 검사 도우미 재사용)
- 수정 파일: tests/test_architecture.py
- 커밋: test(architecture): keep the recognition eval free of the API and torch
- [x] RED N/A (가드 테스트: 처음부터 통과해야 함. 일부러 import를 넣어 실패하는지 한 번 확인하고 되돌린다)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 leave-one-out 음성과 거절 지표(AUC·정밀도 0.9 임계값·채움 비율)를 낸다
- AC: AC-8, AC-9
- 테스트: unit — tests/test_recognition_eval.py::test_rejection_metrics_find_the_lowest_threshold_at_the_precision (AC-8 값, 동점 0.5, 양성/음성 비면 None, 만족하는 t 없음 → None), ::test_best_without_drops_the_answer_song (남는 곡 없음 → None)
- 수정 파일: src/setlister/pipeline/recognition_eval.py (`best_without`, `RejectionMetrics`, `rejection_metrics`)
- 커밋: feat(pipeline): measure how well top scores reject songs outside the catalog
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6a Windows 서버 준비 중 연결 시간 초과도 재시도한다
- AC: — (선행 환경 정렬: Windows에서는 서버가 뜨기 전 연결이 ConnectError 대신 ConnectTimeout을 냄)
- 테스트: e2e — tests/test_e2e_server.py::test_health_endpoint_responds_over_real_http (기존 실패를 RED로 사용, 실제 준비 뒤 HTTP 200 확인)
- 수정 파일: tests/test_e2e_server.py (준비 상태 폴링이 연결·응답 시간 초과도 재시도)
- 커밋: test(e2e): retry timeouts while the server starts on Windows
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6b 프론트 E2E가 Windows 경로와 클립보드 줄바꿈을 같은 의미로 비교한다
- AC: — (선행 환경 정렬: 경로 구분자와 OS 클립보드의 CRLF가 기존 LF 기대값과 다름)
- 테스트: e2e — frontend/e2e/data-root.spec.ts의 `points the pipeline at the e2e data root`, frontend/e2e/manual-tracklist.spec.ts의 `copies and edits a chapter alongside songs` (기존 실패를 RED로 사용)
- 수정 파일: frontend/e2e/data-root.spec.ts, frontend/e2e/manual-tracklist.spec.ts (경로·줄바꿈 비교 정규화, 앱 코드는 그대로)
- 커밋: test(e2e): normalize Windows paths and clipboard newlines
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6c 썸네일 픽스처가 실제 YouTube 플레이어를 띄우지 않는다
- AC: — (선행 검증 정렬: 028의 가짜 `fixture` 영상 id가 029의 실제 외부 플레이어로 넘어가 콘솔 오류를 냄)
- 테스트: e2e — frontend/e2e/thumbnail.spec.ts의 `keeps the result thumbnail fixed-size at 1280px`·`375px` (실제 `Invalid video id` 실패를 RED로 사용)
- 수정 파일: frontend/e2e/thumbnail.spec.ts (썸네일만 검증하는 메타데이터 픽스처의 sourceUrl을 null로 둠)
- 커밋: test(e2e): keep thumbnail fixtures independent of YouTube playback
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 스파이크 스크립트가 레퍼런스·쿼리 청크 벡터를 만들어 캐시한다 (chroma@0)
- AC: AC-11 (스크립트)
- 테스트: 스크립트 — 단위 테스트 없음 (커버리지·mypy 밖). 확인: `uv run ruff check .`, `--model chroma` 실행으로 `data/spike-033/vectors/chroma@0/w20h10/{refs,queries}.npz`가 생기고 프리뷰·청크 wav가 남지 않음.
  .gitignore에 `data/spike-033/*`, `!data/spike-033/results.json`
- 수정 파일: scripts/spike_033.py (새 파일), .gitignore
- 커밋: feat(spike): embed catalog previews and answer-key chapters in chunks
- [x] RED N/A (스크립트 태스크)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 Discogs-VINet·CQTNet 어댑터를 스크립트에 더한다
- AC: AC-11 (스크립트)
- 테스트: 스크립트 — 단위 테스트 없음. 확인: `uv run ruff check .`, 프리뷰 1곡으로 각 어댑터가 창마다 L2 정규화 벡터를 내는지 스모크 실행(결과는 커밋하지 않음).
  한 모델이 끝내 돌지 않으면 사유를 적고 그 모델은 T10에서 `{"error": …}`로 남긴다
- 수정 파일: scripts/spike_033.py
- 커밋: feat(spike): add Discogs-VINet and CQTNet chunk embedders
- [x] RED N/A (스크립트 태스크)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 CLEWS 어댑터를 스크립트에 더한다
- AC: AC-11 (스크립트)
- 테스트: 스크립트 — 단위 테스트 없음. 확인: `ruff check .`, 디스크 25GB 이상 확인 뒤 sony/clews 코드 + `clews.zip`(Zenodo 15045900) 준비, 프리뷰 1곡 스모크로 창마다 L2 정규화 벡터·VRAM 사용량 확인.
  VRAM이 모자라면 spec.md "미결 사항" 규칙(배치 줄이기 → CPU → 실행 불가)
- 수정 파일: scripts/spike_033.py
- 커밋: feat(spike): add the CLEWS chunk embedder
- [x] RED N/A (스크립트 태스크)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 네 모델로 정답표 전체를 재고 결정 규칙으로 고른다
- AC: AC-11 (데이터)
- 테스트: 데이터 — 확인: 모델마다 실행 뒤 `--report`로 `data/spike-033/results.json`에 R8 수치 전부와 `chosen`이 있음. R9 적용(재측정은 청크 설정 1회까지).
  끝나면 영상 오디오를 지우고(info.json 유지) `git status`에 오디오·npz·체크포인트가 없음
- 수정 파일: scripts/spike_033.py (필요 시), data/spike-033/results.json, specs/033-embedding-bakeoff/spec.md ("실행 결과")
- 커밋: feat(spike): run the 033 embedding comparison
- [x] RED N/A (실험·데이터 태스크)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T11 DESIGN.md·recognition.md·README에 임베딩 모델 결정을 기록한다
- AC: AC-11 (문서)
- 테스트: 문서 — spec-verify에서 DESIGN.md 3장 "곡 인식 임베딩 모델"의 표·선택·임계값 시작값·탈락 사유·한계, recognition.md 상태·한계, specs/README.md(033 Done, 020 행과 다음 차례)를 확인
- 수정 파일: DESIGN.md, docs/contracts/domains/recognition.md, specs/README.md
- 커밋: docs(design): choose the embedding model for song recognition
- [x] RED N/A (문서 태스크)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
