# 114 태스크

이 스펙의 태스크는 T1~T4이다. 제품 파일은 새 모듈 `src/setlister/tracking/outbox_inspect.py` 하나만,
테스트는 `tests/outbox_inspect_fixtures.py`(새)·`tests/test_outbox_inspect_open.py`(새, integration)·`tests/test_outbox_inspect_report.py`(새, unit)·`tests/test_outbox_inspect_read.py`(새, integration)·`tests/test_outbox_inspect_cli.py`(새, integration)만 바꾼다.
T1이 만든 `test_outbox_inspect_open.py`는 T2에서 import 집합 줄 하나와 그 import 목록만 다시 바뀐다(contract 1절 "단계별 검사 방식", 2026-12-23 정정). 그 밖의 태스크는 앞 태스크의 테스트 파일을 고치지 않는다.
요청 단위 `requeue`·폐기·정리·보존 기한·Dev·문서 정리는 spec.md "범위 밖" FO-1~FO-7이다. **114는 outbox를 바꾸지 않고, 환경·시계·네트워크를 읽지 않는다.**

## 공통

- **시작 조건: 충족.** spec.md "결정" D1~D11·K1~K7이 2026-12-23 권고 그대로 총괄 승인됐다(`57405e5` 기준, 오프라인 조회 한정, spec `status: Planned`). T1부터 순서대로 시작한다.
  106 C2(멈춘 행 폐기 방침)는 시작 조건이 아니고 사용자 결정 대기다. 114는 C2를 추정하지 않는다. 활성화·삭제·`requeue`·전송자·실제 데이터·네트워크·Dev는 승인 범위 밖이다.
- **구현은 Codex**(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처·SQL 열 목록은 [contract.md](contract.md) 1~6절에서 **그대로 복사**한다.
- 기준: `c0c5cc4`(113 Done) 위 114 설계 `57405e5`와 그 승인 기록 커밋.
- **수정 파일이 아닌 것**: 새 파일 밖의 `src/setlister/tracking/*`(`outbox.py`·`spool.py`·`sender.py`·`lifecycle.py`·`rest.py`·`artifacts.py` 포함), `src/setlister/pipeline/*`(113 `backfill.py` 포함), `api/*`·`ingest/*`·`db/*`·`segmentation/*`·`recognition/*`, `scripts/*`,
  기존 테스트와 도우미(`tests/tracking_spool_fixtures.py`·`tests/tracking_artifact_fixtures.py`·`tests/backfill_fixtures.py`는 import만), `tests/test_architecture.py`, `tests/conftest.py`, `pyproject.toml`·`uv.lock`·`deploy/`·`docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- **기존 테스트 보존**: 매 태스크 GREEN 뒤 `pytest --no-cov -q tests/test_architecture.py tests/test_tracking_outbox.py tests/test_tracking_spool_outbox.py tests/test_tracking_upload_outbox.py tests/test_tracking_lifecycle.py tests/test_backfill_read_only.py`를 고치지 않은 채 통과시킨다.
- 테스트 티어: `test_outbox_inspect_report.py`는 `pytestmark = pytest.mark.unit`(DB·파일 없음, 모델 직접 생성). 나머지 셋은 `pytestmark = pytest.mark.integration`(임시 **파일** DB — CONTRIBUTING 5.2).
  임시 파일은 `tmp_path` 아래만. 실제 outbox·DB·`data/`·`.env`·네트워크·서브프로세스·`TestClient`·`time.sleep` 없음. 공통 입력은 `tests/outbox_inspect_fixtures.py`에서만(`from outbox_inspect_fixtures import …`, 테스트 파일 사이 import 금지). 원문 자리에는 합성 `SECRET`·`PATH_TOKEN`만.
- 백엔드 VERIFY: `.venv/Scripts`를 PATH 앞에 두고 `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q`(라인·브랜치 100%).
  설치·`uv sync`·락파일 변경 금지.
- `Any`·맨 컬렉션·`# type: ignore`·`model_construct`·새 `# pragma: no cover` 금지(`if __name__ == "__main__":`만 pyproject 제외). 새 pydantic 모델은 `SpoolSummary`·`StoppedRow`·`OutboxInspection` 셋, 새 Protocol·추상 클래스 없음. 로그 없음.
- 쓰기 금지 확인: 제품 모듈은 `make_outbox_engine`·`ensure_outbox_schema`·`TrackingOutbox`·`resolve_outbox_path`를 부르지 않는다. 테스트는 반례·시드에서만 쓴다.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |

## 태스크

### T1 outbox를 바꾸지 않는 읽기 전용 연결로 연다
- 담당: Codex
- AC: AC-1
- 테스트: integration — tests/test_outbox_inspect_open.py::test_read_only_uri_escapes_the_path, tests/test_outbox_inspect_open.py::test_closed_wal_outbox_reads_without_changing_the_main_file, tests/test_outbox_inspect_open.py::test_unavailable_outboxes_are_not_created, tests/test_outbox_inspect_open.py::test_unescaped_uri_counterexample_creates_a_file, tests/test_outbox_inspect_open.py::test_product_engine_counterexamples_write, tests/test_outbox_inspect_open.py::test_open_module_imports_and_dependency_direction
- 수정 파일: src/setlister/tracking/outbox_inspect.py, tests/outbox_inspect_fixtures.py, tests/test_outbox_inspect_open.py
- 메모:
  - contract 2절 `INSPECT_BUSY_TIMEOUT_SECONDS`·`OutboxUnavailableError`·`outbox_read_only_uri`·`open_outbox_read_only`. 6.2절 표 전부.
  - 도우미(contract 6.1): 다시 내보내기, 키 상수 셋, `seed_inspection_outbox`·`closed_outbox`(T1이 만듦 — 6.1 표 그대로), `inject_on`·`traced`는 T3 몫.
  - 반례 테스트(6.2 "제품 엔진" (a)~(d))는 제품 엔진이 왜 금지인지 고정한다. 제품 엔진 동작이 표와 다르면 고치지 말고 멈추고 보고한다.
  - 닫힌 WAL 보조 파일(`-shm`·`-wal` 0 B)은 D2 부작용으로 **기대값**이다. `fingerprint`는 폴더 전체를 보므로 본 파일 항목 같음 + 새 항목 이름·크기를 따로 확인한다.
  - RED: 모듈 없음 → `ImportError`. GREEN 뒤 기존 테스트 보존 목록.
- 커밋: feat(tracking): open the outbox read-only without touching it
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`fb4a487`. Claude 독립 검토 **통과(결함 0건)**: `test_outbox_inspect_open.py` 6 + 기존 보존 목록(`test_architecture`·`test_tracking_outbox`·`test_tracking_spool_outbox`·`test_tracking_upload_outbox`·`test_tracking_lifecycle`·`test_backfill_read_only`) 합 185 passed(`--no-cov`), 변경 세 파일 `ruff check`·`ruff format --check`·전체 `mypy`(117 files) 통과, `agent_scope.py --range 5a1b9c9..fb4a487` rc=0, 커밋 변경 파일 3개(태스크 `수정 파일` 그대로), `c0c5cc4..HEAD`에서 이 셋과 114 스펙 폴더 밖 변경 0건, 트레일러 `Task: 114-T1`·`Co-Authored-By: Codex`. RED(`ModuleNotFoundError`) → GREEN 6 passed(첫 실행 1 failed는 아래 관찰 1, ruff SIM117 2건 수정) → 회귀 179 passed → 전체 VERIFY 2423 passed·100%(TOTAL 7916문·1754분기, `outbox_inspect.py` 29문·6분기)·훅 통과는 Codex 원문 로그(`.agent-reports/114-T1/*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 계약 2절 — `INSPECT_BUSY_TIMEOUT_SECONDS = 2.0`, 오류 문구 하나(`"tracking outbox is unavailable"`, 경로·SQLite 메시지 없음, `from None`). URI는 `as_posix()` → 앞 `/` 보충 → `quote(safe="/:")` → `?mode=ro`만(질의 인자 추가 없음). 열기 순서 `resolve(strict=True)`(`OSError`·`ValueError`·`is_file()` 거짓 → 거절) → `connect(uri=True, isolation_level=None, timeout=2.0)` → `PRAGMA query_only=ON` → `sqlite_master` count, `sqlite3.Error`면 연결을 닫고 거절. `journal_mode`·`synchronous`·`foreign_keys`·`busy_timeout` PRAGMA 없음. 모듈 import `{re, sqlite3, pathlib.Path, urllib.parse.quote}`(1절 부분집합, `re`는 `startswith` 대신 `re.match` — T2 `LAST_ERROR_PATTERN`이 쓸 이름이라 집합 변화 없음), 금지 이름·`immutable`·`nolock` 원문 없음, `src/` 역방향 import 0건.
    6.1절 도우미: 다시 내보내기 전부·키 상수 넷·`seed_inspection_outbox`가 표 순서·시각 그대로(스풀 4857·3434 B를 `assert`, 각 `claim_next`가 기대 키인지 `assert`), `ODD_KEY` 변조·`FINALIZED_KEY`·전 행 `opening_tags`/`run_name`/`lease_owner` SQL, `closed_outbox`가 보조 파일 없음 확인. 6.2절 표 전부가 테스트에 있다: URI 두 입력 문자열 그대로, `SPECIAL_NAME`(공백·`#`·`&mode=rw`·`%25`·한글·`PATH_TOKEN`) 닫힌 v2를 열어 멈춘 행 4·`INSERT`/`UPDATE`/`journal_mode=DELETE` `OperationalError`·본 파일 지문(크기·mtime·sha256) 같음·새 항목 `-shm`(32768)·`-wal`(0)뿐, 없는 경로·폴더·DB 아닌 파일 거절·폴더 지문 그대로(+`connect` 실패 분기), 반례 이스케이프 없는 URI·제품 엔진 (a)~(d) 모두 재현.
    탐침(저장소 밖 임시 테스트, 제품 미수정, `tmp_path` 합성 파일만, 5 passed): (1) v1 파일(`user_version` 1·스풀 표 없음)을 읽기 전용으로 열어도 버전·표 그대로, 본 파일 지문 같음(새 항목은 v1도 WAL이라 `-shm`·`-wal` 0 B — D2와 같음). (2) 쓰는 연결이 체크포인트 없이 `-wal`에만 커밋한 행이 보이고(멈춘 행 5) 본 파일 그대로 — `immutable` 반례(spec 관찰 3)를 피함. (3) delete 모드 파일·0 B 파일은 열리되 쓰기 거절, 새 항목 0건(0 B 파일 거절은 T3 `unsupported_schema` 몫). (4) 상대 경로(cwd 기준)로 열리고 NUL 포함 경로는 거절·파일 없음. (5) 거절 예외는 `__cause__ None`·`__suppress_context__`지만 `__context__`에 원래 `FileNotFoundError`(경로 포함)가 남는다 — 계약 2절 "문구에 경로 없음"은 지키며 T4가 예외를 출력하지 않으므로 결함 아님(T4 검토에서 stderr 빔 확인).
  - 관찰(결함 아님): 1) Windows는 경로 구성 요소 끝 공백을 지워 이스케이프 없는 반례가 `sp ace `가 아니라 `sp ace` 파일을 만든다. 테스트가 이름 대신 `samefile(tmp_path / "sp ace ")`로 비교해 6.2 "`sp ace `로 시작"을 두 OS에서 같은 뜻으로 고정했다. 2) (c) 반례는 `ensure_outbox_schema` 뒤 버전 2·스풀 표만 보고 앞 상태(1·표 없음)는 `make_v1_outbox`에 맡긴다 — 탐침 (1)로 앞 상태를 확인했다. 3) UNC(`\\host\share`) 경로의 URI(`file://host/…`)는 113과 같은 규칙이며 이 검토에서 시험하지 않았다(FO-4 공통화 때 함께). T2 착수 조건 충족.

### T2 멈춘 행 보고서는 허용된 필드만 결정적으로 렌더링한다
- 담당: Codex
- AC: AC-2
- 테스트: unit — tests/test_outbox_inspect_report.py::test_known_error_formats_pass_through, tests/test_outbox_inspect_report.py::test_other_errors_are_unrecognized, tests/test_outbox_inspect_report.py::test_error_allowlist_matches_the_writers, tests/test_outbox_inspect_report.py::test_unknown_enum_values_are_unrecognized, tests/test_outbox_inspect_report.py::test_models_refuse_unprintable_values, tests/test_outbox_inspect_report.py::test_report_has_exactly_the_contract_keys, tests/test_outbox_inspect_report.py::test_report_carries_no_private_text, tests/test_outbox_inspect_report.py::test_empty_report, tests/test_outbox_inspect_report.py::test_refusal_report_is_the_reason_only, tests/test_outbox_inspect_report.py::test_report_module_imports
- 수정 파일: src/setlister/tracking/outbox_inspect.py, tests/outbox_inspect_fixtures.py, tests/test_outbox_inspect_report.py, tests/test_outbox_inspect_open.py
- 메모:
  - **2026-12-23 정정(첫 시도 STOPPED, 편집 전)**: T1 테스트 `test_outbox_inspect_open.py`의 `assert imports == {T1 집합 4개}`가 모듈 전체를 정확히 비교해, T2가 contract 3절에 필요한 `pydantic` 등을 import하면 깨지는데 그 파일이 T2 수정 파일 밖이었다. 설계를 고쳤다(contract 1절 "단계별 정확한 import 집합"·"단계별 검사 방식", 6.1·6.3):
    - 도우미에 `INSPECT_MODULE_IMPORTS`(T2 집합 20개, `frozenset({...})` 문자 그대로)와 `inspect_module_imports()`를 더하고 `__all__`에 넣는다.
    - `tests/test_outbox_inspect_open.py`는 **두 곳만** 바꾼다: `from outbox_inspect_fixtures import LIVE_KEY, …` 한 문장에 `INSPECT_MODULE_IMPORTS` 추가(ruff isort 순서·format 줄바꿈은 따름), `assert imports == {"re", "sqlite3", "pathlib.Path", "urllib.parse.quote"}` → `assert imports == INSPECT_MODULE_IMPORTS`. 같은 파일의 다른 줄(집합 계산·쓰지 않는 이름·`immutable`/`nolock`·역방향 import·다른 테스트 5개)은 고치지 않는다. 검토는 `git diff fb4a487 -- tests/test_outbox_inspect_open.py`가 이 두 곳뿐인지 본다.
    - `test_report_module_imports`는 `inspect_module_imports() == INSPECT_MODULE_IMPORTS`. 제품 모듈이 T2 집합 밖 이름을 꼭 써야 하거나 표의 이름이 안 쓰이면(ruff `F401`) 표를 고치지 말고 멈추고 보고한다. `from __future__`·`typing.Self` 없음(검사기 반환 주석은 따옴표 클래스 이름).
  - RED: 새 이름 없음 → `ImportError`(상수를 먼저 T2 집합으로 바꾸면 T1 import 테스트도 RED — 기대값). GREEN 뒤 `test_outbox_inspect_open.py` 6개도 통과해야 한다.
  - contract 3절 상수·`InspectRefusal`·`InspectRefused`·`known_value`(PEP 695)·`classify_last_error`·모델 셋·모델 검사 표·`render_inspection`·`render_refusal`. 6.3절 표 전부.
  - 모델은 `strict`라 열거 필드에는 멤버(`RunKind.LIVE`)를 넣는다. 값 문자열(`"live"`)은 거절된다(6.3 아래 메모). 0행 모델은 `stopped == ()`, JSON은 `[]`.
  - 허용 목록 일치 테스트만 `setlister.tracking.rest`(`Operation`·`FailureKind`)·`setlister.tracking.sender`(`UNCONFIRMED_ERROR`)를 import한다. 제품 모듈은 import하지 않는다.
  - unit이므로 DB·파일을 쓰지 않는다. 6.1 기대값(순서·합계·행 값)을 모델로 직접 만드는 도우미 `expected_inspection()`을 fixtures에 더한다(T3가 실제 읽기 결과와 `==`로 비교).
  - D5·D6·D9가 권고와 다르게 승인되면 멈추고 보고한다.
- 커밋: feat(tracking): render a privacy-safe stopped outbox report
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`38ec26f`. Claude 독립 검토 **통과(결함 0건)**: `test_outbox_inspect_report.py` 60 + `test_outbox_inspect_open.py` 6 = 66 passed, 기존 보존 목록 179 passed(`--no-cov`), `-m unit`으로 report 60 passed, 변경 네 파일 `ruff check`·`ruff format --check`·전체 `mypy`(117 files) 통과, `agent_scope.py --range bb52332..38ec26f` rc=0, 커밋 변경 파일 4개(태스크 `수정 파일` 그대로), `c0c5cc4..HEAD`에서 이 넷과 114 스펙 폴더 밖 변경 0건, 트레일러 `Task: 114-T2`·`Co-Authored-By: Codex`, `src/` 역방향 import 0건, `Any`·`# type: ignore`·`model_construct`·`pragma` 0건. RED(`ImportError: OutboxInspection`) → GREEN 60 → 회귀 185(T1 6 포함) → mypy 첫 실패 1건(`known_value` 반환 `str`, `UNRECOGNIZED: Literal["unrecognized"]` 주석으로 해결) → 전체 VERIFY 2483 passed·100%(TOTAL 8015문·1782분기, `outbox_inspect.py` 128문·34분기)·훅 5개 통과는 Codex 원문 로그(`.agent-reports/114-T2/*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인(import 단계화, `bb52332`): `git diff fb4a487 -- tests/test_outbox_inspect_open.py`는 정확히 두 곳 — `from outbox_inspect_fixtures import (…)`에 `INSPECT_MODULE_IMPORTS` 추가(isort·format 줄바꿈), `assert imports == INSPECT_MODULE_IMPORTS`. 집합 계산·쓰지 않는 이름·`immutable`/`nolock` 원문·역방향 import 검사와 다른 테스트 5개는 그대로(약화 없음). 도우미 상수는 1절 T2 표 20개를 `frozenset({...})` 문자 그대로 적었고(제품에서 계산하지 않음), `inspect_module_imports()`는 T1 테스트와 같은 `ast` 규칙·`encoding="utf-8"`·`parents[1] / "src/…"`(Windows에서도 동작). 제품 실제 import == 상수 20개. T3(+2)·T4(+5)는 상수만 바꾸면 되고 open·report 테스트는 고칠 필요가 없다 — import 충돌 해소.
  - 검토 확인(계약 3절): 상수·`InspectRefusal`·`InspectRefused`·PEP 695 `known_value`·`classify_last_error`(`fullmatch`)·모델 셋(`frozen`·`extra="forbid"`·`strict`)·검사 표·`render_inspection`/`render_refusal` 그대로. `LAST_ERROR_PATTERN.pattern`은 줄을 나눠 적었지만 이어 붙인 문자열이 계약 원문과 **같다**(탐침). `UNRECOGNIZED`의 `Literal` 주석은 값이 같은 타입 표기라 계약 위반 아님. `StoppedRow` 검사는 `classify_last_error(v) == v`로 "None·`unrecognized`·fullmatch"와 동치. 6.3 표 전부가 테스트에 있다(통과 7+7개·거절 11개·허용 목록 ↔ `Operation`·`FailureKind`·`StopReason`·`UNCONFIRMED_ERROR`·`known_value` 5개 열거형·모델 거절 21건·키 셋·비공개 문자열·0행·거절 4종·import).
  - 탐침(저장소 밖, 제품 미수정, DB·파일 없음): (1) 모델 거절 21건의 기준 덤프(바꾸지 않은 `model_dump()`)는 세 모델 모두 **통과**하고 각 경우가 의도한 검사(키 hex·`ge=0`·`int_type`·`unclassified last error`·`is_instance_of RunKind`·스풀 셋·행 상태 키·이유 키·이유 합계·`truncated`/`limit`·스풀 수)로 거절된다 — 공허한 거절 없음. (2) Windows 경로 `C:\Users\SECRET\PATH_TOKEN.db`·UNC `\\host\share\x`·`unexpected C:`·끝 `\r`/`\n`·비 ASCII(`unexpected é`, 아랍 숫자 HTTP 코드)·`(HTTP 600)` → `unrecognized`/모델 거절, 대문자·전각 hex 키 거절, 스풀 버전 `"99999999"`·`"invalid"` 통과, `"100000000"`·`"١"`·`"1\n"` 거절. (3) 추가 필드(`path`·`artifact_uri`)·`limit` 0/1001/`True`·음수 바이트·`stopped` list는 거절. (4) `render_inspection`은 dict 삽입 순서와 무관하게 같은 바이트, 들여쓰기 2·ASCII·`\r` 없음.
  - 관찰(결함 아님): 1) `schema_version=True`는 pydantic `Literal[1, 2]`가 받아 `1`로 바꾼다(렌더링도 `1`) — T3는 `PRAGMA user_version` 정수만 넣으므로 영향 없음. 2) `created_ms` 등에 상한이 없다(계약에 없음, SQLite INTEGER 범위는 T3 몫). 3) `stopped_spool_bytes`와 행 스풀 크기 합의 일치는 모델이 보지 않는다(잘린 목록 밖 행도 합계에 들어가므로 계약대로). 4) `expected_inspection()`의 `create_attempts=0`·`pending_events`(UPLOAD 0·BACKFILL 1)·`created_ms`는 6.1 표에서 유도한 값이며 실제 시드와의 대조는 T3 첫 테스트 몫 — 다르면 T3가 멈추고 보고한다. T3 착수 조건 충족.

### T3 한 읽기 트랜잭션에서 멈춘 행·합계·스풀 크기를 읽는다
- 담당: Codex
- AC: AC-3
- 테스트: integration — tests/test_outbox_inspect_read.py::test_reads_stopped_rows_with_reason_and_spool, tests/test_outbox_inspect_read.py::test_limit_truncates_but_totals_cover_all_rows, tests/test_outbox_inspect_read.py::test_invalid_limit_reads_nothing, tests/test_outbox_inspect_read.py::test_v1_outbox_has_no_spool_and_is_not_migrated, tests/test_outbox_inspect_read.py::test_unsupported_schemas_are_refused, tests/test_outbox_inspect_read.py::test_invalid_stored_values_are_refused, tests/test_outbox_inspect_read.py::test_stored_spool_columns_are_reported_as_stored, tests/test_outbox_inspect_read.py::test_one_transaction_reads_one_snapshot, tests/test_outbox_inspect_read.py::test_open_writer_does_not_block_the_read, tests/test_outbox_inspect_read.py::test_read_selects_only_contract_columns, tests/test_outbox_inspect_read.py::test_read_module_imports
- 수정 파일: src/setlister/tracking/outbox_inspect.py, tests/outbox_inspect_fixtures.py, tests/test_outbox_inspect_read.py
- 메모:
  - contract 4절 상수·`READ_COLUMNS`·`read_outbox_inspection` 규칙 1~11, SQL 열 순서·필터·정렬 그대로. 6.4절 표 전부. 첫 테스트는 T2 `expected_inspection()`과 `==`.
  - 도우미: `inject_on`·`traced`(contract 6.1). 끼우기는 **두 번째 문장**(`SELECT r.analysis_key`)에서 한다(spec 관찰 5).
  - 변조 입력은 `tmp_path` 파일에 별도 연결로 SQL을 써서 만든다. INTEGER 친화성 때문에 `'3'`은 변조가 아니다(spec 관찰 8) — 표의 값(`'abc'`·`-1`·`1.5`)을 쓴다.
  - `sqlite3.Error`는 이 함수에서 잡지 않는다(T4가 바꿈).
  - import 집합: 도우미 `INSPECT_MODULE_IMPORTS`를 contract 1절 T3 집합 22개(T2 + `"pydantic.ValidationError"`·`"setlister.tracking.outbox.OUTBOX_SCHEMA_VERSION"`)로 바꾸고 `test_read_module_imports`는 `inspect_module_imports() == INSPECT_MODULE_IMPORTS`. `test_outbox_inspect_open.py`·`test_outbox_inspect_report.py`는 고치지 않는다(수정 파일 밖). 다른 이름이 필요하면 멈추고 보고한다.
- 커밋: feat(tracking): read stopped outbox rows in one read-only snapshot
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`cbb9fc8`. Claude 독립 검토 **통과(결함 0건)**: `test_outbox_inspect_read.py` 22 + open 6 + report 60 = 88 passed(`--no-cov`), 기존 보존 목록 179 passed, `agent_scope.py --range 7e46f0a..cbb9fc8` rc=0, 커밋 변경 파일 3개(태스크 `수정 파일` 그대로), `c0c5cc4..HEAD` 변경은 114 스펙 폴더·`outbox_inspect.py`·테스트 도우미·114 테스트 셋뿐, 트레일러 `Task: 114-T3`·`Co-Authored-By: Codex`, `src/` 역방향 import 0건. Codex 원문 로그 `.agent-reports/114-T3/`: RED 20 failed(`read_outbox_inspection` 없음) → GREEN 21 → 회귀 179 → `ruff check`·`ruff format --check`(837)·`mypy`(117 files) 통과 → 전체 `pytest` 2505 passed·100%(TOTAL 8066문·1808분기, `outbox_inspect.py` 179문·60분기) → 훅 5개 통과. 이 검토에서 전체 게이트는 다시 돌리지 않았다)
  - 검토 확인(계약 4절): 상수 넷 원문 그대로, `SUPPORTED_SCHEMA_VERSIONS = (1, OUTBOX_SCHEMA_VERSION)`(outbox.py 43행 `= 2`에서 가져옴, 직접 적지 않음). 규칙 1(DB 전 `ValueError`, `bool` 먼저)·2(`BEGIN`, `finally`에서 `in_transaction`일 때만 `ROLLBACK`, `COMMIT`·쓰기·닫기 없음)·3·4(v1은 artifacts 표 건너뜀, 표 이름은 `READ_COLUMNS` 키만)·5·6(0 채움, `known_value`)·7(v2만, `int` 아니면 `INVALID_STORED_DATA`)·8(열 순서·필터·정렬·`LIMIT ?`·v1 `0, NULL, NULL`·`LEFT JOIN` 제거, f-string 조각은 모듈 상수뿐)·9(정수 열 무변환, 버전 정규식 fullmatch 아니면 `"invalid"`, 종료 사건 `None`→`"absent"`)·10(`truncated = stopped 합계 > len(rows)`)·11(`ValidationError`만 `from None`, `sqlite3.Error` 통과) 모두 일치. import 22개 == 1절 T3 표(도우미 상수 22개, 실제 == 상수).
  - 검토 확인(6.4 표): 첫 테스트가 T2 `expected_inspection()`과 `==`로 통과 — T2 관찰 4(유도한 `create_attempts`·`pending_events`·`created_ms`)가 실제 시드와 같음을 확인(fixture parity). limit 2는 `model_copy`로 합계 전체 동일, 잘못된 limit 4종은 `traced == []`, v1은 sha256·`user_version` 1·스풀 표 없음 유지, 미지원 스키마 4종·변조 5종·저장값 그대로(`"v2"`→`"invalid"`, 크기 1, 합계 3435), 끼우기 일관성(첫 읽기 4행 == 기대값, 다음 읽기 3), 열린 쓰기 트랜잭션 중 2초 안 성공·미커밋 변경 안 보임, SQL 접두어·금지 열 7개(`run_id IS NOT NULL` 제외) 검사.
  - 문서 정정(Codex 추가 테스트): `tests/test_outbox_inspect_read.py::test_schema_refusal_survives_an_already_rolled_back_transaction`이 위 테스트 목록 밖에 있다(GREEN 로그 21개 뒤 커버리지용으로 추가). 규칙 2 `finally`의 `in_transaction` 거짓 분기(라인·브랜치 100%)를 덮는 테스트로, 계약 규칙 2를 그대로 시험하고 제품 동작을 넓히지 않으므로 결함이 아니라 목록 누락으로 기록한다. spec-verify의 AC-3 실행 목록에 이 테스트를 포함한다.
  - 탐침(scratchpad, 합성 `closed_outbox`, 제품 미수정): (1) 끼우기를 `PRAGMA table_info`·`SELECT state`·`SELECT stop_reason`·`SELECT count(a.`·`SELECT r.analysis_key` 각각에 두면 모두 기대값과 같다 — 스냅샷은 첫 읽기 문장(`PRAGMA user_version`)에서 잡힌다. `PRAGMA user_version` 직전 끼우기는 그 커밋이 스냅샷 앞이라 보이지만 합계·목록은 서로 일치(멈춤 3·목록 3) — 계약 보장과 맞음. (2) v2 읽기 뒤 본 파일 sha256 같음. (3) `size_bytes=1.5` → `INVALID_STORED_DATA`, `'3'`(INTEGER 친화성) → 3, `user_version=-1` → `UNSUPPORTED_SCHEMA`, v2 파일에 `user_version=1` → v1로 읽음(스풀 0), `state='Stopped'` → `unrecognized` 1·멈춤 3, `run_id` BLOB → `run_id_present=True`, 종료 사건 `state='zzz'` → `unrecognized`, 버전 BLOB → `"invalid"`, limit 1000 통과. (4) 호출자가 이미 연 트랜잭션에서는 `BEGIN`이 `try` 앞에서 `OperationalError` — 호출자 트랜잭션은 건드리지 않음(T4는 새 연결).
  - 관찰(결함 아님, T4 참고): 1) 저장된 `size_bytes`가 합계에서 int64를 넘치면(예: 한 행 `9223372036854775807`) SQLite `sum`이 `sqlite3.OperationalError: integer overflow`를 낸다. 규칙 11대로 잡지 않으므로 T4에서 `OUTBOX_UNAVAILABLE`(종료 코드)로 나온다 — `INVALID_STORED_DATA`가 아니다. 계약 위반은 아니며, 바꾸려면 7단계를 `total()`·범위 검사로 고치는 계약 변경이 먼저다(총괄 판단, T4 차단 아님). 2) 버전 정규식 `[1-9][0-9]{0,7}`이 `SpoolSummary` 검사기와 `_stopped_rows`에 두 번 적혀 있다(값은 같음, 정리 후보). 3) `inject_on`은 문장 시작 추적에서 부르므로 "끼우기 전 스냅샷" 보장은 첫 읽기 문장 뒤 끼우기에만 해당한다 — 6.4 테스트가 그 경우다. T4 착수 조건 충족.

### T4 CLI는 명시한 outbox 하나만 읽어 JSON 하나를 쓰고 종료 코드로 거절한다
- 담당: Codex
- AC: AC-4
- 테스트: integration — tests/test_outbox_inspect_cli.py::test_cli_prints_the_report_and_changes_nothing, tests/test_outbox_inspect_cli.py::test_cli_output_is_deterministic, tests/test_outbox_inspect_cli.py::test_cli_limit_truncates, tests/test_outbox_inspect_cli.py::test_refusals_map_to_exit_codes, tests/test_outbox_inspect_cli.py::test_sqlite_errors_while_reading_are_unavailable, tests/test_outbox_inspect_cli.py::test_usage_errors_exit_64_without_opening, tests/test_outbox_inspect_cli.py::test_defaults_use_process_argv_and_stdout, tests/test_outbox_inspect_cli.py::test_cli_module_imports_and_dependency_direction
- 수정 파일: src/setlister/tracking/outbox_inspect.py, tests/outbox_inspect_fixtures.py, tests/test_outbox_inspect_cli.py
- 메모:
  - contract 5절 `EXIT_CODES`·`main` 단계 1~4·`__main__`. 6.5절 표 전부. 모든 경우 stdout JSON 하나·stderr 빔(`capsys`).
  - 성공 테스트는 `block_network`, 빈 작업 폴더(`monkeypatch.chdir`), 다른 outbox를 가리키는 `SETLISTER_TRACKING_OUTBOX_PATH`·합성 `SETLISTER_TRACKING_SALT`를 둔 채 실행해 환경을 읽지 않음을 보인다.
  - 사용법 경우는 `open_outbox_read_only`를 부르면 실패하도록 monkeypatch해 "파일을 열기 전" 거절을 확인한다.
  - import 집합은 contract 1절과 `==`(최종): 도우미 `INSPECT_MODULE_IMPORTS`를 27개 최종 집합(T3 + `"argparse"`·`"sys"`·`"collections.abc.Sequence"`·`"typing.NoReturn"`·`"typing.TextIO"`)으로 바꾸고 `inspect_module_imports() == INSPECT_MODULE_IMPORTS`. 앞 태스크 테스트 파일 셋은 고치지 않는다. `pyproject.toml`·`src/` 다른 곳에 등록하지 않는다(활성화 없음).
- 커밋: feat(tracking): add the read-only stopped outbox inspection command
- [ ] RED  - [ ] GREEN  - [ ] VERIFY  - [ ] COMMIT

## 완료 뒤 (Claude)

- spec-verify: test-pipeline 백엔드 1~7, AC-1~4 ↔ 실행 목록, contract 1~5절 ↔ 코드, `c0c5cc4..HEAD`에서 "수정 파일이 아닌 것" `git diff --quiet`, 합성 서브프로세스 스모크(`python -m setlister.tracking.outbox_inspect`, 소켓 차단, 특수 경로, 빈 작업 폴더).
- 총괄 보고: FO-1(요청 단위 `requeue`) 설계 착수 가능 여부, FO-2는 106 C2 사용자 결정 대기, FO-5·FO-7은 총괄 공유 문서.
