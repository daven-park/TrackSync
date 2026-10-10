# 022 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통:
- **리팩터링 스펙이다 — 동작을 바꾸지 않는다 (AC-8).** 기존 테스트는 이름·기대값을 그대로 둔다. 테스트에서 바꾸는 것은
  import 경로와 monkeypatch 대상 문자열뿐이다. 기대값을 바꿔야 할 것 같으면 멈추고 동작 변경으로 보고한다.
- 모든 커밋은 pre-commit 훅(ruff·mypy·pytest 100%)을 통과해야 하므로, **RED인 가드 테스트는 그것을 GREEN으로 만드는
  변경과 같은 커밋**에 들어간다 (RED는 커밋 전에 눈으로 확인). 가드 테스트는 `tests/test_architecture.py`(unit)에
  태스크마다 하나씩 쌓는다.
- 순수 이동·치환 태스크는 기존 테스트가 이미 동작을 고정한다 — RED는 새 가드 테스트가 실패하는 것, 가드가 없는
  태스크는 `N/A (사유)`로 적고 가짜 RED를 만들지 않는다.
- 테스트가 실제 `data/`를 건드리지 않게 기존 `isolated_data_root` 픽스처(`setlister.ingest.pipeline.DATA_ROOT` 패치)를
  그대로 쓴다. 이 스펙은 새로운 DB 스키마 변화가 없다 (enum 컬럼도 VARCHAR).
- VERIFY (백엔드): `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q`.
  프론트엔드를 건드린 T11만 `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`.
- AC-8(동작 불변)은 모든 태스크의 VERIFY(기존 테스트 전부 + 100%)와 spec-verify의 test-pipeline 전 단계(e2e 포함)가 덮는다.
  별도 태스크는 없다 — 새 동작이 없다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T5 (T4는 선행 치환) |
| AC-2 | T3 |
| AC-3 | T2 (T1은 선행 이동) |
| AC-4 | T7 |
| AC-5 | T9 (T8은 선행 수정) |
| AC-6 | T10 |
| AC-7 | T11 |
| AC-8 | T1~T11 VERIFY + spec-verify (T12는 문서) |

## 태스크

### T1 `api/database.py`를 `db/database.py`로 옮긴다
- AC: — (선행 리팩터링: AC-3의 `db` 패키지 만들기 — 모듈 하나씩 옮겨 커밋을 작게 유지)
- 테스트: unit — 기존 `tests/test_database.py` 외 `setlister.api.database`를 import하는 모든 테스트의 import 경로와
  `patch("setlister.api.database.create_engine")` 문자열을 `setlister.db.database`로 바꾼다 (기대값 불변)
- 수정 파일: src/setlister/db/__init__.py, src/setlister/db/database.py (옛 `api/database.py` 삭제), 그리고 src의
  모든 `from setlister.api.database import …` 줄 (이동의 기계적 결과라 파일 수가 크다 — 로직 변경 없음)
- 커밋: refactor(db): move database module from api to db package
- 유형: 확인 테스트 — 기존 테스트가 동작을 고정한다. RED는 N/A (순수 이동, 새 가드는 T2)
- [x] RED N/A (순수 이동 — 기존 테스트가 동작을 고정, 새 가드는 T2)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 도메인 패키지는 `setlister.api`를 import하지 않는다 (`api/models.py` → `db/models.py` 이동)
- AC: AC-3
- 테스트: unit — tests/test_architecture.py::test_domain_packages_do_not_import_the_api_layer
  (`ingest·features·index·pipeline·catalog·db`의 모든 모듈을 AST로 읽어 `setlister.api` import가 없음을 확인.
  상대 import는 패키지 기준으로 풀어서 검사). 기존 테스트는 import 경로·patch 문자열만 `setlister.db.models`로 변경
- 수정 파일: src/setlister/db/models.py (옛 `api/models.py` 삭제), 그리고 src의 모든
  `from setlister.api.models import …` 줄 (기계적 결과)
- 커밋: refactor(db): move ORM models to db package so the domain layers stop importing the api layer
- [x] RED (guard fails: 8 imports of setlister.api.* in ingest/)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 `SourceStatus`·`ChunkStatus`·`Platform`의 값 집합이 ERD와 같다
- AC: AC-2
- 테스트: unit — tests/test_db_enums.py::test_status_and_platform_enums_match_the_erd_value_sets
- 수정 파일: src/setlister/db/models.py
- 커밋: feat(db): define SourceStatus, ChunkStatus and Platform StrEnums
- [x] RED (ImportError: cannot import name 'ChunkStatus')  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 수집 코드(`ingest/`)가 상태 문자열 리터럴 대신 enum 멤버를 쓴다
- AC: — (선행 리팩터링: AC-1 — 컬럼이 enum이 되기 전에 대입·비교를 enum으로 바꿔 mypy를 초록으로 유지)
- 테스트: unit — 기존 `tests/test_resume.py`·`test_youtube_pipeline.py`·`test_upload_pipeline.py`·`test_orchestrator.py`가
  동작을 고정한다 (`StrEnum == str`이라 단언 불변)
- 수정 파일: src/setlister/ingest/pipeline.py, src/setlister/ingest/resume.py, src/setlister/ingest/orchestrator.py
  (같은 치환 하나라 3개 — `INCOMPLETE_SOURCE_STATUSES`도 enum 튜플로, 쓰는 모듈이 resume 하나뿐이라 그 자리에 둔다)
- 커밋: refactor(ingest): use status enum members instead of string literals
- 유형: 확인 테스트 — 기존 테스트가 이미 통과하는 순수 치환. RED는 N/A
- [x] RED N/A (순수 치환 — 기존 테스트가 이미 통과, 새 가드 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T5 Source·Chunk의 status와 Source의 platform을 enum으로 저장하고 enum으로 읽는다
- AC: AC-1
- 테스트: unit — tests/test_ingestion_models.py::test_status_and_platform_round_trip_as_enum_members (parametrize:
  SourceStatus 7개, ChunkStatus 4개, Platform 2개 + None)
- 수정 파일: src/setlister/db/models.py (`sqlalchemy.Enum(..., native_enum=False,
  values_callable=lambda e: [m.value for m in e])`)
- 커밋: refactor(db): type status and platform columns with the StrEnums
- [x] RED (isinstance('failed', SourceStatus) false — 컬럼이 아직 plain str)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 작업 라우터가 상태·플랫폼 리터럴 대신 enum 멤버를 쓴다
- AC: — (AC-1 후속 정리: R1 "소스 코드의 상태·플랫폼은 enum 멤버"). `_progress_text`·`_steps`의 매개변수 타입도 `SourceStatus`
- 테스트: integration — 기존 `tests/test_job_status.py`·`test_jobs_youtube.py`·`test_jobs_video.py`·`test_timeline.py`가
  응답 JSON의 상태 문자열이 그대로임을 고정한다 (기대값 불변)
- 수정 파일: src/setlister/api/routers/jobs.py
- 커밋: refactor(api): use status and platform enums in the jobs router
- 유형: 확인 테스트 — 기존 테스트가 이미 통과하는 순수 치환. RED는 N/A
- [x] RED N/A (순수 치환 — 기존 테스트가 이미 통과, 새 가드 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 `librosa`·`numpy`는 `ml` 그룹에만 있고 `api`·`ingest`·`db`는 import하지 않는다
- AC: AC-4
- 테스트: unit — tests/test_architecture.py::test_api_ingest_and_db_do_not_import_ml_libraries,
  tests/test_architecture.py::test_ml_libraries_live_in_the_ml_dependency_group
- 수정 파일: pyproject.toml, uv.lock (`uv lock` → `uv sync`) — 소스 코드 변경 없음
- 커밋: build(deps): move librosa and numpy to the ml dependency group
- [x] RED (ml 그룹 단언 실패: librosa/numpy가 project.dependencies에 있음 — import 가드는 이미 통과)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T8 `mypy --strict`가 지적한 `no-any-return` 두 곳을 고친다
- AC: — (선행 리팩터링: AC-5 — strict를 켜기 전에 기존 위반 제거)
- 테스트: unit — 기존 `tests/test_datacos_loader.py`·`tests/test_auth.py`가 동작을 고정. RED는 `uv run mypy --strict`가
  `features/datacos_loader.py`·`api/routers/auth.py`에서 `no-any-return`을 내는 것
- 수정 파일: src/setlister/features/datacos_loader.py, src/setlister/api/routers/auth.py
- 커밋: refactor(types): narrow third-party return values so mypy --strict passes
- [x] RED (uv run mypy --strict: no-any-return 2건 — datacos_loader.py:33, routers/auth.py:30)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T9 mypy strict와 ruff `ANN401`·`TID251`(`typing.Any` 금지) 설정이 켜져 있다
- AC: AC-5
- 테스트: unit — tests/test_architecture.py::test_pyproject_enforces_strict_typing_and_bans_any
- 수정 파일: pyproject.toml (strict는 기존 개별 플래그를 포함하므로 정리). 새 lint 위반이 나오면 같은 커밋에서 소스를 고친다
- 커밋: build(lint): enable mypy strict and ban typing.Any with ruff ANN401 and TID251
- [x] RED (pyproject에 strict·ANN401·TID251 없음 → 단언 실패)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T10 numpy 배열 주석은 dtype을 명시한다 (맨 `np.ndarray` 없음)
- AC: AC-6
- 테스트: unit — tests/test_architecture.py::test_no_bare_ndarray_annotations
- 수정 파일: src/setlister/features/base.py, chroma.py, synthetic.py, src/setlister/index/vector_store.py
  (같은 주석 치환 하나라 4개. `datacos_loader.py`는 T8에서 이미 `npt.NDArray[np.floating]`으로 바꿨다.
  dtype은 코드가 실제로 만드는 값에 맞춘다 — synthetic은 `float64`, 나머지는 입력 dtype을 강제하지 않으므로
  `np.floating`. `float32`로 강제하면 값이 바뀌어 AC-8 위반이다)
- 커밋: refactor(types): annotate numpy arrays with their dtype
- [x] RED (가드 실패: 맨 np.ndarray 7곳 — base/chroma/synthetic/vector_store)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T11 프론트엔드 ESLint는 `@typescript-eslint/no-explicit-any`를 error로 고정한다
- AC: AC-7
- 테스트: unit (Vitest) — frontend/src/eslint-config.test.ts + `it("fails the build on explicit any")`.
  방식: `import { ESLint } from "eslint"`로 `calculateConfigForFile`을 불러 실제 적용 규칙의 심각도(`2`)를 확인한다
  (`eslint.config.mjs`를 직접 import하지 않아 mjs 타입·플러그인 로딩에 의존하지 않고, 확장 설정이 덮어쓴 값까지 본다)
- 수정 파일: frontend/eslint.config.mjs
- 커밋: build(lint): pin @typescript-eslint/no-explicit-any to error in the frontend
- 유형: 확인 테스트 — `eslint-config-next/typescript` 프리셋이 이미 error라 처음부터 통과한다. 가드가 실제로 막는지는
  설정을 `off`로 바꿔 테스트가 실패함을 확인했다 (실패 후 원복)
- [x] RED N/A (eslint-config-next/typescript 프리셋이 이미 error라 처음부터 통과 — 가드 유효성은 규칙을 off로 바꿔 테스트가 실패함을 확인: expected [ +0 ] to deeply equal [ 2 ])  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T12 문서의 모델 위치·계층·상태값 표기를 새 구조에 맞춘다
- AC: — (문서 갱신: contract.md "문서 갱신")
- 테스트: 없음 (문서만). 검증은 grep으로 옛 경로 `api/models`·`api/database`가 Done 스펙 001~005와 022 밖에 남지 않음을 확인
- 수정 파일: docs/erd.md, CONTRIBUTING.md(4장 구조·4.1 상태 표), README.md(구성), specs/012·015·016의 contract.md·tasks.md
- 커밋: docs: point model and database paths at the db package and mention the status enums
- [x] RED N/A (문서만 — 옛 경로 grep이 Done 001~005·022 밖에서 비어 있음을 확인)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
