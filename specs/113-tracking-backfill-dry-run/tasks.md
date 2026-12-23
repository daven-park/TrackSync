# 113 태스크

이 스펙의 태스크는 T1~T5이다. 제품 파일은 새 모듈 `src/setlister/pipeline/backfill_plan.py`·`src/setlister/pipeline/backfill.py` 둘만,
테스트는 `tests/backfill_fixtures.py`(새)·`tests/test_backfill_plan.py`(새, unit)·`tests/test_backfill_read_only.py`(새, integration)·`tests/test_backfill_cli.py`(새, integration)만 바꾼다.
실제 등록·중복 검색·outbox 쓰기·REST·업로드·G-Z5·Dev는 spec.md "범위 밖" FB-1~FB-6이다. **113은 등록하지 않고, 쓰지 않고, 네트워크를 부르지 않는다.**

## 공통

- **시작 조건: 충족.** spec.md "결정" D1~D8이 2026-12-23 권고 그대로 총괄 승인됐다(offline dry-run 한정, spec `status: Planned`). T1부터 순서대로 시작한다.
  이 승인은 106 C2 승인이 아니다. 113은 C2를 추정하지 않고, 실제 등록·활성화는 하지 않는다.
- **구현은 Codex**(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처는 [contract.md](contract.md) 1~6절에서 **그대로 복사**한다.
- 기준: `922600a`(112 Done) 위 113 설계 커밋.
- **수정 파일이 아닌 것**: `src/setlister/tracking/*`, 새 두 파일 밖의 `src/setlister/pipeline/*`(110 `analysis_snapshot.py`·111 `live_facts.py` 포함), `ingest/*`·`api/*`·`db/*`·`segmentation/*`·`recognition/*`, `scripts/*`,
  기존 테스트와 도우미(`tests/analysis_snapshot_fixtures.py`·`tests/tracking_artifact_fixtures.py`·`tests/tracking_payload_fixtures.py`·`tests/segment_facts_fixtures.py`는 import만), `tests/test_architecture.py`, `tests/conftest.py`, 의존성·락파일·`docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- **기존 테스트 보존**: 매 태스크 GREEN 뒤 `pytest --no-cov -q tests/test_architecture.py tests/test_analysis_snapshot.py tests/test_analysis_snapshot_facts.py tests/test_analysis_snapshot_artifacts.py tests/test_live_facts.py`와 `tests/test_tracking_*`를 고치지 않은 채 통과시킨다.
- 테스트 티어: `test_backfill_plan.py`는 `pytestmark = pytest.mark.unit`(in-memory SQLite). `test_backfill_read_only.py`·`test_backfill_cli.py`는 `pytestmark = pytest.mark.integration`(임시 **파일** DB — CONTRIBUTING 5.2 "파일 기반 DB는 unit 아님").
  임시 파일은 `tmp_path` 아래만. 실제 DB·`data/`·`.env`·네트워크·서브프로세스·`TestClient`·`time.sleep` 없음. 공통 입력은 `tests/backfill_fixtures.py`에서만(`from backfill_fixtures import …`, 테스트 파일 사이 import 금지). 원문 자리에는 합성 `SECRET`만.
- 백엔드 VERIFY: `.venv/Scripts`를 PATH 앞에 두고 `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q`(라인·브랜치 100%).
  설치·`uv sync`·락파일 변경 금지.
- `Any`·맨 컬렉션·`# type: ignore`·`model_construct`·새 `# pragma: no cover` 금지(`if __name__ == "__main__":`만 pyproject 제외). 새 pydantic 모델은 `RunPlan` 하나, 새 Protocol·추상 클래스 없음. 로그 없음.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |

## 태스크

### T1 분석 하나의 Run 열기·종료 기록·artifact 묶음을 보내지 않고 조립한다
- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_backfill_plan.py::test_assemble_run_matches_the_payload_and_bundle, tests/test_backfill_plan.py::test_assembled_run_passes_the_spool_consistency_check, tests/test_backfill_plan.py::test_artifact_failures_keep_the_run, tests/test_backfill_plan.py::test_invalid_analysis_key_is_refused, tests/test_backfill_plan.py::test_plan_module_imports_and_dependency_direction
- 수정 파일: src/setlister/pipeline/backfill_plan.py, tests/backfill_fixtures.py, tests/test_backfill_plan.py
- 메모:
  - contract 2절 `ArtifactStatus`·`RunPlan`·`assemble_run`. 6.2절 표 전부(S1 실시간·소급, S2, 음량 101, 개인정보 거절 monkeypatch, 키 형식 두 개).
  - 105 일치 검사는 테스트에서만 `setlister.tracking.spool.encode_artifact_facts`를 부른다(제품 모듈은 spool을 import하지 않는다).
  - 도우미(contract 6.1): 110·104·102 도우미 다시 내보내기, `SALT`·`REGISTERED_MS`·`S0` 시드. import 검사는 T1 시점 집합(2절에 필요한 것)과 `==`, T2·T3이 각자 늘린다 — 최종은 1절.
  - RED: 모듈 없음 → `ImportError`. GREEN 뒤 기존 테스트 보존 목록.
- 커밋: feat(backfill): assemble a run plan without sending it
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`cccf3ee`. Claude 독립 검토 통과(조건 없음): `test_backfill_plan.py`+`test_architecture.py` 25 passed(`--no-cov`), 변경 세 파일 `ruff check`·`ruff format --check`·전체 `mypy`(115 files) 통과, `agent_scope.py --range c0bef62..cccf3ee` rc=0, 커밋 변경 파일 3개(`backfill_plan.py`·`backfill_fixtures.py`·`test_backfill_plan.py` 모두 새 파일 — 태스크 `수정 파일` 안, `tracking/*`·`analysis_snapshot.py`·`live_facts.py`·기존 도우미·`test_architecture.py` 무변경), 트레일러 `Task: 113-T1`·`Co-Authored-By: Codex`. RED(`backfill_plan` import 실패) → GREEN 13 passed → 회귀 755 passed → 전체 VERIFY 2364 passed·100%(TOTAL 7751문·1730분기, `backfill_plan.py` 37문·2분기)·`ruff`·`mypy`·커밋 훅 통과는 Codex 원문 로그(`.agent-reports/113-T1-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-1·계약 2절 — `ArtifactStatus` 값 셋·`RunPlan`(`frozen`·`extra="forbid"`, 필드 여섯)·`assemble_run` 규칙 1~5가 순서·문구 그대로(키 검사 → `build_run_payload` 무포획 → `RunOpening`/`TerminalEvent` → artifact 두 호출을 `ValidationError`·`ArtifactPrivacyError`만 잡아 `None`·`None` → `RunPlan`). 6.2절 표 전부가 테스트에 있다(S1 실시간·소급·S2 동등식과 결측 32/44·`bundle.missing`, 105 `encode_artifact_facts` 세 경우, 음량 101·개인정보 거절, 키 `ABC`·`"0"*31`(+`"A"*32`), `PANNs@1.0`은 110 사실 단계 `ValidationError`, `ast` import 집합 `==` T1 시점 부분집합·여섯 패키지 역방향 0건). spool은 테스트에서만 import, 제품 모듈은 시계·환경·파일·DB·로그 없음. `src/`에서 `backfill_plan`·`assemble_run` 사용 0곳(활성화 없음). 도우미는 6.1 T1 몫(110·104·102 다시 내보내기, `SALT`·`REGISTERED_MS`·`seed_s0`)만이고 나머지(`PATH_TOKEN`·`file_db`·`fingerprint`·`RaisingEnviron`·`block_network` 등)는 T4·T5 몫.
    탐침(저장소 밖 임시 테스트, 제품 미수정, in-memory 합성 행만, 6 passed): (1) DB에 `[50, 101]`을 넣어 읽은 스냅샷도 `INVALID_INPUT`·Run 유지(테스트의 `model_copy` 경로와 같은 결과). (2) `build_run_payload` 예외·artifact 단계의 다른 예외(`RuntimeError`)는 잡히지 않고 전파. (3) S1 소급 계획 `model_dump_json`·묶음 파일에 `SECRET` 없음, 대입·추가 필드 거절. (4) 키 끝 `\n`(31자+`\n`, 32자+`\n`) 거절, S0 스냅샷 `segments == ()`(T2 입력 준비됨). (5) `backfill_plan` import 시 전이적으로 `httpx`·`socket`·`logging`·`tracking.rest`·`tracking.batch`가 적재된다 — 계약 1절이 허용한 `tracking.outbox`가 `rest`를 import하기 때문(기존 구조, 113 변경 아님). 계약 금지는 직접 import 기준이므로 위반이 아니고, 무네트워크는 T5 `block_network`로 실행 시점에 확인한다.
  - 사소한 점(수용, 고치지 않음): 음량 101 테스트는 DB 시드 대신 스냅샷 `model_copy`로 넣는다(탐침 1로 같은 결과 확인). **T2 시작 가능.**

### T2 소급 정책은 저장된 것만 쓰고 판단할 수 없는 분석은 거절한다
- 담당: Codex
- AC: AC-2
- 테스트: unit — tests/test_backfill_plan.py::test_backfill_plan_marks_unrecorded_measurements, tests/test_backfill_plan.py::test_empty_segments_are_classifier_undetermined, tests/test_backfill_plan.py::test_unmerged_and_invalid_rows_are_refused, tests/test_backfill_plan.py::test_clock_before_terminal_is_refused, tests/test_backfill_plan.py::test_policy_never_claims_stub_or_a_current_git_sha
- 수정 파일: src/setlister/pipeline/backfill_plan.py, tests/backfill_fixtures.py, tests/test_backfill_plan.py
- 메모:
  - contract 3.1·3.2절. 판정 순서(단계 → 0행 → 시계 → 110)를 그대로. `BackfillRefused`는 `from None`, `str(exc) == reason.value`.
  - 6.3절 앞 일곱 줄. 반례 두 줄(`is_stub=True`·`git_sha="0123abc"` 직접 호출 결과)은 "정책이 그 값을 쓰지 않음"을 보여 주는 대조로만 쓴다.
  - D1·D5·D6은 권고 그대로 승인됐다(0행 거절, `git_sha=None` → `unknown`, 시각 D6). 이와 다르게 구현해야 할 것 같으면 멈추고 보고한다.
- 커밋: feat(backfill): refuse analyses whose stored rows cannot back a run
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`e941f76`. Claude 독립 검토 통과(조건 없음): `test_backfill_plan.py`+`test_architecture.py` 30 passed(`--no-cov`), 변경 세 파일 `ruff check`·`ruff format --check`·전체 `mypy`(115 files) 통과, `agent_scope.py --range d9ce9d5..e941f76` rc=0, 커밋 변경 파일 3개(`backfill_plan.py`·`backfill_fixtures.py`·`test_backfill_plan.py` — 태스크 `수정 파일` 안), `922600a..HEAD`에서 `tracking/*`·`analysis_snapshot.py`·`live_facts.py`·기존 도우미·`test_architecture.py`·`conftest.py`·`docs/`·`pyproject.toml`·`uv.lock` 무변경(`git diff --quiet`), 트레일러 `Task: 113-T2`·`Co-Authored-By: Codex`. RED(`BackfillRefusal` import 실패) → GREEN 18 passed → 회귀 755 passed → 전체 VERIFY 2369 passed·100%(TOTAL 7784문·1736분기, `backfill_plan.py` 70문·8분기)·`ruff`·`mypy`·커밋 훅 통과는 Codex 원문 로그(`.agent-reports/113-T2-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-2·계약 3.1·3.2 — `BackfillRefusal` 값 열 개·`BackfillRefused`(`str == reason.value`, `.reason`)가 문구 그대로. `backfill_analysis_facts` 판정 순서가 단계(`pre_merge`·`mixed`) → 0행 → 시계(`registered_ms < epoch_ms(updated_at)`, 같은 시각 허용) → 110 호출(`BACKFILL`·`git_sha=None`·`as_of_ms=registered_ms`·`classifier_is_stub=False`·`resource_supported=False`)이고 `ValidationError`·`UnmergedSegmentsError`만 `INVALID_STORED_DATA`(`from None`). `backfill_plan`은 `start_time_ms=facts.context.created_ms`(D6), `assemble_run`의 `ValidationError`만 바꾸고 키 `ValueError`는 그대로 낸다.
    6.3절 앞 일곱 줄이 테스트에 있다: S1 결측 32개 모두 `not_recorded_at_analysis_time`·지표 66개(실시간 지표와 `==`)·`git_sha=unknown`·`run_kind=backfill`·시각 넷·`terminal_at_source`·`as_of == registered_at`·`start_time_ms=T0`·`end_time_ms=T0+270000`, S2·S0 `CLASSIFIER_UNDETERMINED`(시계가 앞서도 — 순서 고정), `pre_merge`·`mixed`(구간을 비워도 `UNMERGED_SEGMENTS` — 순서 고정), `PANNs@1.0`·모델 5종 `INVALID_STORED_DATA`(시계가 앞서면 `CLOCK_BEFORE_TERMINAL` — 순서 고정), `T0+269999`/`T0+270000`, 반례 두 줄(`is_stub=True` 지표 16·`classifier_stub` 11, `git_sha="0123abc"`)은 대조로만. `src/`에서 `backfill_plan`·`BackfillRefus*` 사용 0곳(활성화 없음).
    탐침(저장소 밖 임시 테스트, 제품 미수정, in-memory 합성 행만, 4 passed): (1) S1 소급 계획 `READY`, `bundle.missing == {plots/distributions.svg#chunk_wall: not_recorded_at_analysis_time}`, 105 `encode_artifact_facts` 성공, `model_dump_json`에 `SECRET` 없음, 결측에 `classifier_stub` 없음, `start ≤ end ≤ registered`. (2) 거절 예외 `__cause__ is None`·`__suppress_context__`. (3) `updated_at`이 UTC 아닌 aware(+09:00)여도 경계 `T0+269999` 거절·`T0+270000` 성공. (4) 31자 키는 `ValueError`로 그대로(거절로 가리지 않음).
  - 사소한 점(수용, 고치지 않음): `INVALID_STORED_DATA`의 조립 단계 경로는 `build_run_payload` monkeypatch로 재현한다(실제 저장 행으로는 110 사실 단계에서 먼저 막힘). **T3 시작 가능.**

### T3 dry-run 결과는 정해진 키의 개인정보 없는 JSON 하나다
- 담당: Codex
- AC: AC-3
- 테스트: unit — tests/test_backfill_plan.py::test_dry_run_report_has_exactly_the_contract_keys, tests/test_backfill_plan.py::test_dry_run_report_lists_artifact_paths_and_sizes, tests/test_backfill_plan.py::test_dry_run_report_carries_no_private_text, tests/test_backfill_plan.py::test_report_without_artifacts, tests/test_backfill_plan.py::test_refusal_report_is_the_reason_only
- 수정 파일: src/setlister/pipeline/backfill_plan.py, tests/backfill_fixtures.py, tests/test_backfill_plan.py
- 메모:
  - contract 3.3절. `canonical_json`을 그대로 쓰고 값은 `model_dump(mode="json")`·태그 값 복사만(다시 계산 금지). 6.3절 뒤 세 줄.
  - 개인정보 검사는 출력 문자열에 `SECRET`·`SALT`·`"source_id"`·`"data"` 키가 없음, `bytes`·`sha256`이 bundle과 `==`.
  - import 집합이 contract 1절 `backfill_plan.py` 목록과 `==`가 된다.
- 커밋: feat(backfill): render the dry-run plan as privacy-safe json
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`396912e`. Claude 독립 검토 통과(조건 없음): `test_backfill_plan.py`+`test_architecture.py` 44 passed(`--no-cov`), 변경 세 파일 `ruff check`·`ruff format --check`·전체 `mypy`(115 files) 통과, `agent_scope.py --range ab8043e..396912e` rc=0, 커밋 변경 파일 3개(태스크 `수정 파일` 안), `922600a..HEAD`에서 `tracking/*`·`analysis_snapshot.py`·`live_facts.py`·`test_architecture.py`·`conftest.py`·`docs/`·`pyproject.toml`·`uv.lock` 무변경, 트레일러 `Task: 113-T3`·`Co-Authored-By: Codex`. RED 15 failed/17 passed → GREEN 32 passed → 회귀 755 passed → 전체 VERIFY 2383 passed·100%(TOTAL 7792문·1736분기, `backfill_plan.py` 78문·8분기)·`ruff`·`mypy`·커밋 훅 5개 통과는 Codex 원문 로그(`.agent-reports/113-T3-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-3·계약 3.3 — `DRY_RUN_REPORT_SCHEMA = "1"`, `render_dry_run`은 104 `canonical_json` 그대로이고 최상위 키는 3.3절 목록 **10개**(`artifact_missing`·`artifact_status`·`artifacts`·`dry_run`·`missing`·`report_schema`·`run`·`status`·`terminal`·`timestamps`). `run`·`terminal`은 `model_dump(mode="json")`, 시각 넷은 태그 값 복사(다시 계산 없음), 이유는 `.value`. `render_refusal`은 키 셋 `{reason, report_schema, status}`. import 집합이 1절 `backfill_plan.py` 목록과 `==`(`canonical_json` 추가). `src/`에서 `render_*`·`backfill_plan` 사용 0곳(활성화 없음).
    탐침(저장소 밖 임시 테스트, 제품 미수정, in-memory 합성 행만, 4 passed): (1) S1 소급 출력 바이트 == `json.dumps(sort_keys, indent=2, ensure_ascii)`+줄바꿈, 키 10개, `artifacts` 11개 경로 순서 == `ARTIFACT_FILES`, 각 항목 키 넷·`bytes == len(data)`·`sha256 == hashlib.sha256(data)`, `run`·`terminal`·`record` 하위 키가 3.3절과 같음, 시각 넷 값, `artifact_missing == {plots/distributions.svg#chunk_wall: not_recorded_at_analysis_time}`, `SECRET`·`SALT`·`"source_id"`·`"data"`·`mlflow`·`file:`·`.db` 없음. (2) `PRIVACY_REFUSED` 계획도 `artifacts == []`·`artifact_missing == {}`이고 예외 문구가 출력에 없음. (3) 모든 거절 이유 키 셋 셋. (4) 모듈에 `open`·`print`·`environ`·`time`·`random`·`logging`·`socket` 이름 없음.
  - 문서 정정(이 검토 커밋): contract 6.3절 `render_dry_run` 줄의 "최상위 키 == 3.3절 11개"를 3.3절 열거대로 10개로 고쳤다(artifact 파일 11개는 그대로). Codex DONE 보고도 같은 불일치를 짚고 3.3절 목록을 따랐다.
  - 사소한 점(수용, 고치지 않음): `test_dry_run_report_has_exactly_the_contract_keys`의 `artifacts`는 자기 참조이지만 바로 다음 테스트가 11개 항목을 `==`로 고정한다. `PATH_TOKEN` 부재 검사는 T3 시점 계획에 경로가 들어갈 길이 없어 공허하게 참이고, 실제 경로 부재는 T5(6.5절)가 확인한다. spec R8·AC-3이 "계약 4절"을 가리키지만 dry-run 모양은 계약 3.3절이다(가리킴 오기, 내용 차이 없음 — 총괄 판단으로 남김). **T4 시작 가능.**

### T4 앱 DB는 이스케이프한 URI로 읽기 전용·한 트랜잭션으로만 연다
- 담당: Codex
- AC: AC-4
- 테스트: integration — tests/test_backfill_read_only.py::test_read_only_uri_escapes_the_path, tests/test_backfill_read_only.py::test_special_path_reads_without_writing, tests/test_backfill_read_only.py::test_unescaped_uri_counterexample_creates_a_file, tests/test_backfill_read_only.py::test_wal_reader_sees_only_committed_rows_and_changes_no_bytes, tests/test_backfill_read_only.py::test_one_session_reads_one_snapshot, tests/test_backfill_read_only.py::test_unavailable_databases_are_not_created
- 수정 파일: src/setlister/pipeline/backfill.py, tests/backfill_fixtures.py, tests/test_backfill_read_only.py
- 메모:
  - contract 4절. `creator` + `NullPool` + `begin` 이벤트 `BEGIN`, `query_only`, 즉시 확인 SELECT. 오류 문구는 `"database is unavailable"` 하나. 닫힌 WAL DB의 `-shm`·`-wal` 생성은 D4대로 남는 부작용(막지 않음).
  - 6.4절 표 전부. 도우미 `file_db`·`fingerprint`를 추가한다. `fingerprint`는 Windows에서 `-shm`을 못 읽으면 sha 자리를 `None`으로 두고 크기·mtime만 비교한다.
  - 반례 테스트는 SQLite 동작을 고정하는 것이지 제품 코드를 부르지 않는다. delete 모드 쓰기 대기 테스트는 쓰는 쪽 `timeout=0.1`(실제 대기 없음).
  - `immutable`·`nolock`·`mode=rw` 문자열이 모듈에 없음(검사). 이 태스크에서 `main`은 만들지 않는다.
- 커밋: feat(backfill): open the app database read-only through an escaped uri
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`5cb00f3`. Claude 독립 검토 통과(조건 없음): `test_backfill_read_only.py`+`test_backfill_plan.py`+`test_architecture.py` 51 passed(`--no-cov`), 변경 세 파일 `ruff check`·`ruff format --check`·전체 `mypy`(116 files) 통과, `agent_scope.py --range d8eca60..5cb00f3` rc=0, 커밋 변경 파일 3개(`backfill.py` 새 파일·`backfill_fixtures.py`·`test_backfill_read_only.py` 새 파일 — 태스크 `수정 파일` 안), `922600a..HEAD`에서 113 다섯 파일·113 스펙 폴더 밖 변경 0건, 트레일러 `Task: 113-T4`·`Co-Authored-By: Codex`. RED(`setlister.pipeline.backfill` 없음 `ModuleNotFoundError`) → GREEN 7 passed → 회귀 755 passed → 전체 VERIFY 2390 passed·100%(TOTAL 7828문·1740분기, `backfill.py` 36문·4분기)·`ruff`·`mypy`·커밋 훅 5개 통과는 Codex 원문 로그(`.agent-reports/113-T4-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-4·계약 4절 — `READ_BUSY_TIMEOUT_SECONDS = 2.0`, `DatabaseUnavailableError` 문구 하나(`"database is unavailable"`, 경로·SQLite 문구 없음, `from None`). `read_only_uri`는 `as_posix` → 앞 `/` 보정 → `"file:" + quote(posix, safe="/:") + "?mode=ro"`. `open_read_only` 규칙 1~5가 순서 그대로(`resolve(strict=True)`·`is_file` → `creator`(`uri=True`·`isolation_level=None`·`timeout=2.0`·`PRAGMA query_only=ON`)+`NullPool` → `begin` 이벤트 `BEGIN`(deferred) → 즉시 확인 SELECT, `SQLAlchemyError`·`sqlite3.Error`면 `dispose` 뒤 거절 → 반환). 모듈에 `immutable`·`nolock`·`mode=rw`·`cache=` 없음, import는 1절 목록의 T4 몫 부분집합. `src/`에서 `backfill`·`open_read_only` 사용 0곳(활성화 없음, `main` 없음).
    6.4절 표 전부가 테스트에 있다: URI 두 줄 `==`, `SPECIAL_NAME` delete DB `sources` 2행·`query_only == 1`·`INSERT`와(BEGIN 밖) `PRAGMA journal_mode=WAL`이 `readonly`·`fingerprint` 전후 같음, 이스케이프 없는 반례가 `sources` 없는 새 파일 하나를 만듦(SQLite 동작 고정, 제품 경로 아님), WAL 쓰는 쪽 열림(`wal_autocheckpoint=0`, 커밋 2·미커밋 1)에서 `[1, 2]`만·본 파일·`-wal` sha256·`-shm` `(size, mtime_ns)` 같음, 한 세션 두 SELECT(WAL: 사이 커밋 안 보임·새 세션은 봄 / delete: 쓰는 쪽 `timeout=0.1` `database is locked`·읽기 같음), 없는 경로·폴더·아무 바이트 파일·`"a b"` 거절과 없는 경로 미생성.
    탐침(저장소 밖 임시 테스트, 제품 미수정, 임시 파일 DB 합성 행만, 6 passed): (1) 닫힌 WAL DB를 열면 `-wal`·`-shm`만 새로 생기고 본 파일 바이트 그대로(D4 문서화된 부작용 확인, 그 밖의 파일 없음). (2) `Session`으로 `read_analysis_snapshot` 뒤 세션을 닫으면 delete DB `fingerprint` 그대로이고 (3) 쓰는 쪽(`timeout=0.1`)이 곧바로 `DELETE`·`commit` 성공 — 세션 종료 rollback이 읽기 잠금을 푼다(D7 짧은 경합). (4) 거절 예외 `__cause__ is None`·DB 아님 파일은 `__suppress_context__`·바이트 그대로·폴더에 다른 파일 없음, 문구에 경로 없음. (5) 0바이트 파일은 SQLite상 빈 DB라 열리지만 바이트가 바뀌지 않음(T5에서 0행 스냅샷 → 분석 없음으로 처리될 입력). (6) 상대 경로(`rel #x.db`, `chdir`)도 `resolve`로 같은 파일을 읽고 새 파일 없음.
  - 문서 정정(이 검토 커밋): T3 검토가 남긴 spec R8·AC-3의 "계약 4절" 가리킴을 dry-run JSON 정의인 "계약 3.3절"로 고쳤다(내용 변경 없음, 총괄 지시).
  - 사소한 점(수용, 고치지 않음): 미생성 확인은 `missing.db` 하나만 본다(폴더·DB 아닌 파일 경우는 탐침 4로 폴더 목록 불변 확인). `fingerprint`의 `-shm` `None` 처리는 Windows 잠금 대비이고 WAL 테스트는 `-shm`을 크기·mtime으로만 비교한다(태스크 메모대로). **T5 시작 가능.**

### T5 CLI는 dry-run만 실행하고 그 밖의 실행은 손대기 전에 거절한다
- 담당: Codex
- AC: AC-5
- 테스트: integration — tests/test_backfill_cli.py::test_dry_run_prints_the_plan_and_changes_nothing, tests/test_backfill_cli.py::test_refusals_map_to_exit_codes, tests/test_backfill_cli.py::test_without_dry_run_nothing_is_read, tests/test_backfill_cli.py::test_usage_errors_exit_64_without_stderr, tests/test_backfill_cli.py::test_defaults_read_the_process_environment, tests/test_backfill_cli.py::test_cli_module_imports_and_dependency_direction, tests/test_backfill_cli.py::test_source_id_beyond_sqlite_integer_is_usage
- 수정 파일: src/setlister/pipeline/backfill.py, tests/backfill_fixtures.py, tests/test_backfill_cli.py
- 메모:
  - contract 5절 `EXIT_CODES`·`main`·사용법 파서(`error()` 재정의, `add_help=False`, `allow_abbrev=False`). 단계 순서를 바꾸지 않는다 — 특히 2(`--dry-run` 없음)는 환경·DB·시계보다 앞.
  - 기본값은 `environ if environ is not None else os.environ`처럼 `is None`으로만 판정한다(`RaisingEnviron`은 `len`·`bool`에도 실패).
  - 6.5절 표 전부. 모든 경우 `block_network`, `monkeypatch.chdir`, stderr 빔. 성공 케이스의 기대 출력은 같은 DB를 `open_read_only`로 다시 열어 `read_analysis_snapshot` → `backfill_plan` → `render_dry_run`으로 만든다.
  - 읽기 세션은 `read_analysis_snapshot` 직후 닫는다 — 키·`backfill_plan`·`render_dry_run`은 읽기 트랜잭션 밖(D7, contract 5절 6단계).
  - `setlister.db.database`의 `engine`·`SessionLocal`을 쓰지 않는다(작업 폴더에 `data/`가 생기지 않음을 확인). import 집합이 contract 1절 `backfill.py` 목록과 `==`.
- 커밋: feat(backfill): add the dry-run-only backfill command
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`07ea193`. Claude 독립 검토 **보류(결함 1건 F1, 수정 태스크 T5a 필요)**: `test_backfill_cli.py`+`test_backfill_read_only.py`+`test_backfill_plan.py`+`test_architecture.py` 76 passed(`--no-cov`), 변경 세 파일 `ruff check`·`ruff format --check`·전체 `mypy`(116 files) 통과, `agent_scope.py --range 79bef9b..07ea193` rc=0, 커밋 변경 파일 3개(`backfill.py`·`backfill_fixtures.py`·`test_backfill_cli.py` 새 파일 — 태스크 `수정 파일` 안), `922600a..HEAD`에서 113 여섯 파일·113 스펙 폴더 밖 변경 0건, 트레일러 `Task: 113-T5`·`Co-Authored-By: Codex`. RED(`main` 없음 25 failed) → GREEN 25 passed → 회귀 755 passed → 전체 VERIFY 2415 passed·100%(TOTAL 7887문·1748분기, `backfill.py` 95문·12분기)·`ruff`·`mypy`·커밋 훅 통과는 Codex 원문 로그(`.agent-reports/113-T5-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-5·계약 5절 — `EXIT_CODES` 표가 문구 그대로(0·2·3·4·5·6·7·7·8·10·64), `_Parser.error()`가 `BackfillRefused(USAGE)`(stderr·argparse 2 없음), `add_help=False`·`allow_abbrev=False`. `main` 단계 순서가 계약 그대로: 인자(`source_id < 1`·`sqlite:`/`file:`·`://`는 64) → `--dry-run` 없음 10(환경·DB·시계 전) → `load_tracking_config`(`None` 7·`TrackingConfigError` 7, salt만 사용) → `open_read_only`(6) → `now_ms()` 한 번 → `with sessionmaker(bind=engine, autoflush=False)()` 안에서 `read_analysis_snapshot`만(`SQLAlchemyError` 6·`ValidationError` 5·`None` 2) → 세션 닫힌 뒤 키·`backfill_plan`·`render_dry_run` → 0, 4~9 `try/finally` `engine.dispose()`. 기본값은 모두 `is None` 판정. `setlister.db.database`의 엔진·`SessionLocal` 미사용, `src/`에서 `pipeline.backfill` import 0곳(활성화 없음, 등록 경로 없음).
    6.5절 표 전부가 테스트에 있다(autouse `block_network`·`chdir(tmp/cwd)`·stderr 빔·`cwd/data` 없음): S1 성공 출력 == 다시 연 스냅샷의 `render_dry_run`, 키 == `analysis_key(SALT.encode(), 1, CREATED)`, `git_sha` 환경이 있어도 `unknown`, `SECRET`·`SALT`·`PATH_TOKEN`·`"source_id"` 없음, `fingerprint` 같음, 시계 한 번, 키 계산 전 세션 `close`·트랜잭션 끝·`new`/`dirty`/`deleted` 빔. 거절 11경우(+빈 파일), `--dry-run` 없음은 `RaisingEnviron`·실패하는 `open_read_only`·시계로 10, 사용법 10경우(+`https://example`) 64, 기본값 경로, `ast` import 집합 `==` 1절·여섯 패키지 역방향 0건.
    탐침(저장소 밖 임시 테스트, 제품 미수정, 임시 파일 DB 합성 행만, 4 passed·1 failed): (1) 실제 프로세스(`runpy`로 `__main__`, 소켓 `connect`·`create_connection`·`getaddrinfo` 차단을 import **전에** 설치, `SETLISTER_*` 없는 환경, 임시 cwd)에서 0·10·6·7·64가 종료 코드 그대로·stdout JSON 하나·stderr 빔, S1 `git_sha=unknown`·salt·임시 경로 이름 없음, DB `fingerprint` 같음, cwd 빈 채, 없는 DB 미생성 — 간접 import(`outbox`→`rest`→`httpx`·`ssl`, `db.models`→`db.database`)가 있어도 네트워크·`data/` 없음. (2) 거절 2·3과 성공 0 모두 `engine.dispose` 정확히 한 번. (3) `--source-id=1`·`--database=…` 형식·`--dry-run` 중복은 0, 남는 위치 인자는 64, `-1`은 64.
    (4) **실패 F1**: `--source-id 9223372036854775808`(2^63 이상)이면 `read_analysis_snapshot`의 SELECT 바인딩에서 `OverflowError: Python int too large to convert to SQLite INTEGER`가 잡히지 않고 전파된다(`SQLAlchemyError`가 아님). 실제 프로세스는 종료 코드 1·stdout 빔·stderr traceback — AC-5 "성공·거절 모두 stdout에 JSON 하나·stderr 빔"과 계약 5절 표 밖 코드. `2^63-1`은 `not_terminal`(2)로 정상. 쓰기·네트워크·개인정보 노출은 없다(traceback은 코드 경로만, DB 경로·salt 없음).
  - 권고 수정(T5a, 설계 결정 필요 — 계약 5절 한 줄): `--source-id`를 `1 ≤ n ≤ 2^63-1`(SQLite INTEGER)로 정하고 범위 밖은 1단계 `USAGE`(64, 환경·DB 전). 6.5절 64 행에 `2^63` 추가. 대안(6단계에서 `OverflowError`를 `NOT_TERMINAL`로)은 DB를 연 뒤라 덜 이르다. 그 밖 결함 없음 — 이 한 줄과 테스트 한 경우로 끝난다.
  - **총괄 결정(2026-12-23, `2415802` 뒤): F1 권고 승인, 수정은 T5a가 아니라 이 T5의 `--fix`다.** 계약 5절 인자·1단계와 6.5절 두 행, spec R10·결정 기록을 이 커밋에서 고쳤다. 위 검토 기록은 그대로 둔다.
  - **F1 수정 지시(Codex `scripts/codex_task.sh 113 T5 --fix …`)** — 같은 태스크 안에서 **새 커밋 하나**(되돌리기·amend 없음), 트레일러 `Task: 113-T5`·`Co-Authored-By: Codex`, 파일은 위 `수정 파일` 셋 안(`src/setlister/pipeline/backfill.py`·`tests/test_backfill_cli.py`, 필요하면 `tests/backfill_fixtures.py`). 문서·`specs/`는 고치지 않는다.
    - 커밋 제목(그대로): `fix(backfill): refuse source ids beyond the sqlite integer range as usage`
    - RED 먼저: `tests/test_backfill_cli.py::test_source_id_beyond_sqlite_integer_is_usage`(새 테스트, 기존 테스트는 고치지 않음, 모듈 autouse `block_network`·`chdir`·stderr 빔 그대로). 두 경우를 parametrize하거나 한 함수에서 확인한다:
      (a) `--source-id 9223372036854775808 --database <tmp>/missing.db --dry-run`, `environ=RaisingEnviron()`, `open_read_only`·`now_ms`를 부르면 `AssertionError`로 바꾼 상태 → 반환 64, stdout == `render_refusal(BackfillRefusal.USAGE).decode("ascii")`, stderr 빔, `missing.db` 생기지 않음. 지금 코드에서는 범위 검사를 지나 3단계 `RaisingEnviron` 접근에서 `AssertionError`로 RED여야 한다 — RED 출력을 로그에 남긴다.
      (b) `--source-id 9223372036854775807 --database <S1 SPECIAL_NAME DB> --dry-run`, `environ=TRACKING_ENV` → 반환 2, `{"reason": "not_terminal", …}`, stderr 빔(최대값은 범위 안 — 지금도 GREEN인 경계 고정).
    - GREEN: `backfill.py` 1단계 인자 검사(지금 `source_id < 1 or …` 줄)에 `source_id > 9223372036854775807` 조건을 더해 같은 `BackfillRefused(USAGE)`를 낸다. 상한은 모듈 상수 하나로 둬도 되지만 공개 이름(`__all__`·계약 표)은 늘리지 않는다. 6단계 예외 처리(`OverflowError` 포획)는 더하지 않는다. import 집합은 계약 1절 그대로(새 import 없음).
    - VERIFY: 위 공통 백엔드 VERIFY 전체(라인·브랜치 100% — 새 조건의 두 갈래가 (a)·기존 성공 케이스로 덮임), 기존 테스트 보존 목록 통과, `.agent-reports/113-T5.md` 다시 쓰기.
  - [x] FIX RED  - [x] FIX GREEN  - [x] FIX VERIFY  - [x] FIX COMMIT (`82da513`. Claude 독립 검토 **통과 — F1 닫힘, 새 결함 없음**: 커밋 변경 파일 2개(`backfill.py` +7/−1 1단계 조건에 `source_id > 9223372036854775807`만 추가, `test_backfill_cli.py` 새 테스트 하나 — `수정 파일` 안), `bf88e15..82da513`에서 `specs/`·`docs/` 변경 0건, `agent_scope.py --range bf88e15..82da513` rc=0, 트레일러 `Task: 113-T5`·`Co-Authored-By: Codex`, 제목 지시 그대로, 새 import·공개 이름·`OverflowError` 포획 없음(6단계 그대로). 이 검토에서 `test_backfill_cli.py`+`test_backfill_plan*.py` 59 passed, `test_architecture.py`+`test_backfill_read_only.py` 19 passed(`--no-cov`), 두 파일 `ruff check`·`ruff format --check`, 프로젝트 `mypy`(116 files) 통과. RED(2^63에서 `RaisingEnviron` 접근 1 failed·최대값 1 passed) → GREEN 27 passed → 회귀 755 passed → 전체 VERIFY 2417 passed·100%(TOTAL 7887문·1748분기, `backfill.py` 95문·12분기)·커밋 훅 5개 통과는 Codex 원문 로그(`.agent-reports/113-T5-F1-*.log`)로 확인했고 전체를 다시 돌리지 않았다)
    - 탐침(저장소 밖 임시 스크립트, 제품 미수정, 임시 파일 DB 합성 S1·S2만, 11/11 통과): 실제 프로세스(`runpy`로 `__main__`, 소켓 `connect`·`connect_ex`·`create_connection`·`getaddrinfo` 차단을 import **전에** 설치, 빈 임시 cwd, `SETLISTER_*` 없는 기본 환경). "엄격" 모드는 CLI 의존을 미리 import한 뒤 `SETLISTER_*` 읽기·환경 순회·`sqlite3.connect`·`time.time_ns`·`Path.resolve`를 부르면 `AssertionError`로 바꾸고, 잘못된 추적 설정(읽으면 7)·없는 DB 경로(열면 6)를 준다. 경계별 결과:
      `2^63` + `--dry-run` 엄격 → **64** `usage`, `--dry-run` 없이 엄격 → **64**(1단계가 2단계보다 앞), 유효 DB·salt 환경 → **64**, `2^63+1` 엄격 → 64, `0` 엄격(`--dry-run` 유무 모두) → 64, `-1` 엄격 → 64 — 모두 stdout == `render_refusal(USAGE)` 바이트 그대로(정렬 키·ASCII·끝 줄바꿈 하나), stderr 빔. `2^63-1` `--dry-run` 없이 엄격 → 10 `registration_not_enabled`(인자 해석 통과), `2^63-1` + 유효 DB·salt → **2** `not_terminal`(DB까지 가서 행 없음), `1`(S1) + salt → **0** `ready`, `1` + `SETLISTER_*` 없음 → 7 `tracking_disabled`.
      모든 경우 stdout이 JSON 문서 하나, stderr 빔, cwd 빈 채(`data/` 없음), salt·`SECRET`·`PATH_TOKEN`·임시 경로·`missing.db`·추적 URI 없음, DB `fingerprint` 같음, 없는 DB의 부모 폴더 생기지 않음. 간접 import(`outbox`→`rest`→`httpx`·`ssl`)가 있어도 네트워크 시도 없음.
      대조: 같은 엄격 가드로 `2^63-1 --dry-run`은 종료 1·`guard: tracking env read`(가드가 실제로 걸림을 확인). 수정 전 `07ea193`의 `backfill.py`에 같은 `2^63` 입력은 종료 1·stdout 빔·stderr `OverflowError: Python int too large to convert to SQLite INTEGER`(원 결함 재현), 수정 후 같은 입력은 64·stderr 빔.
    - 확인: AC-5·계약 5절(인자 범위·1단계)·6.5절 두 행이 테스트(`test_source_id_beyond_sqlite_integer_is_usage` (a) `RaisingEnviron`·`open_read_only`/`now_ms` 실패 Mock·`missing.db` 미생성, (b) S1 `SPECIAL_NAME` DB에서 2)와 코드에 그대로다. 세션은 `with sessionmaker(...)` 블록이 `read_analysis_snapshot` 직후 닫히고 키·`render_dry_run`은 그 밖(변경 없음). `src/`에서 `pipeline.backfill` import 0곳·`pyproject` 스크립트 진입점 없음 — 실제 활성화 없음.
    - 관찰(결함 아님, 수정 불요): `mypy`에 `tests/test_backfill_cli.py`를 직접 넘기면 221행(`07ea193`부터, F1 무관) `backfill.time` 재수출 경고가 난다. 프로젝트 `mypy`는 `packages = ["setlister"]`라 테스트를 보지 않아 게이트는 통과한다.
    - **113 최종 검증(spec-verify) 준비 완료** — T1~T5 모두 커밋·검토 통과, 남은 결함 없음.

## 검증 (spec-verify, Claude)

- 위 백엔드 VERIFY 원문, AC-1~AC-5 ↔ 테스트 이름 대조, contract 1~5절 ↔ 코드 대조, `922600a..HEAD`에서 "수정 파일이 아닌 것" 무변경(`git diff --quiet`).
- 추가 탐침(추적 테스트 아님, `.agent-reports/`): (1) 소스 트리 전체에서 두 새 모듈을 부르는 곳이 CLI 밖 0건, (2) `--dry-run` 없는 실행이 어떤 경로로도 등록·쓰기로 이어지지 않음, (3) S1 출력의 artifact 크기가 서로 다른 salt 둘에서 같음.
- `specs/README.md` 현황 갱신은 총괄 몫(공유 문서).
- [x] **통과(2026-12-23, Claude)** — 상세는 spec.md "검증 기록". `c0bef62..9470806`, `ruff check`·`ruff format --check`(829)·`mypy`(116) 통과, `pytest -q` 2417 passed·13 deselected(e2e)·라인·브랜치 100%(7887문·1748분기), 보존 목록 755 passed, 113 `-v` 66 passed(AC-1~5 목록 이름 전부 PASSED).
  계약 1~5절·D1~D8 ↔ 코드 일치, "수정 파일이 아닌 것" `git diff --quiet` rc=0. 탐침 (1) 두 새 모듈 호출처 CLI 밖 0곳·진입점 없음, (2) `--dry-run` 없음은 1·2단계에서 10/64로 끝나 환경·DB·시계에 닿지 않음(테스트 + 서브프로세스 스모크), (3) salt 둘에서 artifact 크기 같음·sha256 다름.
  합성 서브프로세스 CLI 스모크 22/22(소켓 차단 포함, stdout JSON 하나·stderr 빔·DB 지문·cwd 불변). 관찰: Windows 텍스트 stdout CRLF 변환(결함 아님, spec 검증 기록). status `Done`.
