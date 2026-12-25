# 109 태스크

이 스펙의 태스크는 T1~T3이다. 제품 파일은 `src/setlister/pipeline/recognition_facts.py`(새) 하나만,
테스트는 `tests/recognition_facts_fixtures.py`(새)·`tests/test_recognition_facts.py`(새)·`tests/test_recognition_facts_payload.py`(새)만 바꾼다(모두 unit).
파이프라인 연결(Z2)·`api/main.py`·Dev·인식 활성화는 spec.md "후속 연동"이다. **기록은 켜지 않고 101 G-Z5는 닫힌 채로 남는다.**

## 공통

- **구현은 Codex**(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처는 [contract.md](contract.md) 1~4절에서 **그대로 복사**한다. 5절은 범위가 아니다.
- 기준: `000b150`(A+D+E 병합) 위 109 설계 커밋. spec.md "결정 기록"(어댑터 위치 `setlister.pipeline`, OFF는 버림, SUGGEST는 `model_dump(mode="json")` → `model_validate`, 카탈로그 해시는 키워드 인자)을 따른다.
  **미결 사항 없음 — T1부터 순서대로 시작한다.** spec "관찰" O1·O2는 Z2 결정이며 이 태스크들을 막지 않는다.
- **수정 파일이 아닌 것**: `src/setlister/recognition/*`(093·095·100), `src/setlister/tracking/*`(102 포함), `src/setlister/pipeline/segment_facts.py`·`segment_audit.py`(108·096),
  앱 파일(`ingest/pipeline.py`·`resume.py`·`orchestrator.py`·`api/main.py`·`db/models.py`), `scripts/*`, 기존 테스트와 도우미(102 `tracking_payload_fixtures`는 import만, 093·095·100 `test_recognition_*`는 무수정),
  `tests/test_architecture.py`, `tests/conftest.py`, 의존성·락파일·`docs/`·`specs/`. 바꿔야 할 것 같으면 멈추고 보고한다.
- 테스트 티어: 세 새 테스트 파일 모두 `pytestmark = pytest.mark.unit`(파일·DB·네트워크·서브프로세스 없음). 공통 입력은 `tests/recognition_facts_fixtures.py`에서만 가져온다(테스트 파일 사이 import 금지).
  `RecognitionStats`·`RuntimeReport`는 093·095 생성자로 만든다(`model_construct` 금지). 실제 번들·카탈로그·모델·`scripts/`를 쓰지 않는다.
- 수 비교: 계산된 float(창 `p50`·`p95` 등)는 `pytest.approx(…, abs=1e-9, rel=0)`, 원값을 옮긴 값·정수·문자열·`None`·결측 이유는 `==`.
- 백엔드 VERIFY: `PYTHONUTF8=1 UV_OFFLINE=1 uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q`(라인·브랜치 100%).
  설치·`uv sync`·락파일 변경 금지. 실제 DB·`data/`·`.env`·네트워크·포트·e2e를 쓰지 않는다.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 새 pydantic 모델·Protocol을 만들지 않는다. 로그를 남기지 않는다.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T2 |
| AC-5 | T3 |

## 태스크

### T1 E 상태 값 집합을 102와 대조하고 런타임 보고서를 102 사실로 옮긴다
- 담당: Codex
- AC: AC-1, AC-2
- 테스트: unit — tests/test_recognition_facts.py::test_e_value_sets_match_the_102_literals, tests/test_recognition_facts.py::test_runtime_report_becomes_runtime_facts_without_the_model, tests/test_recognition_facts.py::test_adapter_imports_and_dependency_direction
- 수정 파일: src/setlister/pipeline/recognition_facts.py, tests/recognition_facts_fixtures.py, tests/test_recognition_facts.py
- 메모:
  - contract 2절 `runtime_facts`만. `recognition_facts`는 T2. 모듈 docstring은 `"""Adapt recognition stats and runtime reports to tracking facts."""`.
  - 도우미(contract 4.1절): `reports() -> dict[RuntimeStatus, RuntimeReport]` 여덟 개, 표 값 그대로.
  - `test_e_value_sets_match_the_102_literals`: `tuple(s.value for s in RuntimeStatus) == RUNTIME_STATUSES`(순서 포함), `typing.get_args(RuntimeFacts.model_fields["status"].annotation) == RUNTIME_STATUSES`,
    `{s.value for s in SkipReason} == set(get_args(<RecognitionFacts.skipped의 키 Literal>))`, `{m.value for m in RecognitionMode} == set(get_args(RecognitionFacts.model_fields["mode"].annotation))`.
    `skipped` 키 `Literal`은 `model_fields["skipped"].annotation`(`dict[Literal[...], Count] | None`)에서 `get_args`로 꺼낸다. 102 파일은 읽기만 한다.
  - `test_runtime_report_becomes_runtime_facts_without_the_model`(parametrize 여덟 상태): `runtime_facts(r).model_dump()`가 4.1절 표의 네 값과 `==`, `type(result.status) is str`, `"model" not in RuntimeFacts.model_fields`.
  - `test_adapter_imports_and_dependency_direction`(contract 1절): `ast`로 `recognition_facts.py`의 import 모듈 집합이 계약 목록 `{setlister.recognition.candidates, setlister.recognition.runtime, setlister.tracking.payload}` 안에 있고 그 밖의 import(표준 라이브러리 포함)가 없음,
    `src/setlister/tracking/**`에 `setlister.recognition`·`setlister.pipeline` import 0건, `src/setlister/recognition/**`에 `setlister.tracking`·`setlister.pipeline` import 0건(상대 import 해석 포함). 108 `test_segment_facts.py`의 `ast` 도우미를 복사해 이 파일 안에 둔다(테스트 파일 사이 import 금지).
    T1의 어댑터는 `RuntimeReport`·`RuntimeFacts`만 쓴다(쓰지 않는 import는 ruff F401). 그래서 T1에서는 import 모듈 집합이 계약 목록의 **부분집합(`<=`)**인지만 보고, T2에서 `==`로 올린다.
- 커밋: feat(recognition-facts): carry 095 runtime reports into 102 runtime facts
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`1c8229f`. Claude 독립 검토 통과(조건 없음): `tests/test_recognition_facts.py`·`test_architecture.py` 22 passed(`--no-cov`), 세 파일 `ruff check`·`ruff format --check`·어댑터 `mypy` 통과, 변경 파일 3개(태스크 표와 같음), `recognition/`·`tracking/`·`segment_facts.py`·`segment_audit.py`·`ingest/`·`api/`·`db/`·`scripts/`·`docs/`·`test_architecture.py`·`conftest.py`·`tracking_payload_fixtures.py`는 `000b150..HEAD` 무변경, 추가 줄에 `Any`·`# type: ignore`·`sleep`·`model_construct`·`logging` 없음, 트레일러 `Task: 109-T1`·`Co-Authored-By: Codex`, `agent_scope.py --range 556613d..1c8229f` rc=0. RED(`recognition_facts` 모듈 없음 `ImportError`) → GREEN 10 passed와 전체 VERIFY 2199 passed·100%(TOTAL 7316문·1642분기, `recognition_facts.py` 4문 100%), 커밋 훅 다섯 개 통과는 Codex 보고(`.agent-reports/109-T1.md`·`109-T1-556613d-*.log` 원문)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `runtime_facts`는 계약 2절 본문과 같다(`model_dump(mode="json", exclude={"model"})` → `RuntimeFacts.model_validate`, 예외를 잡지 않음). 모듈 docstring은 메모 문구 그대로다. `reports()`는 4.1절 여덟 줄을 095 생성자로 만들고 값이 표와 같다. AC-1: `RuntimeStatus` 여덟 값이 순서까지 `RUNTIME_STATUSES`·`RuntimeFacts.status` `Literal`과 같고, `SkipReason`은 `skipped`의 `dict[Literal…] | None`에서 꺼낸 키 `Literal`과, `RecognitionMode`는 `mode` `Literal`과 같다. AC-2: 여덟 상태 parametrize로 `model_dump()`가 네 값과 `==`(그래서 결과에 `model` 없음), `status`가 `str`.
    탐침(제품 미수정, 저장소 밖 임시 스크립트, 합성 입력만): (1) 테스트의 `_imports`가 `from ..pipeline import x`·`from .. import pipeline`·`from setlister import recognition`·`import setlister.pipeline.y`·`from ..recognition.runtime import R` 다섯 모양을 모두 금지 import로 잡는다. (2) 어댑터 import 집합은 `{setlister.recognition.runtime, setlister.tracking.payload}`(계약 목록의 부분집합, T2에서 `==`로 올림). (3) `model`을 버리지 않은 `ready` 보고서는 `extra_forbidden`으로 거절된다. (4) `bundle_invalid` 보고서의 `failure` `"ValueError: C:/secret/path"`·`"valueError"`·`"_Private"`와 `load_seconds` `nan`·`-1.0`이 `runtime_facts`에서 모두 `ValidationError`(T2 4.3절 테스트 대상, 지금 동작 확인).
  - 사소한 점(수용): `tests/recognition_facts_fixtures.py`의 `pytestmark`는 108 `segment_facts_fixtures.py`와 같은 관례다. `_imports`는 108 도우미 복사본이라 `recognition` 안의 `from .pipeline`(실제로는 `setlister.recognition.pipeline`)도 금지로 보는 보수적 판정이며 현재 해당 import는 없다.

### T2 093 통계를 102 인식 사실로 옮기고 OFF의 집계·카탈로그는 버린다
- 담당: Codex
- AC: AC-3, AC-4
- 시작 조건: T1 커밋
- 테스트: unit — tests/test_recognition_facts.py::test_off_stats_keep_only_candidates_and_runtime, tests/test_recognition_facts.py::test_suggest_stats_carry_string_skip_keys_and_tuple_windows, tests/test_recognition_facts.py::test_structural_violations_raise_validation_error, tests/test_recognition_facts.py::test_off_drops_an_invalid_catalog_hash, tests/test_recognition_facts.py::test_adapter_signatures_accept_no_paths_config_or_messages
- 수정 파일: src/setlister/pipeline/recognition_facts.py, tests/recognition_facts_fixtures.py, tests/test_recognition_facts.py
- 메모:
  - contract 3절 `recognition_facts`(규칙 1~5). 도우미(4.2절): `off_stats`, `suggest_stats`, `live_full_stats`, `CATALOG`.
  - `test_off_stats_keep_only_candidates_and_runtime`: 4.2절 표 OFF 두 줄(`ready` 보고서 + `CATALOG`, 런타임 None).
  - `test_suggest_stats_carry_string_skip_keys_and_tuple_windows`: 4.2절 표 SUGGEST 두 줄. 첫 줄은 102 `live_full_facts().recognition`과 `==`(102 도우미 import만), `all(type(k) is str for k in result.skipped)`, `result.window_seconds == (1.0, 3.0)`이고 `tuple`.
  - `test_structural_violations_raise_validation_error`(parametrize 4.3절 표 전부): `pytest.raises(ValidationError)`. 보고서 위반은 `recognition_facts(live_full_stats(), <보고서>)`와 `runtime_facts(<보고서>)` 둘 다로 본다.
  - `test_off_drops_an_invalid_catalog_hash`: `off_stats()`에 `catalog_sha256="cd" * 31` → 예외 없음, `catalog_sha256 is None`(규칙 2).
  - `test_adapter_signatures_accept_no_paths_config_or_messages`(4.3절 끝): `inspect.signature` 이름·종류·기본값.
  - T1의 import 검사를 `==`로 올린다(`setlister.recognition.candidates`의 `RecognitionMode`·`RecognitionStats`, `setlister.recognition.runtime`의 `RuntimeReport`, `setlister.tracking.payload`의 `RecognitionFacts`·`RuntimeFacts`).
- 커밋: feat(recognition-facts): adapt 093 recognition stats into 102 recognition facts
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`5f9eb3d`. Claude 독립 검토 통과(조건 없음): `tests/test_recognition_facts.py`·`test_architecture.py` 38 passed(`--no-cov`), 세 파일 `ruff check`·`ruff format --check`·어댑터 `mypy` 통과, 변경 파일 3개(태스크 표와 같음), `000b150..HEAD`에서 109 스펙 문서와 이 세 파일 밖 변경 없음, 추가 줄에 `Any`·`# type: ignore`·`model_construct`·`logging`·`sleep` 없음, 트레일러 `Task: 109-T2`·`Co-Authored-By: Codex`, `agent_scope.py --range 77556a7..5f9eb3d` rc=0. RED 17 failed(`recognition_facts` 없음) → GREEN 17 passed와 전체 VERIFY 2215 passed·100%(TOTAL 7323문·1644분기, `recognition_facts.py` 11문·2분기 100%), 커밋 훅 통과는 Codex 원문 로그(`.agent-reports/109-T2-77556a7-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `recognition_facts`는 계약 3절 본문과 같다(OFF 분기 → `RecognitionFacts(mode="off", candidates, runtime)`, SUGGEST → `model_dump(mode="json")` + `catalog_sha256`·`runtime` → `model_validate`, 예외를 잡지 않음). import 검사는 `==`로 올라갔고 집합은 계약 1절 세 모듈과 같다. AC-3: OFF 두 줄(`ready`+`CATALOG`, 런타임 None)이 4.2절 기대와 `==`, OFF에 잘못된 해시를 줘도 `None`. AC-4: SUGGEST LIVE_FULL이 102 `live_full_facts().recognition`과 `==`, `skipped` 키가 모두 `str`, `window_seconds`가 `(1.0, 3.0)` 튜플, 인자 생략 시 `runtime`·`catalog_sha256` None. 4.3절 열두 거절 줄 전부 parametrize, 보고서 위반은 `runtime_facts`·`recognition_facts` 둘 다로 본다. 시그니처는 이름·종류·기본값까지 고정.
    탐침(제품 미수정, 저장소 밖 임시 스크립트, 합성 입력만): (1) 열두 거절 줄 모두 의도한 102 규칙으로 거절된다(`failure` 패턴, `load_seconds` `finite_number`·`greater_than_equal`, `ModelId` 패턴, `skipped must have no_window, empty, failed`, 창 `finite_number`·`greater_than_equal`, `Hex64` 패턴). 다른 필드 오류에 섞여 통과하는 줄은 없다. (2) 093·095 생성자는 이 값들을 모두 받아들인다. 그래서 테스트가 `model_copy(update=…)`로 넣은 것은 생성자 검증을 우회한 것이 아니라 생성자로 만들 수 있는 입력과 같다. (3) 집계·`model`·창을 채운 OFF 통계와 `load_failed` 보고서, 잘못된 해시 `"bad"`를 함께 줘도 결과는 `mode`·`candidates`·`runtime`만 남는다. (4) SUGGEST 결과는 `mode`·`skipped` 키·`runtime.status`가 `str`, 창은 `tuple`이다. (5) 불변식 위반 `suggest_stats(3, 1, (0, 1, 0), …)`은 보정 없이 그대로 옮겨진다(규칙 3, T3에서 `inconsistent`).
  - 사소한 점(수용): 거절 테스트는 생성자로 만든 정상 입력에서 `model_copy(update=…)`로 필드 하나만 바꾼다. `model_construct`가 아니고, 위 탐침 (2)대로 생성자 경로와 결과가 같다. **T3 시작 가능.**

### T3 어댑터 사실이 102 빌더에서 LIVE_FULL과 상태별 결측을 그대로 만드는지 확인한다
- 담당: Codex
- AC: AC-5
- 시작 조건: T2 커밋
- 테스트: unit — tests/test_recognition_facts_payload.py::test_adapter_facts_reproduce_the_live_full_recognition_record, tests/test_recognition_facts_payload.py::test_adapter_facts_produce_the_102_missing_and_tags
- 수정 파일: tests/recognition_facts_fixtures.py, tests/test_recognition_facts_payload.py
- 메모:
  - 확인 테스트다. **제품 코드를 바꾸지 않는다**. 실패하면 고치지 말고 멈추고 보고한다. RED 대신 반례 재현을 보고한다:
    작업 사본에서 `recognition_facts`의 OFF 분기를 잠시 지워 OFF 통계가 `model_dump` 경로로 가게 하면 OFF 아홉 줄이 모두 `ValidationError`(`recognition skipped must have no_window, empty, failed`)로 실패하고 나머지 여섯 줄은 통과함을 확인하고 되돌린다(커밋하지 않음).
    OFF 도우미의 `skipped={}`가 102 `payload.py`의 `skipped` 키 검사에서 먼저 거절되므로 뒤의 OFF 규칙(`recognition off must not carry suggest results`)에는 닿지 않는다. 어느 쪽이든 OFF 분기가 없으면 OFF 통계가 102 검증을 통과하지 못한다는 반례다.
    설계 시 probe(제품 미수정)로 4.4절 표 전체를 확인했다.
  - 비교 도우미(이 테스트 파일 안): `build_run_payload(live_full_facts().model_copy(update={"recognition": facts}))`에서 `recognition.`로 시작하는 지표·파라미터·태그, 파라미터 `catalog`, `missing`의 `recognition.`·`catalog` 키를 뽑는다.
  - `test_adapter_facts_reproduce_the_live_full_recognition_record`: contract 4.4절 "LIVE_FULL 재현" — 원래 LIVE_FULL과 뽑은 값이 모두 `==`, 전체 `missing == {"chunks.retries": "not_measured"}`.
  - `test_adapter_facts_produce_the_102_missing_and_tags`(parametrize 4.4절 표의 각 줄, OFF는 상태별로 펼침): 표의 `missing`(정확히 그 키들), 런타임 태그 유무·값, 표에 적은 지표·파라미터. 창 `p50`·`max`·`sum`은 `approx(abs=1e-9, rel=0)`.
- 커밋: test(recognition-facts): confirm adapter facts through the 102 run payload builder
- [x] RED(N/A, 반례 재현)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`f06a79c`. Claude 독립 검토 통과(조건 없음): `test_recognition_facts_payload.py`·`test_recognition_facts.py`·`test_architecture.py` 53 passed(`--no-cov`), 새 파일 `ruff check`·`ruff format --check`·`mypy` 통과, 변경 파일 1개(`tests/test_recognition_facts_payload.py`, 태스크 허용 범위 안. 도우미는 기존 것으로 충분해 `recognition_facts_fixtures.py` 무변경), `000b150..HEAD`에서 `recognition/`·`tracking/`·`segment_facts.py`·`segment_audit.py`·`ingest/`·`api/`·`db/`·`scripts/`·`docs/`·`test_architecture.py`·`conftest.py`·`tracking_payload_fixtures.py`·`pyproject.toml`·`uv.lock` 무변경, 제품 코드 무변경, 추가 줄에 `Any`·`# type: ignore`·`model_construct`·`logging`·`sleep` 없음, 트레일러 `Task: 109-T3`·`Co-Authored-By: Codex`, `agent_scope.py --range 1e49e56..f06a79c` rc=0. GREEN 15 passed, 반례 9 failed·6 passed, 전체 VERIFY 2230 passed·100%(TOTAL 7323문·1644분기), 커밋 훅 다섯 개 통과는 Codex 원문 로그(`.agent-reports/109-T3-1e49e56-*.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: AC-5. LIVE_FULL 재현은 `recognition.` 지표·파라미터·태그, 파라미터 `catalog`, `recognition.`·`catalog` 결측을 원래 `build_run_payload(live_full_facts())`와 정확히 `==`로 비교하고 전체 `missing == {"chunks.retries": "not_measured"}`. 4.4절 표는 OFF 여덟 상태 + 런타임 없음(9줄)과 SUGGEST 여섯 줄로 펼쳐져 각 줄이 `missing`을 정확한 dict로, 파라미터를 정확한 dict로(OFF는 `recognition.mode`만, 카탈로그 없음 줄은 `catalog` 없음), 런타임 태그를 상태별 정확한 값(`bundle_invalid`→`ValueError`, `load_failed`→`IsolatedRankerError`, 나머지 `none`, 런타임 없음→태그 없음)으로, 지표를 창 키를 뺀 뒤 정확한 dict로 본다(그래서 OFF·창 0건에 여분 지표가 있으면 실패). 창 `p50`·`p95`·`max`·`sum`은 `approx(abs=1e-9, rel=0)`. 표에 없는 계산값(진행 중 트립 `p95 27.1`, LIVE `p95 2.9`)까지 고정한 것은 표보다 엄격해 수용.
    탐침(제품 미수정, `src/`를 임시 디렉터리에 복사한 변이체, 합성 입력만): (1) OFF 분기 삭제 → 9 failed·6 passed, 이유는 모두 `recognition skipped must have no_window, empty, failed`(1e49e56 정정 문구와 같음). (2) OFF가 `runtime`을 버림 → OFF 런타임 있는 8줄 실패. (3) SUGGEST가 `catalog_sha256`을 무시 → 카탈로그를 준 SUGGEST 5건(LIVE_FULL 포함) 실패, 카탈로그 없음 줄만 통과. 테스트가 어댑터의 세 갈래를 모두 잡는다.
  - 사소한 점(수용): 카탈로그 인자 생략 여부를 기대 `missing["catalog"] == "not_measured"`로 고르는 것은 암묵적이지만 해당 줄이 하나뿐이고 표와 일치한다. `memory_mib_after_load 1024.0`은 계산값이지만 2^30/2^20로 정확해 `==`도 안전하다. **T1~T3 완료 — spec-verify 시작 가능.**
