# 104 태스크

이 스펙의 태스크는 T1~T7이다. 새 모듈 `src/setlister/tracking/artifacts.py`, 테스트 도우미 `tests/tracking_artifact_fixtures.py`, 새 테스트 `tests/test_tracking_artifacts.py`만 바꾼다.
순수 함수와 합성 입력(contract 10절)만으로 검증한다. 파일 쓰기·스풀·업로드·HTTP·MLflow·파이프라인 연결은 spec.md "후속 연동"이다.

## 공통

- **구현은 Codex**(codex-relay), 태스크 하나씩. 값·이름·문구·서명·템플릿은 [contract.md](contract.md) 1~10절에서 **그대로 복사**한다. 11절은 범위가 아니다.
- 기준: `fbc193b`(102 Done). `setlister.tracking.payload`의 공개 이름(contract 1절 목록)과 `setlister.tracking.outbox.RunKind`만 import한다.
  `payload.py`·`outbox.py`, 089·094·099·101·102의 모듈·테스트·도우미(`tests/tracking_payload_fixtures.py` 포함), `tests/test_architecture.py`, `tests/conftest.py`는 **수정 파일이 아니다**. 바꿔야 할 것 같으면 멈추고 보고한다.
- `artifacts.py`는 `setlister.db`·`ingest`·`segmentation`·`recognition`·`api`·`tracklist`와 같은 패키지의 `rest`·`sender`·`lifecycle`·`recorder`·`batch`·`keys`·`config`를 import하지 않는다(T1 테스트가 `ast`로 확인).
  D의 `setlister.segmentation.coverage`는 이 브랜치에 **없다**. 만들거나 흉내 내지 않는다. 테스트는 `setlister.db.models`를 import해도 된다(라벨·종류·방법 값 대조).
- 파일 시스템·네트워크·시계·난수·환경 변수를 쓰지 않는다(`tmp_path`도 쓰지 않는다). 바이트는 메모리에서만 만든다.
- 백엔드 VERIFY: `PYTHONUTF8=1 uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q`(라인·브랜치 100%).
  설치·`uv sync`·락파일 변경 금지. e2e·고정 포트·네트워크·실제 MLflow·`data/`·`.env`를 쓰지 않는다.
- `tests/test_tracking_artifacts.py` 맨 위 `pytestmark = pytest.mark.unit`. 공통 입력은 `tests/tracking_artifact_fixtures.py`에서만 가져온다(테스트 파일 사이 import 금지, 102 도우미는 artifact 도우미 안에서만 import).
- 부동소수 비교는 `pytest.approx(abs=1e-9)`, 단 `summary.json` 값 보존(AC-2)은 `==`(정확히 같음). 입력 변형은 `model_copy(update=...)` 또는 `model_dump()` → `model_validate`로 만든다(원본 공유 금지 — frozen).
- `Any`·맨 컬렉션·`# type: ignore` 금지. 결측 단언은 부분 이름(contract 2절 `ARTIFACT_PARTS`)과 `MissingReason` 값으로, 문구·템플릿은 계약에서 복사한다.
- 각 렌더러는 `artifact_missing`을 인자로 받는다. T2~T6 테스트는 `decide_artifact_missing`(T3부터 존재) 결과나 직접 만든 dict를 넘긴다.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |
| AC-6 | T6 |
| AC-7 | T7 |

## 태스크

### T1 원문 필드가 없는 artifact 입력 모델과 합성 입력을 만든다
- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_tracking_artifacts.py::test_artifact_inputs_reject_private_fields, tests/test_tracking_artifacts.py::test_artifact_inputs_reject_values_outside_formats, tests/test_tracking_artifacts.py::test_artifact_inputs_reject_structural_violations, tests/test_tracking_artifacts.py::test_artifact_fixtures_are_valid, tests/test_tracking_artifacts.py::test_artifacts_module_imports_only_allowed_modules
- 수정 파일: src/setlister/tracking/artifacts.py, tests/tracking_artifact_fixtures.py, tests/test_tracking_artifacts.py
- 메모:
  - contract 2절 상수 전부, 3절 `AnalysisKey`·`Loudness`·`SegmentRow`·`TrackRow`·`ScoreHistogramFacts`·`ArtifactFacts`와 구조 검사 문구 6개. 4절 이후 함수는 T2부터.
  - 도우미: `LIVE_KEY`·`UPLOAD_KEY`·`BACKFILL_KEY`·`LOUDNESS_26`, `live_full_artifacts()`·`upload_failed_artifacts()`·`backfill_artifacts()` — contract 10절 표 그대로. 매번 새 객체.
  - `test_artifact_inputs_reject_private_fields`(parametrize): `SegmentRow`·`TrackRow`·`ScoreHistogramFacts`·`ArtifactFacts`에 `title`, `artist`, `note`, `source_url`, `channel_name`, `thumbnail_url`, `email`, `user_id`, `source_id` 키를 더해 `model_validate` → `ValidationError`.
  - `test_artifact_inputs_reject_values_outside_formats`(parametrize): 분석 키 대문자 hex·31자·33자, 구간 model `a@b.co`·`https://x@y`·`Panns@1`, label `Singing`·`noise`, 트랙 kind `album`·method `auto`, 음량 101·`-1`·`True`·`1.5`, 점수 1.01·`nan`·`True`, 시작 `-1.0`·`inf`, `suggestion_count` `-1`·`True`, `title_present` `"yes"`·`1` → `ValidationError`.
  - `test_artifact_inputs_reject_structural_violations`(parametrize): 구조 검사 표 6행 각각 → `ValidationError`이고 메시지에 계약 문구가 들어 있으며 입력 값 원문(예: 끝 시각 `3.25`)이 없다. 경계: 구간 끝 = 시작 통과, 트랙 끝 None 통과, 칸 19·21개 거절,
    행 상한은 `MAX_* + 1`개 거절(상한 정확히는 통과 — 음량 86,400개, 구간·트랙은 상한 개수의 같은 행 반복).
  - `test_artifact_fixtures_are_valid`: 세 도우미가 예외 없이 만들어지고 `live_full_artifacts() == live_full_artifacts()`, 서로 다른 객체. `SegmentRow.label` Literal 값 집합 = `{v.value for v in SegmentLabel}`, `TrackRow.kind`·`method` = `TrackKind`·`TrackMethod` 값 집합, `LABEL_COLORS` 키 순서 = `SEGMENT_LABELS`.
  - `test_artifacts_module_imports_only_allowed_modules`: `ast`로 `artifacts.py`의 import를 읽어 `setlister.`로 시작하는 모듈이 `setlister.tracking.payload`·`setlister.tracking.outbox`뿐이고 `outbox`에서는 `RunKind`만 가져옴을 확인한다.
- 커밋: feat(tracking): define privacy-safe inputs for run artifacts
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`12adfe6`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_artifacts.py` 71 passed(`--no-cov`), 세 파일 ruff·format·mypy 통과, `Any`·`# type: ignore` 없음(맨 `dict`는 계약 2절 `LABEL_COLORS` 그대로), 변경 파일 3개(태스크 표와 같음), 트레일러 `Task: 104-T1`·`Co-Authored-By: Codex`, `agent_scope.py --range 884c3c1..12adfe6` rc=0. RED 71 failed → GREEN 71 passed와 전체 VERIFY 1661 passed·100%(TOTAL 5933문·1282분기)는 Codex 보고(`.agent-reports/104-T1.md`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 2절 상수·3절 모델·구조 검사 문구 6개가 계약과 글자 그대로 같다. 네 모델 모두 `frozen`·`extra="forbid"`이고 필드 집합에 원문 필드가 없다(중첩 `analysis`에 `title`을 넣어도 거절). 형식 밖 문자열 9종(`a@b.co`·`https://x@y`·`Panns@1`·`Singing`·`noise`·`album`·`auto`·`yes`·대문자 키)의 오류 문구에 값 원문이 없다(탐침).
    경계: 구간·트랙 끝 = 시작 통과, 칸 19·21 거절, 상한 정확히 통과·`+1` 거절, 트랙 끝 None은 고정 입력으로 확인. 10절 도우미 값(F1 8행 순서, 트랙 3행, `LOUDNESS_26`, 칸 8·18 / 칸 8·missing 1)이 표와 같고 102 도우미는 import만 한다. 합성 값만 쓰고 파일·네트워크·시계를 쓰지 않는다. `ast` 테스트가 `setlister.*` import를 `payload` 허용 이름과 `outbox.RunKind`로 제한한다.
  - 사소한 점(수용): 기반 모델에 계약에 없는 `hide_input_in_errors=True`를 더했다 — AC-1 "문구에 값 원문이 없다"를 지키는 수단이라 맞다(계약 1절 `ConfigDict(frozen=True, extra="forbid")`를 좁히지 않음). 이를 빼는 변형은 pydantic이 입력 repr을 잘라 `3.25` 단언만으로는 못 잡지만 같은 테스트의 `"input_value" not in` 단언이 잡는다(탐침 확인).

### T2 요약·설정 JSON이 Run 기록 값을 그대로 보존한다
- 담당: Codex
- AC: AC-2
- 테스트: unit — tests/test_tracking_artifacts.py::test_canonical_json_is_stable_ascii, tests/test_tracking_artifacts.py::test_summary_json_preserves_the_run_payload, tests/test_tracking_artifacts.py::test_config_json_records_value_source_and_missing
- 수정 파일: src/setlister/tracking/artifacts.py, tests/test_tracking_artifacts.py
- 메모:
  - contract 5절 `canonical_json`, `render_summary_json`, `render_config_json`. `build_run_payload`는 102 것을 그대로 부른다(다시 계산하지 않는다).
  - `test_canonical_json_is_stable_ascii`: 키 순서가 다른 두 dict → 같은 바이트, 끝 `\n`, 비 ASCII 문자열은 `\uXXXX`로 나와 바이트가 ASCII, `float("nan")` → `ValueError`, `0.1 + 0.2` → 왕복 `==`.
  - `test_summary_json_preserves_the_run_payload`(세 입력 parametrize): `payload = build_run_payload(facts.analysis)`, `artifact_missing`은 임의 dict(예 `{"tracks.csv": MissingReason.INCONSISTENT}`)로 → `json.loads` 결과 최상위 키가 계약의 14개와 같고,
    `params`·`tags`·`opening_tags` `==` payload, `metrics == {m.key: m.value}`(정확히 같음, approx 아님), `missing == {k: v.value}`, `outcome`·`end_time_ms`·`run_kind`·`as_of`·`evaluation`·`schema_version "1"`·`artifact_schema_version "1"`·`analysis_key`·`artifact_missing`이 계약대로.
    LIVE_FULL의 `metrics["time.speed_x"]`가 `25.4 / 210`과 `==`.
  - `test_config_json_records_value_source_and_missing`(세 입력): 15개 키가 102 파라미터 단위 이름과 같고, 출처 표대로. LIVE_FULL 15개 모두 값(`db` 1·`runtime` 6·`code_constant` 8), UPLOAD_FAILED·BACKFILL은 contract 10절 기대값. 결측 키는 `value null`·`source "missing"`·`missing`=payload 이유.
- 커밋: feat(tracking): write summary and config artifacts from the run payload
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`58952f5`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_artifacts.py` 78 passed(`--no-cov`), `artifacts.py` 라인·분기 100%(82문·16분기, 이 파일 단위), 두 파일 ruff·format·mypy 통과, `Any`·`# type: ignore` 없음, 변경 파일 2개(태스크 표와 같음), 트레일러 `Task: 104-T2`·`Co-Authored-By: Codex`, `agent_scope.py --range 89bd75f..58952f5` rc=0. RED 7 failed(AttributeError) → GREEN 7 passed와 전체 VERIFY 1668 passed·100%(TOTAL 5949문·1286분기)는 Codex 보고(`.agent-reports/104-T2.md`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `canonical_json`이 계약 5절 인자(`ensure_ascii`·`allow_nan=False`·`sort_keys`·`indent=2`·`(",", ": ")`) + `
` + ASCII 인코딩과 글자 그대로 같고, 테스트가 정확한 바이트(`한`, 끝 줄바꿈)·키 순서 무관·NaN 거절·`0.1 + 0.2` 왕복 `==`을 단언한다.
    `summary.json` 최상위 키 14개가 계약과 같고 모든 값이 `payload`·`record`에서 그대로 옮겨진다(반올림·재계산 없음, `build_run_payload`는 테스트가 102 것을 직접 부름). 세 입력 모두 JSON 왕복 dict `==`(지표 float 정확히 같음, LIVE `time.speed_x == 25.4 / 210`).
    `config.json` 15개 키가 102 `_PARAM_NAMES`와 같고 출처가 계약 표(`db` 1·`runtime` 6·`code_constant` 8, 결측 우선)와 같으며, 테스트는 출처를 구현과 독립된 집합으로 다시 세고 결측 이유를 `payload.missing`과 대조한다. UPLOAD_FAILED(`classifier.model` `no_values`·인식 4개 `not_measured`·나머지 10개 값)와 BACKFILL(`classifier.model`만 `db`, 14개 `not_recorded_at_analysis_time`)이 10절 기대값과 같다.
    출력은 102 payload 값과 고정 문자열뿐이라 새 원문 필드가 생기지 않고 `ensure_ascii`로 ASCII다. import는 표준 `json`·`collections.abc`·pydantic `JsonValue`와 1절 허용 이름(`SCHEMA_VERSION`·`MissingReason`·`RunPayload`)뿐이다.
  - 사소한 점(수용): 15개 키 집합을 테스트가 리터럴로 적는다(102 비공개 `_PARAM_NAMES`와 같음을 검토에서 대조). `artifact_missing` 키를 `ARTIFACT_PARTS`로 검사하지 않는 것은 T2 계약 밖이며 T7 묶음 검사에서 다룬다.

### T3 구간·트랙 표와 표 부분의 결측 판정을 만든다
- 담당: Codex
- AC: AC-3
- 테스트: unit — tests/test_tracking_artifacts.py::test_prediction_key_matches_the_089_rule, tests/test_tracking_artifacts.py::test_segments_csv_columns_order_and_format, tests/test_tracking_artifacts.py::test_tracks_csv_columns_order_and_format, tests/test_tracking_artifacts.py::test_table_parts_become_inconsistent_on_mismatch
- 수정 파일: src/setlister/tracking/artifacts.py, tests/test_tracking_artifacts.py
- 메모:
  - contract 6절 전부와 4절 `decide_artifact_missing`의 뼈대 + `segments.csv`·`tracks.csv` 두 부분 규칙(트랙 검사 5개 포함). 나머지 부분은 T4·T5가 같은 함수에 더한다.
  - `test_prediction_key_matches_the_089_rule`: 테스트가 `hashlib.sha256(f"{key}:{0.0:.3f}:{5.0:.3f}".encode()).hexdigest()[:16]`로 직접 계산한 값과 같고, 끝 None이면 `…:none`, 16자 소문자 hex, 키가 다르면 다르다.
  - `test_segments_csv_columns_order_and_format`: LIVE_FULL → 머리글·9줄·첫/둘째/마지막 행이 contract 10절과 같음. 행을 뒤집거나 섞은 입력 → 같은 바이트. UPLOAD_FAILED → 머리글만. BACKFILL → LIVE_FULL과 같은 바이트.
  - `test_tracks_csv_columns_order_and_format`: LIVE_FULL → 머리글과 세 행(contract 10절 순서, `prediction_key` 포함, 빈 끝·빈 점수는 빈 칸, `true`/`false`). 섞은 입력 → 같은 바이트. 원문 필드가 없으므로 `title`·`artist`·`note` 열이 없다.
  - `test_table_parts_become_inconsistent_on_mismatch`(parametrize): contract 10절 변형(트랙 행 삭제, 후보 점수 하나 바꿈, 추천 수 하나 바꿈, `embedding` 행 추가, 구간 행 삭제, 구간 model 변경) → 해당 부분이 `inconsistent`이고 그 CSV가 머리글만이다. 세 고정 입력은 두 부분 모두 결측이 아니다.
- 커밋: feat(tracking): export segment and track tables for run artifacts
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`4c96374`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_artifacts.py` 90 passed(`--no-cov`), `artifacts.py` 라인·분기 100%(120문·30분기, 이 파일 단위), 두 파일 ruff·format 통과, `mypy`(설정 `packages=["setlister"]`) 대상 통과, `Any`·`# type: ignore` 없음, 변경 파일 2개(태스크 표와 같음), 트레일러 `Task: 104-T3`·`Co-Authored-By: Codex`, `agent_scope.py --range d0c567d..4c96374` rc=0. RED 12 failed(AttributeError) → GREEN 90 passed와 전체 VERIFY 1680 passed·100%(TOTAL 5987문·1300분기)는 Codex 보고(`.agent-reports/104-T3.md`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `prediction_key`가 계약 6절 식(`{key}:{start:.3f}:{end}`, end None은 `none`, ASCII, sha256 앞 16자)과 같고 테스트가 `hashlib`로 따로 계산해 대조하며 키가 다르면 다르다. 두 CSV 머리글·정렬 키가 6절 표와 글자 그대로 같다(구간 `SEGMENT_LABELS.index`, 트랙 `end is None` 먼저). 숫자는 `csv.writer`의 `str(float)`(= `repr`), None은 빈 칸, `title_present`는 `true`/`false`, `lineterminator="
"`, ASCII.
    LIVE_FULL 9줄·첫/둘째/마지막 행, 트랙 3행 순서(후보 → 챕터 → 8.0 후보)가 10절과 같고 BACKFILL은 빈 점수 칸만 다르며, 뒤집은 입력이 같은 바이트, UPLOAD_FAILED는 머리글만이지만 결측 아님. 열에 제목·아티스트·메모·분석 키가 없다(키 원문 부재도 단언).
    `decide_artifact_missing`이 4절 뼈대(결측만·키 오름차순)와 `segments.csv`(라벨별 수·model 집합)·`tracks.csv`(트랙 검사 5개, 다중집합은 `(x is None, x or 0.0)` 정렬) 규칙과 같다. 변형 8개(10절 6개 + 추천 재분배·라벨 변경)가 각 검사를 따로 잡는다(재분배 → `with_suggestions`, 총합 → `suggestions_total`, `embedding` → `auto_titled`, 점수 → 다중집합). 결측이면 머리글만이고 다른 표 부분은 결측이 아니다. 세 고정 입력은 두 부분 모두 결측 아님.
    import는 표준 `csv`·`hashlib`·`io`와 1절 허용 이름(`SEGMENT_LABELS` 추가)뿐이고 T1 `ast` 테스트가 통과한다. 파일·네트워크·시계 없음.
  - 문서 정정: spec.md AC-3 "숫자 형식(소수 3자리 …)"이 계약 6절 `repr(float)`·10절 기대값과 어긋나 "`prediction_key` 안의 시각만 소수 3자리"로 고쳤다(구현·테스트는 확정 계약대로라 바꾸지 않음).
  - 사소한 점(수용): 16자 소문자 hex를 따로 단언하지 않지만 `hexdigest()[:16]`과의 `==`가 이를 포함한다. 섞은 입력은 뒤집기 하나다(구간 시작이 모두 달라 순서가 시작 시각으로 정해짐). 테스트 파일을 mypy에 직접 넘기면 `changes` dict 추론(`object`)으로 `model_copy(update=...)` arg-type 1건이 나오나 테스트는 mypy 게이트 대상이 아니다(T7에서 테스트 정리 시 함께 다뤄도 됨). 같은 시작·끝의 라벨 동률 정렬은 F1에 없어 테스트되지 않지만 구현 키는 계약과 같다.

### T4 음량과 가창 점수 히스토그램 JSON을 결측과 함께 만든다
- 담당: Codex
- AC: AC-4
- 테스트: unit — tests/test_tracking_artifacts.py::test_loudness_json_values_and_missing, tests/test_tracking_artifacts.py::test_score_histogram_json_uses_092_bins, tests/test_tracking_artifacts.py::test_loudness_and_histogram_parts_become_inconsistent
- 수정 파일: src/setlister/tracking/artifacts.py, tests/test_tracking_artifacts.py
- 메모:
  - contract 5절 `render_loudness_json`·`render_score_histogram_json`, 4절 `loudness.json`·`seg_singing_score_hist.json` 규칙.
  - `test_loudness_json_values_and_missing`: LIVE_FULL → `values == list(LOUDNESS_26)`, `unit "0-100 per second"`, `missing_reason null`. UPLOAD_FAILED → `values null`, `missing_reason "no_values"`(= `payload.missing["loudness.values"]`). 음량 `()`와 `loudness_values=0` → `values []`이고 결측 아님.
  - `test_score_histogram_json_uses_092_bins`: `edges`가 092 리터럴 19개와 같다(테스트에 리터럴을 따로 적어 비교), LIVE_FULL `counts` 칸 8·18이 1·`missing 0`, BACKFILL 칸 8·`missing 1`, UPLOAD_FAILED `counts null`·`missing null`·`missing_reason "not_measured"`·`edges` 그대로,
    BACKFILL 히스토그램을 None으로 → `not_recorded_at_analysis_time`. `unit`·`input` 문자열이 계약과 같다.
  - `test_loudness_and_histogram_parts_become_inconsistent`(parametrize): 음량 25개, 음량 있음 + `loudness_values None`, 음량 None + `loudness_values 26`, 히스토그램 missing 0(BACKFILL), 칸 합 3 → 해당 부분 `inconsistent`이고 JSON 데이터가 `null`.
- 커밋: feat(tracking): write loudness and singing score histogram artifacts
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`0384930`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_artifacts.py` 98 passed, `artifacts.py` 라인·분기 100%(139문·38분기, 이 파일 단위), 두 파일 ruff·format 통과, `mypy` 통과, `Any`·`# type: ignore` 없음, 변경 파일 2개(태스크 표와 같음), 트레일러 `Task: 104-T4`·`Co-Authored-By: Codex`, `agent_scope.py --range a44c399..0384930` rc=0. RED 8 failed(AttributeError·KeyError) → GREEN 8 passed와 전체 VERIFY 1688 passed·100%(TOTAL 6006문·1308분기)는 Codex 보고(`.agent-reports/104-T4.md`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `loudness.json`·`seg_singing_score_hist.json` 키·`unit`·`input` 문구가 계약 5절과 글자 그대로 같고 `canonical_json`을 재사용한다. 음량은 `facts.loudness`를 `list`로만 옮겨 값·순서를 보존한다(LIVE `== list(LOUDNESS_26)`, `()` → `[]`이고 결측 아님). `edges`는 결측이어도 항상 있고 092 리터럴 19개와 정확히 `==`(탐침), 칸 20개는 사실의 `counts`를 다시 계산 없이 옮긴다.
    4절 규칙이 글자 그대로다: 음량 둘 다 None → `payload.missing["loudness.values"]`(UPLOAD_FAILED `no_values`), 하나만 None·길이 불일치 → `inconsistent`; 히스토그램 None → `RunKind.BACKFILL`이면 `not_recorded_at_analysis_time` 아니면 `not_measured`, `sum(counts)+missing ≠ 후보 점수 수` 또는 `missing ≠ None 수` → `inconsistent`. 결측이면 `values`·`counts`·`missing`이 `null`이고 `missing_reason`이 이유다.
    변형 6개가 각 절을 따로 잡는다(`sum_three`는 첫 절만, `balanced`는 둘째 절만 어김, `short`·`no_length`·`no_values`는 음량 세 갈래). 세 고정 입력의 결측이 10절 기대값의 T4 부분과 같다(LIVE·BACKFILL 없음, UPLOAD_FAILED `loudness.json no_values`·`seg_singing_score_hist.json not_measured`). 새 import `outbox.RunKind`는 1절 허용 이름이고 T1 `ast` 테스트가 통과한다.
  - 사소한 점(수용): `edges` 비교에 `pytest.approx(abs=1e-9)`를 쓴다(공통 규칙대로; 검토 탐침에서 정확히 `==`). T4 렌더러는 `artifact_missing`의 이유를 그대로 따르므로 사실과 dict가 엇갈린 호출은 T7 묶음 검사에서 다룬다.

### T5 파형·분류 타임라인·분포 SVG를 만든다
- 담당: Codex
- AC: AC-5
- 테스트: unit — tests/test_tracking_artifacts.py::test_waveform_svg_bands, tests/test_tracking_artifacts.py::test_label_timeline_svg_clips_to_duration, tests/test_tracking_artifacts.py::test_distributions_svg_panels, tests/test_tracking_artifacts.py::test_svg_parts_follow_missing_reasons
- 수정 파일: src/setlister/tracking/artifacts.py, tests/test_tracking_artifacts.py
- 메모:
  - contract 7절 렌더러 세 개와 4절 나머지 세 부분(`plots/waveform.svg`, `plots/label_timeline.svg`, `plots/distributions.svg#…` 두 칸) 규칙.
  - 테스트는 줄 단위로 단언한다(정규식이나 XML 파서 대신 `data.decode("ascii").splitlines()` — 템플릿이 고정이므로). 여는·닫는 줄은 계약 문자열과 같다.
  - `test_waveform_svg_bands`(parametrize N = 1, 26, 2000, 2001, 5000): 열 수 `min(N, 2000)`(rect 줄 수 = 2 × 열), 열 i의 `lo`·`hi`·하위 중앙값을 테스트가 따로 계산해 y·height 비교. N=1 값 `[37]` → 두 줄 `<rect x="0" y="63" width="1" height="0" fill="#9aa5b1"/>`·`<rect x="0" y="63" width="1" height="1" fill="#1f2933"/>`.
  - `test_label_timeline_svg_clips_to_duration`: LIVE_FULL → 라벨 글자 4줄이 `SEGMENT_LABELS` 순서, singing 첫 막대가 계약 예시와 같고 둘째(8–30)는 `x="414.961"`·`width="685.039"`, 허밍 막대 없음, rect 7줄. 구간 0개 → 라벨 글자 4줄만.
  - `test_distributions_svg_panels`: LIVE_FULL → 점수 칸 rect 20줄(칸 8·18만 `height="80.000"`, 나머지 `0.000`), 청크 칸 rect 2줄(`v=(12.0, 20.0)`, 두 번째 `height="80.000"`, 첫 번째 `height="48.000"`, `bw=500`). counts 전부 0 → 높이 모두 `0.000`. 청크 시간 `(0.0,)` → 높이 `0.000`.
  - `test_svg_parts_follow_missing_reasons`: UPLOAD_FAILED → 파형 결측 SVG `missing: no_values`, 타임라인 `missing: duration_missing`, 분포 뼈대에 `missing: not_measured`(y 50)·`missing: no_values`(y 160). BACKFILL → 분포 청크 칸 `missing: not_recorded_at_analysis_time`.
    LIVE_FULL 음량 `()`·`loudness_values=0` → 파형 `missing: no_values`. 구간 행 삭제 → 타임라인 `missing: inconsistent`. 세 고정 입력의 `decide_artifact_missing`이 contract 10절 기대값 전체와 같다(부분 8개 중 결측인 것).
- 커밋: feat(tracking): draw waveform, label timeline and distribution artifacts
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`d9a645c`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_artifacts.py` 106 passed(`--no-cov`), `artifacts.py` 라인·분기 100%(210문·68분기, 이 파일 단위), 두 파일 ruff·format 통과, `mypy` 통과, `Any`·`# type: ignore` 없음, 변경 파일 2개(태스크 표와 같음), 트레일러 `Task: 104-T5`·`Co-Authored-By: Codex`, `agent_scope.py --range 2fabd3a..d9a645c` rc=0. RED 8 failed → GREEN 8 passed와 전체 VERIFY 1696 passed·100%(TOTAL 6077문·1338분기)는 Codex 보고(`.agent-reports/104-T5.md`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 세 렌더러의 여는·닫는 줄, 결측 SVG(`0 0 1000 40`, `<text x="8" y="24">`), 속성 순서, `\n` 줄 끝·ASCII가 계약 7절과 글자 그대로 같다. 파형은 `C = min(N, 2000)`, 열 i `lo = i*N//C`·`hi = (i+1)*N//C`, `sorted` 띠의 최솟값·하위 중앙값 `band[(len-1)//2]`·최댓값, 정수만이다. 테스트가 `max`/`min`과 별도 정렬로 따로 계산하고 N=5000(띠 2·3개)이 상·하위 중앙값을 가른다.
    타임라인은 `SEGMENT_LABELS` 순서 글자 4줄, `segments.csv`와 같은 정렬(`_sorted_segments` 공유), `start >= D` 건너뜀, `min(end, D)` 자름, `f(100+x0)`·`f(x1-x0)`이다. LIVE_FULL 7막대(singing `100.000/196.850`·`414.961/685.039`, 허밍 없음)를 손 계산으로 확인했다. 분포는 점수 칸 20개(`f(i*50)`, `counts[i]/m*80`, m=0이면 0.0)와 청크 칸(`sorted`, `bw=1000/n`, 폭 `bw*0.9`, 기준선 210)이고 두 칸 결측 글자는 y 50·160, 두 칸 모두 결측이어도 뼈대를 유지한다.
    4절 나머지 네 부분 규칙이 글자 그대로다(파형 ← `loudness.json` 이유, 아니면 `()` → `no_values`; 타임라인 `duration_missing` 먼저, 다음 `segments.csv` 이유; `#singing_score` ← 히스토그램 이유; `#chunk_wall` ← `payload.missing["chunks.wall"]`). 세 고정 입력의 결측 전체가 10절 기대값과 같다(LIVE `{}`, UPLOAD_FAILED 6개·키 오름차순, BACKFILL 청크 칸 하나).
    탐침(제품 미수정): 시작 = D 구간은 그리지 않음, 구간 역순 입력 같은 바이트, 실시간 청크 None → `not_measured` 글자, D가 0·`inf`·음수 → 타임라인 `duration_missing`, 음량 2,000·2,001개 → 2,000열·결측 없음, 세 고정 입력 SVG 전부에서 xmlns 예외를 지운 뒤 URL·`@`·`<script`·`<style`·`href`·비 ASCII·분석 키 원문 없음. 입력은 합성 값뿐이고 파일·네트워크·시계를 쓰지 않는다.
  - 사소한 점(수용): `start >= D` 경계(시작이 정확히 D)는 단위 테스트에 없고 탐침으로만 확인했다. N=1 기대 줄을 리터럴 대신 공통 식으로 계산한다(같은 값). 렌더러의 `assert`는 결측 판정이 보장한 값의 타입 좁히기로 `payload.py`와 같은 관례다. 사실과 어긋난 `artifact_missing`을 넘긴 호출은 T4와 같이 T7 묶음 검사에서 다룬다.

### T6 외부 참조 없는 HTML 리포트를 만든다
- 담당: Codex
- AC: AC-6
- 테스트: unit — tests/test_tracking_artifacts.py::test_report_html_skeleton, tests/test_tracking_artifacts.py::test_report_html_tables_match_the_summary, tests/test_tracking_artifacts.py::test_report_html_inlines_the_svg_files
- 수정 파일: src/setlister/tracking/artifacts.py, tests/test_tracking_artifacts.py
- 메모:
  - contract 8절 `render_report_html`. 뼈대 줄은 계약에서 그대로 복사한다.
  - `test_report_html_skeleton`: 고정 줄(`<!doctype html>`부터 `<body>`까지, 마지막 `<p>`·`</body>`·`</html>`)이 계약과 같고 `<script`·`href=`·`src=`·`://`(SVG 네임스페이스 제외)·`<img`가 없다. 제목에 키 앞 8자.
  - `test_report_html_tables_match_the_summary`(세 입력): 표 행을 `<tr><th>(.*)</th><td>(.*)</td></tr>`로 읽어 `html.unescape`한 값이 같은 입력의 `summary.json`(T2)의 `params`·`metrics`(`repr`)·`missing`·`artifact_missing`과 같다. 결측 0개 표는 `<p>none</p>`(LIVE_FULL의 artifact 결측).
  - `test_report_html_inlines_the_svg_files`: 세 SVG 파일 바이트(끝 `\n` 뗀 것)가 리포트 안에 그대로 들어 있다.
- 커밋: feat(tracking): render a self-contained html report artifact
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`cc5f18f`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_artifacts.py` 115 passed(`--no-cov`), `artifacts.py` 라인·분기 100%(226문·70분기, 이 파일 단위), 두 파일 ruff·format 통과, `mypy` 통과, `Any`·`# type: ignore` 없음, 변경 파일 2개(태스크 표와 같음), 트레일러 `Task: 104-T6`·`Co-Authored-By: Codex`, `agent_scope.py --range 17241f2..cc5f18f` rc=0. RED 9 failed → GREEN 9 passed와 전체 VERIFY 1705 passed·100%(TOTAL 6093문·1340분기)는 Codex 보고(`.agent-reports/104-T6.md`·`104-T6-verify.log`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: 뼈대 줄이 계약 8절과 글자 그대로다(`<style>`·마지막 `<p>`는 소스에서 `\` 줄 이음으로 나눴지만 출력은 한 줄). Run 표 6행(`run_kind`·`outcome`·`SCHEMA_VERSION`·`ARTIFACT_SCHEMA_VERSION`·`tracksync.analysis_terminal_at`·`tracks.as_of`), 파라미터·지표·Run 결측·artifact 결측 키 오름차순, 지표 `repr`, 빈 표 `<p>none</p>`(LIVE_FULL artifact 결측)이다. 표 테스트가 같은 입력의 `summary.json`을 읽어 `html.unescape` 값으로 비교하고 SVG 테스트가 `<h2>` 바로 뒤 파일 바이트 일치를 본다.
    탐침(제품 미수정): 세 고정 입력 리포트에서 xmlns 예외를 지운 뒤 `://`·`www.`·`<script`·비 ASCII·분석 키 원문 없음, 같은 입력 같은 바이트. T7 출력 검사 3·4번 규칙(이메일 정규식, 능동·외부 참조 11개 토큰)을 미리 적용해도 세 입력 모두 걸리지 않는다(`@`는 `panns@1`·`clews_raw@045` 모델 ID뿐, CSP의 `default-src`는 `src=` 아님). 키·파라미터에 `<"&'>`·`<script>`를 넣으면 `&lt;&quot;&amp;&#x27;&gt;`로 이스케이프되고 원문 `<script>`가 남지 않는다.
  - 사소한 점(수용): 이스케이프는 단위 테스트에 없고 탐침으로만 확인했다(고정 입력 값에 특수문자가 없음). 비 ASCII 채움 값은 `encode("ascii")`에서 `UnicodeEncodeError`로 끝나는데 분석 키는 hex이고 파라미터는 102 허용 목록 값이라 실제로 오지 않으며, 오더라도 T7 규칙 1과 같이 빌더 예외로 호출자가 artifact만 건너뛴다. `svgs` 키 누락은 `KeyError`이며 T7 빌더가 세 키를 항상 채운다.

### T7 결정적 묶음·매니페스트와 출력 개인정보 검사를 만든다
- 담당: Codex
- AC: AC-7
- 테스트: unit — tests/test_tracking_artifacts.py::test_bundle_has_every_file_in_order, tests/test_tracking_artifacts.py::test_bundle_is_deterministic_and_regenerates_from_json, tests/test_tracking_artifacts.py::test_every_artifact_part_is_data_or_one_reason, tests/test_tracking_artifacts.py::test_privacy_check_rejects_unsafe_output, tests/test_tracking_artifacts.py::test_bundle_never_echoes_private_sentinels
- 수정 파일: src/setlister/tracking/artifacts.py, tests/test_tracking_artifacts.py
- 메모:
  - contract 9절 `ArtifactFile`·`ArtifactBundle`·`ArtifactPrivacyError`·`build_artifact_bundle`·`check_artifact_privacy`·`manifest.json`.
  - `test_bundle_has_every_file_in_order`(세 입력): 파일 11개, 경로·`content_type`이 `ARTIFACT_FILES`와 같은 순서, `sha256`이 `hashlib.sha256(data)`와 같음, `manifest.json`의 목록이 앞 10개의 경로·`content_type`·`bytes`·`sha256`과 같고 `missing`이 `bundle.missing`과 같다. `summary.json`의 `artifact_missing`도 같다.
  - `test_bundle_is_deterministic_and_regenerates_from_json`(세 입력): 두 번 빌드 `==`; 구간·트랙 행을 뒤집은 입력 `==`; `ArtifactFacts.model_validate_json(facts.model_dump_json())` 입력 `==`(재시도 복구 바탕 — 오디오·DB 없음).
  - `test_every_artifact_part_is_data_or_one_reason`(세 입력 + T3~T5 변형 몇 개): `ARTIFACT_PARTS` 각각이 `bundle.missing`에 있으면 그 부분의 데이터가 없고(CSV 머리글만·JSON `null`·SVG `missing: <이유>`), 없으면 데이터가 있다(LIVE_FULL 기준 CSV 행 ≥ 1·JSON 값·SVG rect).
  - `test_privacy_check_rejects_unsafe_output`(parametrize): 정상 묶음 파일에서 한 파일을 `model_copy`로 바꿔 넣는다 — 비 ASCII(`"é"`), 탭, `https://x`, `www.example`, `a@b.co`, `<script>`, `href=`, `src=`, `url(`, CSV 칸 `=1+1`·`@x`·`-1`·`+1` → 계약 문구 그대로의 `ArtifactPrivacyError`이고 메시지에 경로·내용이 없다. 정상 묶음과 SVG 네임스페이스는 통과, `panns@1`은 3번에 걸리지 않는다.
  - `test_bundle_never_echoes_private_sentinels`: 세 입력 묶음의 모든 파일에 `PRIVATE-104`, `example.invalid`, `source_url`, `channel_name`, `thumbnail`, `email`이 없다(입력 모델에 넣을 자리가 없음을 출력에서 다시 확인).
- 커밋: feat(tracking): bundle deterministic run artifacts behind an output privacy gate
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`47c8beb`. Claude 독립 검토 통과(조건 없음): `tests/test_tracking_artifacts.py` 149 passed(`--no-cov`), `artifacts.py` 라인·분기 100%(268문·88분기, 이 파일 단위), 두 파일 ruff·format 통과, `mypy` 통과(테스트 파일 포함), `Any`·`# type: ignore` 없음, 변경 파일 2개(태스크 표와 같음), 트레일러 `Task: 104-T7`·`Co-Authored-By: Codex`, `agent_scope.py --range 5597c17..47c8beb` rc=0. RED 34 failed → GREEN 34 passed와 전체 VERIFY 1739 passed·100%(TOTAL 6135문·1358분기)는 Codex 보고(`.agent-reports/104-T7.md`)로 확인했고 이 검토에서 전체를 다시 돌리지 않았다)
  - 검토 확인: `ArtifactFile`·`ArtifactBundle`(frozen·extra forbid)·`ArtifactPrivacyError(ValueError)`·`build_artifact_bundle`·`check_artifact_privacy`가 계약 9절 시그니처와 같다. 빌더는 `build_run_payload` → `decide_artifact_missing` → 앞 10개 → `manifest.json` → 출력 검사 순이고 예외를 잡지 않는다. 파일 11개 경로·순서·`content_type`이 `ARTIFACT_FILES`와 같고, `manifest.json`은 키 정렬 `canonical_json`에 앞 10개의 `bytes`·`content_type`·`path`·`sha256`과 `missing`(자기 자신 없음)이다. 출력 검사는 파일 순서·규칙 순서(1 비 ASCII·탭 → 2 URL → 3 이메일 → 4 능동·외부 11개 토큰 → 5 `.csv`만 수식 시작 칸)이고 xmlns 예외는 계약 상수 그대로만 지운다. T3 테스트 타이핑: 322·419행 `changes` dict에 값 타입을 명시해 T3 검토에서 남긴 mypy arg-type이 사라졌다.
    탐침(제품 미수정): 세 고정 입력 파일 크기 live `[6183, 1799, 247, 245, 316, 533, 3149, 747, 1966, 14544, 2020]`·upload_failed `[5181, …, 2309]`·backfill `[7404, …, 2097]`, 매니페스트 `bytes`·`sha256` 10개 모두 일치, `` 없음, JSON 왕복 사실과 무작위로 섞은(뒤집기 아닌) 구간·트랙 행도 같은 묶음, upload_failed 결측 6개·backfill `chunk_wall` 하나·live 없음이 `summary.json` `artifact_missing`과 같다. 한 파일에 `<script>`·URL·`é`를 함께 넣으면 규칙 1 문구, 앞 파일 규칙 4와 뒤 파일 비 ASCII면 앞 파일 문구(파일 순서), `.json`의 `-1,=2`는 통과(5번은 CSV만), 대문자 `A@B.CO`는 3번, 다른 `xmlns="http://…"`는 2번에 걸린다. `ModelId` 패턴은 `@` 뒤에 점이 없어 3번 오탐이 없다.
  - 사소한 점(수용): 거절 테스트는 CSV 파일 하나만 바꿔서 규칙 순서·파일 순서·대문자 이메일은 탐침으로만 확인했다. `test_every_artifact_part_is_data_or_one_reason`의 기대 결측이 같은 `decide_artifact_missing`이지만 T3~T5에서 리터럴로 고정됐고 이 테스트는 부분별 데이터/결측 배타성을 본다. 메시지에 경로·내용이 없음은 문구 `==`로 포함된다.

## 검증

- 2026-12-23 spec-verify 통과(`884c3c1..1c8d0b4`): ruff·format·mypy 통과, `pytest -q` 1739 passed·라인·분기 100%(`artifacts.py` 268문·88분기), 이 표의 테스트 27개 모두 실행·통과(149 passed). AC 대조·계약 대조·한계는 spec.md "검증 기록".

## 후속(이 스펙의 태스크 아님)

spec.md "후속 연동"과 "미결 사항" D1~D3을 그대로 따른다. 특히 **업로드(Z5-Upload)는 094 Y1을 로컬 MLflow로 확인하기 전에는 태스크로 만들지 않고**, 101 G-Z5는 104가 끝나도 닫혀 있다.
