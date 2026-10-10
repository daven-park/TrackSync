---
id: "022"
title: 설계 원칙 정렬 리팩터링 (상태 enum · 계층 · ML 의존성 분리 · 엄격한 타입)
status: Done
milestone: 횡단
domains: [ING, IDN]
prd: [NFR-01, NFR-11]
depends_on: ["005"]
---

# 022 설계 원칙 정렬 리팩터링

## 배경
CONTRIBUTING.md 3.1(설계 원칙)을 추가하면서 001~005 구현을 대조한 결과, 아래 네 가지가 원칙과 어긋난다.
동작은 바꾸지 않는다 — 기존 테스트가 동작을 고정한 상태에서 구조만 고친다.

1. **상태 문자열이 흩어져 있다.** `"queued"`, `"segmenting"`, `"done"` 같은 리터럴이 `api/routers/jobs.py`(24),
   `ingest/pipeline.py`(11), `ingest/resume.py`(8), `ingest/orchestrator.py`(2)에 있다. `SourceRecord.status`와
   `ChunkRecord.status`가 `Mapped[str]`이라 오타를 mypy가 못 잡는다. `platform`(`"youtube"`/`"upload"`)도 같다.
2. **의존 방향이 뒤집혀 있다.** 도메인 패키지 `ingest/`(orchestrator·pipeline·resume)가 `setlister.api.models`와
   `setlister.api.database`를 import한다 (원칙 D).
3. **API 서버가 ML 라이브러리를 끌고 다닌다.** `librosa`(numba·scipy 동반)와 `numpy`가 기본 의존성인데, 쓰는 곳은
   `features/`·`index/`·`pipeline/`(오프라인 ML)뿐이다.
4. **타입 검사가 strict가 아니다.** `mypy --strict`로 돌리면 `no-any-return` 2곳(`features/datacos_loader.py:33`,
   `api/routers/auth.py:30`)이 나온다. `typing.Any`를 막는 lint 규칙이 없다. numpy 배열이 맨 `np.ndarray`로
   주석돼 있다. 프론트엔드 ESLint에서 `no-explicit-any`가 error로 고정돼 있지 않다.

## 사용자 스토리
- 이 코드를 계속 확장할 개발자로서, 상태값 오타·계층 역전·애매한 타입을 도구가 먼저 잡아 주길 원한다.

## 요구사항
- R1. Source 상태·Chunk 상태·Source 플랫폼을 `StrEnum`(`SourceStatus`, `ChunkStatus`, `Platform`)으로 정의하고,
  ORM 컬럼이 그 타입으로 읽고 쓴다. 저장되는 문자열 값은 지금과 같다(기존 DB 그대로 호환).
- R2. ORM 모델·DB 연결을 `setlister.db` 패키지로 옮겨, 도메인 패키지(`ingest`·`features`·`index`·`pipeline`·
  `catalog`·`db`)가 `setlister.api`를 import하지 않는다.
- R3. `librosa`·`numpy`를 의존성 그룹 `ml`로 옮기고(개발 기본 설치에는 포함), `api`·`ingest`·`db`는 이들을
  import하지 않는다.
- R4. mypy를 strict로, ruff에 `ANN401`·`TID251`(`typing.Any` 금지)을 켜고, 기존 위반과 맨 `np.ndarray` 주석을 고친다.
- R5. 프론트엔드 ESLint에서 `@typescript-eslint/no-explicit-any`를 error로 고정한다.
- R6. 동작은 바뀌지 않는다 — 기존 테스트 전부 통과, 커버리지 100% 유지.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `SourceRecord`(status·platform)와 `ChunkRecord`(status)를 enum 값으로 저장, When 새 세션에서 읽으면, Then 각 필드가 해당 `StrEnum` 인스턴스이고 문자열 값이 같다 (parametrize) | R1 | unit |
| AC-2 | Given 세 enum, Then 값 집합이 ERD의 상태·플랫폼 집합과 정확히 같다 (`SourceStatus` 7개, `ChunkStatus` 4개, `Platform` 2개) | R1 | unit |
| AC-3 | Given `src/setlister/{ingest,features,index,pipeline,catalog,db}`의 모든 모듈, When AST로 import를 모으면, Then `setlister.api`로 시작하는 import가 없다 | R2 | unit |
| AC-4 | Given `src/setlister/{api,ingest,db}`의 모든 모듈, When AST로 import를 모으면, Then `librosa`·`numpy` import가 없다. 그리고 `pyproject.toml`에서 둘은 `project.dependencies`에 없고 `ml` 그룹에 있다 | R3 | unit |
| AC-5 | Given `pyproject.toml`, Then mypy `strict = true`, ruff `select`에 `ANN401`, `TID251` banned-api에 `typing.Any`가 있다 (설정이 느슨해지는 회귀를 막는 가드. 실제 통과는 test-pipeline 1·3단계) | R4 | unit |
| AC-6 | Given `src/setlister`의 모든 모듈, When AST로 타입 주석을 모으면, Then 첨자 없는 `np.ndarray`가 없다 | R4 | unit |
| AC-7 | Given `frontend/eslint.config.mjs`, When 설정을 불러오면, Then `@typescript-eslint/no-explicit-any`가 `"error"`다 | R5 | unit (Vitest) |
| AC-8 | Given 리팩터링 후, When test-pipeline 백엔드·프론트엔드 전 단계를 돌리면, Then 기존 테스트가 이름 그대로 전부 통과하고 커버리지 100%다 (import 경로 변경 외 테스트 기대값 수정 없음) | R6 | unit + integration + e2e |

## 계약
[contract.md](contract.md).

## 데이터 변경
스키마·값 변화 없음. 상태·플랫폼 컬럼은 여전히 문자열로 저장된다(`native_enum=False`). ERD의 모델 위치 표기만
`api/models.py` → `db/models.py`로 바뀐다.

## 범위 밖
- ML 모델 Protocol·결과 타입 정의 — 015/017에서 실제 결과 타입(`SegmentSpan`)과 함께.
- 설정 객체(`DATA_ROOT`·실행기·엔진 전역 변수 대체) — 배포 환경이 둘 이상이 될 때.
- 라우터의 진행 표현(`progressText`·`steps`) 로직 이동 — 표현 계층이 맞는 자리라 그대로 둔다.
- Done 스펙(001~005) 문서의 옛 경로 표기 — 이력이므로 고치지 않는다.

## 미결 사항
없음.

## 검증 기록

- 날짜: 2026-10-10
- 커밋 범위: `d3c9665..43cc198` (구현 984c292~43cc198, 태스크 T1~T12)
- 백엔드 (test-pipeline 1~7 전 단계): ruff check·format 통과, mypy(strict) 통과, unit 132 passed, integration 43 passed,
  전체 `175 passed, 3 deselected` + 커버리지 TOTAL 809 stmts / 118 branches 100% (Miss 0, BrPart 0), e2e 3 passed
  (착수 전 기준선은 144 passed — 늘어난 31개는 새 가드·enum 테스트뿐이고 기존 144개는 이름·기대값 그대로 통과)
- 프론트엔드: lint·typecheck 통과, Vitest 4 files / 10 tests passed, Statements 23/23 · Branches 14/14 ·
  Functions 9/9 · Lines 23/23 (100%), `next build` 성공, Playwright 2 passed
- 이 스펙은 UI를 바꾸지 않으므로 브라우저 화면 확인은 하지 않았다 (Playwright e2e가 실서버로 카탈로그·로그인 화면을 확인)

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | tests/test_ingestion_models.py::test_source_status_and_platform_round_trip_as_enum_members (21 케이스), ::test_chunk_status_round_trips_as_an_enum_member (4 케이스) | PASSED |
| AC-2 | tests/test_db_enums.py::test_status_and_platform_enums_match_the_erd_value_sets | PASSED |
| AC-3 | tests/test_architecture.py::test_domain_packages_do_not_import_the_api_layer | PASSED |
| AC-4 | tests/test_architecture.py::test_api_ingest_and_db_do_not_import_ml_libraries, ::test_ml_libraries_live_in_the_ml_dependency_group | PASSED |
| AC-5 | tests/test_architecture.py::test_pyproject_enforces_strict_typing_and_bans_any (+ test-pipeline 1·3단계) | PASSED |
| AC-6 | tests/test_architecture.py::test_no_bare_ndarray_annotations | PASSED |
| AC-7 | frontend/src/eslint-config.test.ts "eslint config > fails the lint on an explicit any" | PASSED |
| AC-8 | 기존 테스트 144개 전부 + e2e 3 + 프론트 기존 테스트 + Playwright 2 | PASSED |

계약 대조: 내부 인터페이스(`db/database.py`·`db/models.py`, enum 3개, 컬럼 타입, `native_enum=False` +
`values_callable`), 의존성 그룹·`default-groups`, mypy/ruff/ESLint 설정이 contract.md와 같다. 옛 `setlister.api.models`·
`setlister.api.database`는 삭제됐고 재export가 없다. numpy 주석은 계약의 "dtype 명시"를 코드가 실제로 만드는 dtype에 맞춰
적용했다 (`synthetic.py`는 `float64`, 입력 dtype을 강제하지 않는 곳은 `np.floating`) — `float32`로 강제하면 값이 바뀌어
AC-8을 어기기 때문이다. 설계 원칙 점검: 이 스펙 diff에 `Any`·`# type: ignore`·`cast`·소스의 상태 문자열 리터럴 없음,
도메인 → `setlister.api` import 없음, 구현이 하나뿐인 새 추상화 없음.
