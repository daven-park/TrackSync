# 094 태스크

이 스펙의 태스크는 T1~T6이다. 모두 `src/setlister/tracking/`의 새 모듈과 새 테스트 파일만 바꾸며 `httpx.MockTransport`와 합성 입력만으로 검증한다.
Artifact·재시도 대기·상태 저장·수명주기·배포·데이터 연동은 spec.md "후속 연동" Y1~Y6이다. 구현 위임은 총괄이 따로 배정한다.

> 2026-12-23 spec-verify 통과(HEAD `029df07`): 고정 게이트 1~7, 전체 1335 passed·100%, 격리 E2E 7 passed·1 skipped(PANNs 체크포인트 없음). 상세는 spec.md "검증 기록".

## 공통

- **구현은 Codex**(codex-relay). 값·이름·문구·시그니처는 [contract.md](contract.md) 1~6절에서 **그대로 복사**한다. 7·8절은 범위가 아니다.
- 백엔드 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q`(라인·브랜치 커버리지 100%).
- 테스트 파일 맨 위 `pytestmark = pytest.mark.unit`. 실제 네트워크·MLflow·`data/`·환경변수·`.env`를 쓰지 않는다. 고정 포트 서버를 띄우지 않는다.
- REST 테스트는 `httpx.MockTransport(handler)`로 만든 `httpx.Client`를 `MlflowRestClient("http://mlflow:5000", client)`에 넣는다.
  handler는 받은 `httpx.Request`를 목록에 쌓고 `httpx.Response(status, json=...)`를 돌려준다. 시간 초과는 handler에서
  `raise httpx.ReadTimeout("timed out", request=request)`, 연결 실패는 `raise httpx.ConnectError("refused", request=request)`.
  요청 본문 비교는 `json.loads(request.content)`로 한다.
- 새 의존성 없음(`httpx`는 기존 런타임 의존성). `pyproject.toml`·`uv.lock` 변경 금지. `Any`·맨 컬렉션·`# type: ignore` 금지.
- `src/setlister/tracking/config.py`와 `tests/test_tracking_config.py`(089-T1)는 수정 파일이 아니다. `tests/test_architecture.py`는 이미 `tracking`을 덮는다.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1, AC-2 | T1 |
| AC-3 | T2 |
| AC-4, AC-5 | T3 |
| AC-6, AC-7 | T4 |
| AC-8, AC-9 | T5 |
| AC-10 | T6 |

## 태스크

### T1 salt와 분석 id·시각으로 익명 분석 키를 만든다
- 담당: Codex
- AC: AC-1, AC-2
- 테스트: unit — tests/test_tracking_keys.py::test_analysis_key_is_stable_and_salted, tests/test_tracking_keys.py::test_analysis_key_rejects_bad_inputs_without_echoing_them
- 수정 파일: src/setlister/tracking/keys.py
- 메모:
  - contract.md 1절 그대로. 표준 라이브러리만(`hmac`, `hashlib`, `datetime`).
  - `test_analysis_key_is_stable_and_salted`: salt `b"x" * 32`, id 1, naive `datetime(2026, 12, 22)` → 결과가
    `hmac.new(b"x" * 32, b"source:1:2026-12-22T00:00:00.000000+00:00", hashlib.sha256).hexdigest()[:32]`(메시지는 **리터럴**)와 같고
    `re.fullmatch("[0-9a-f]{32}", key)`. 두 번 불러도 같다. aware `datetime(2026, 12, 22, 9, tzinfo=timezone(timedelta(hours=9)))`도 같은 키.
    salt `b"y" * 32`, id 2, `datetime(2026, 12, 22, 0, 0, 0, 1)` 중 하나만 바꾸면 각각 다른 키. 키 안에 `"1"`·`"2026"` 같은 원문 조각을 찾는 검사는 하지 않는다(hex라 우연히 겹칠 수 있다).
  - `test_analysis_key_rejects_bad_inputs_without_echoing_them`(parametrize): salt `b"x" * 31`, id `0`, `-1`, `True`.
    각 경우 `AnalysisKeyError`이고 메시지가 contract 1절 표의 문구와 **정확히** 같으며 `"x" * 31`이 메시지에 없다.
    잘못된 **타입**(str salt, float id, str 시각)은 mypy가 막으므로 테스트하지 않는다(`cast`·`# type: ignore` 금지).
- 커밋: feat(tracking): derive an anonymous analysis key
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`1abb79e`; Codex 전체 1246 passed·100%, Claude 독립 검토 통과: 범위 테스트 5 passed·keys.py 라인·브랜치 100%, agent_scope rc=0)

### T2 REST 요청 결과를 재시도 가능·영구·결과 모름으로 분류한다
- 담당: Codex
- AC: AC-3
- 테스트: unit — tests/test_tracking_rest.py::test_responses_are_classified_by_status_and_operation, tests/test_tracking_rest.py::test_transport_errors_never_echo_uri_body_or_salt
- 수정 파일: src/setlister/tracking/rest.py
- 메모:
  - contract.md 2·3절 그대로: `Operation`, `FailureKind`, `TrackingTransportError`, `CREATE_OPERATIONS`, `build_http_client`, `MlflowRestClient.__init__`,
    그리고 내부 요청 메서드(이름 자유, 예: `_request(operation, method, endpoint, *, params=None, body=None) -> JsonValue`)와 분류.
  - 이 태스크에서 공개 작업 메서드(실험·Run·기록)는 만들지 않는다. 테스트는 내부 요청 메서드를 `GET_EXPERIMENT`(멱등)와 `CREATE_RUN`(생성)으로 부른다.
    내부 메서드를 테스트에서 부르기 위해 이름은 밑줄 없이 `request`로 해도 된다(공개해도 무방).
  - `test_responses_are_classified_by_status_and_operation`(parametrize): 연결 실패, `ReadTimeout`, 408, 429, 500, 503, 400, 404(오류 코드 `RESOURCE_DOES_NOT_EXIST`
    아닌 `INVALID_PARAMETER_VALUE`), 302, 200 + 본문 `"not json"` 각각을 두 작업에 대해 contract 3절 표의 `kind`·`status`·`error_code`와 비교.
    200 + `{"ok": true}`는 오류 없음.
  - `test_transport_errors_never_echo_uri_body_or_salt`: 응답 본문 `{"error_code": "TEMPORARILY_UNAVAILABLE", "message": "secret-body"}` + 503을 `CREATE_RUN`으로 →
    `str(error) == "MLflow create_run failed: unknown_outcome (HTTP 503) TEMPORARILY_UNAVAILABLE"`, `"secret-body"`·`"mlflow:5000"`가 메시지에 없고
    `error.__cause__ is None`. `error_code`가 `"bad code!"`이면 `error_code is None`이고 메시지 끝에 코드가 없다.
  - `build_http_client`는 `follow_redirects is False`와 타임아웃 값을 확인한다(같은 테스트 안 단언 1~2줄).
- 커밋: feat(tracking): classify MLflow REST outcomes
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`f9a0bd8`; Codex 전체 1290 passed·100%, Claude 독립 검토 통과: 범위 테스트 44 passed·rest.py 라인·브랜치 100%, ruff·mypy(패키지) 통과, agent_scope `8177452..f9a0bd8` rc=0, 모의 전송 추가 확인(ConnectTimeout↔WriteTimeout·ProxyError, 301, 2xx 빈 본문·모델 불일치, 오류 코드 필터) 계약 3절과 일치)
  - T3 인계: `request`는 오류가 아닌 404 `RESOURCE_DOES_NOT_EXIST`·400 `RESOURCE_ALREADY_EXISTS`도 `TrackingTransportError(PERMANENT)`로 던지고 `status`·`error_code`를 보존한다. T3는 이를 잡아 (상태, 코드)가 정확히 맞을 때만 처리하고 나머지는 다시 던진다. 반환형이 `JsonValue | BaseModel`이라 모델 결과는 `isinstance`로 좁힌다.

### T3 서비스 실험을 이름으로 찾고 없을 때만 만든다
- 담당: Codex
- AC: AC-4, AC-5
- 테스트: unit — tests/test_tracking_rest.py::test_experiment_is_found_or_created_once, tests/test_tracking_rest.py::test_deleted_or_foreign_experiment_is_rejected
- 수정 파일: src/setlister/tracking/rest.py
- 메모:
  - contract.md 4절 "실험" 1~5 그대로. 경로 `GET /api/2.0/mlflow/experiments/get-by-name?experiment_name=...`, `POST /api/2.0/mlflow/experiments/create`.
  - `test_experiment_is_found_or_created_once`(parametrize 세 경우): (a) 조회 200 active → 요청 1개, (b) 조회 404 `RESOURCE_DOES_NOT_EXIST` → 생성 200 `{"experiment_id": "7"}` → `"7"`, 요청 2개,
    (c) 조회 404 → 생성 400 `RESOURCE_ALREADY_EXISTS` → 재조회 200 → 그 id, 요청 3개. 생성 요청 본문은 `{"name": "TrackSync/service-analysis-dev"}`.
  - `test_deleted_or_foreign_experiment_is_rejected`: 조회 200 `lifecycle_stage: "deleted"` → `PERMANENT`이고 생성 요청 0개.
    이름 `TrackSync/recognition-validation`과 `TrackSync/service-` → 요청 0개로 `PERMANENT`.
  - 조회 응답 예: `{"experiment": {"experiment_id": "3", "name": "...", "lifecycle_stage": "active", "artifact_location": "mlflow-artifacts:/3"}}`.
- 커밋: feat(tracking): find or create the service experiment
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`82a88d8`; Codex 범위 16 passed·전체 1306 passed·100%, Claude 독립 검토 통과: 범위 테스트 16 passed, `tests/test_tracking_rest.py` 60 passed·rest.py 라인·브랜치 100%(111문·28분기), ruff·format·mypy(`tracking`) 통과, 변경 파일 rest.py·test_tracking_rest.py 2개, 트레일러 `Task: 094-T3`·`Co-Authored-By: Codex`, agent_scope `1a576a7..82a88d8` rc=0)
  - 검토 확인: (상태, 오류 코드) 쌍을 정확히 비교한다(404+다른 코드, 400+`RESOURCE_DOES_NOT_EXIST`, 400+다른 코드, 409+`RESOURCE_ALREADY_EXISTS`는 그대로 PERMANENT). 접두사 밖·접두사뿐인 이름은 요청 0개.
    `RESOURCE_ALREADY_EXISTS`와 `UNKNOWN_OUTCOME`(503·ReadTimeout·2xx 모델 불일치) 뒤 재조회는 정확히 1회이고 생성은 다시 보내지 않는다. 재조회가 여전히 404면 각각 PERMANENT(`GET_EXPERIMENT`)·원래 UNKNOWN_OUTCOME(`CREATE_EXPERIMENT`, 503 보존).
    재조회 자체가 실패하면(429·503·연결 실패·삭제됨) 그 조회 오류를 던진다 — 계약 4절 5는 이 경우를 정하지 않았고, 실험 이름은 서버에서 유일하므로 호출자가 1부터 다시 해도 중복 생성이 없어 수용한다(결정 기록).
    입력은 이름, 반환은 `experiment_id` 문자열(정수 id는 모델 불일치로 PERMANENT). 응답의 `experiment.name`은 비교하지 않는다(계약 범위 밖).
  - T4 인계: `request(..., model=...)`와 `assert isinstance` 좁히기, `(status, error_code)` 정확 비교 패턴을 그대로 쓴다. `resolve_run` 3에서 생성 `UNKNOWN_OUTCOME` 뒤 `find_runs` 1회가
    0개면 원래 오류, 검색 자체가 실패하면 그 검색 오류(`SEARCH_RUNS`)를 던져 T3와 같게 한다 — 어느 경우에도 생성은 다시 보내지 않는다. 수정 파일은 rest.py·test_tracking_rest.py뿐.

### T4 분석 키로 Run을 찾고 결과를 모르는 생성은 다시 보내지 않는다
- 담당: Codex
- AC: AC-6, AC-7
- 테스트: unit — tests/test_tracking_rest.py::test_run_is_reused_by_analysis_key, tests/test_tracking_rest.py::test_unknown_create_outcome_is_resolved_by_search
- 수정 파일: src/setlister/tracking/rest.py
- 메모:
  - contract.md 4절 "Run 검색"·"Run 생성"·"resolve_run" 그대로. 검색 본문은 계약의 JSON과 **같은 dict**인지 비교한다.
  - `test_run_is_reused_by_analysis_key`(parametrize): 검색 결과 0개 → 생성 1회, 생성 본문 `tags[0] == {"key": "tracksync.analysis_key", "value": key}`, `origin="created"`;
    1개 → 생성 0회, `origin="found"`, `duplicate_count=0`; 2개(start_time 200·100) → start_time 100인 Run, `duplicate_count=1`.
    키 `"ABC"`와 `tags={"tracksync.analysis_key": "x"}`는 요청 0개로 `ValueError`(계약 문구).
  - `test_unknown_create_outcome_is_resolved_by_search`(parametrize): 생성이 `ReadTimeout`이나 503일 때, 두 번째 검색이 Run 1개 → `origin="found_after_unknown"`, 생성 요청 수 1;
    두 번째 검색이 0개 → `TrackingTransportError(kind=UNKNOWN_OUTCOME)`이고 생성 요청 수 1, 검색 요청 수 2. 생성이 429면 검색 1회·생성 1회 뒤 `TRANSIENT`.
  - 응답 예: `{"runs": [{"info": {"run_id": "r1", "start_time": 100, "artifact_uri": "mlflow-artifacts:/3/r1/artifacts", "status": "RUNNING"}, "data": {}}]}`,
    생성 `{"run": {"info": {...}, "data": {}}}`. 테스트 키는 `"0" * 32`.
- 커밋: feat(tracking): resolve the run of an analysis key
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`d174975`; Codex 범위 13 passed·전체 1319 passed·100%, Claude 독립 검토 통과: 범위 테스트 13 passed, `tests/test_tracking_rest.py`·keys·config 121 passed·rest.py 라인·브랜치 100%(162문·38분기), ruff·format·mypy(`setlister` 패키지) 통과, 변경 파일 rest.py·test_tracking_rest.py 2개, 트레일러 `Task: 094-T4`·`Co-Authored-By: Codex`, agent_scope `ea7e4b7..d174975` rc=0)
  - 검토 확인: 검색 본문은 계약 JSON과 같은 dict, 생성 태그는 키 태그가 첫째이고 호출자 태그 순서를 유지한다. 키 검증은 `re.fullmatch`라 대문자·따옴표·끝 줄바꿈을 요청 0개로 거절하고, `resolve_run`은 태그 덮어쓰기를 검색 전에 거절한다(요청 0개).
    결과는 `(start_time, run_id)`로 다시 정렬해 같은 시각이면 run_id가 작은 Run을 고른다. 생성은 호출마다 최대 1회이고 `UNKNOWN_OUTCOME`(ReadTimeout·WriteTimeout·5xx·2xx 모델 불일치) 뒤 검색은 정확히 1회다. 0개면 원래 생성 오류(503·코드 보존), 재검색 실패는 그 `SEARCH_RUNS` 오류(T3 결정과 같음).
    생성 `TRANSIENT`(429·연결 실패)·`PERMANENT`(400·409)와 첫 검색 실패(429·연결 실패·모델 불일치)는 그대로 던지고 생성하지 않는다. 오류 문구에 URI·본문·`message`가 없다. 검색 결과의 실험 소속은 요청 필터(`experiment_ids`)에 맡기고 응답에서 다시 비교하지 않는다(계약 범위 밖, `MlflowRun`에 실험 id 필드 없음).
    참고(T4 무관·기존): `mypy tests/test_tracking_rest.py`를 직접 돌리면 T2 테스트 90·92행 `method: str` 인자 오류 2건이 나온다. 프로젝트 mypy 설정(`packages = ["setlister"]`)은 테스트를 검사하지 않아 게이트에는 영향 없다.
  - T5 인계: 수정 파일은 새 `src/setlister/tracking/batch.py`(+ 새 `tests/test_tracking_batch.py`)뿐이며 rest.py는 건드리지 않는다. 계약 5절 `batch.py` 상수·`Metric`·`BatchRequest`·`BatchLimitError`·`split_batch`와 검증 문구를 그대로 복사하고 순수 함수로 둔다(네트워크·`MlflowRestClient` 없음). `log_batch` 연결은 T6.

### T5 기록 묶음을 MLflow 한도 안으로 나누고 넘는 항목은 미리 거절한다
- 담당: Codex
- AC: AC-8, AC-9
- 테스트: unit — tests/test_tracking_batch.py::test_batch_is_split_within_mlflow_limits, tests/test_tracking_batch.py::test_oversized_entries_are_rejected
- 수정 파일: src/setlister/tracking/batch.py
- 메모:
  - contract.md 5절 `batch.py` 그대로(상수·`Metric`·`BatchRequest`·`BatchLimitError`·`split_batch`). 순수 함수, 네트워크 없음.
  - `test_batch_is_split_within_mlflow_limits`: 파라미터 150(`p000`~`p149`), 태그 20, 지표 1200 → 요청 3개, 각 개수 (100,0,0), (50,20,930), (0,0,270).
    모든 요청의 직렬화 길이 ≤ `MAX_BODY_BYTES`, 합쳐서 입력과 같은 키 집합·같은 순서. 빈 입력 → `[]`. 값이 긴(250자) 지표 키 대신 큰 본문을 만드는 경우:
    키 250자 파라미터 100 + 값 250자 태그 100을 넣어도 1 MB를 넘지 않음을 확인(한도 안에서 크기 분할이 필요 없는 경우).
    크기 분할 자체는 `MAX_BODY_BYTES`를 `monkeypatch.setattr`로 작게(예: 2000) 바꿔 요청이 더 쪼개지는지 본다.
  - `test_oversized_entries_are_rejected`(parametrize): 키 251자(param·tag·metric 각각), 빈 키, 파라미터 값 251자, 태그 값 251자, 지표 값 `nan`·`inf`, `step=-1`, `timestamp=-1`.
    각 경우 `BatchLimitError`이고 메시지가 계약 문구와 정확히 같으며 251자 값 원문이 없다.
- 커밋: feat(tracking): split run records within MLflow batch limits
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`4053082`; Codex 전체 1331 passed·100%, Claude 독립 검토 통과: 범위 테스트 12 passed·batch.py 라인·브랜치 100%(72문·22분기), 인접 tracking·architecture 133 passed, ruff·format·mypy(`setlister` 96파일) 통과, 변경 파일 batch.py·test_tracking_batch.py 2개, 트레일러 `Task: 094-T5`·`Co-Authored-By: Codex`, agent_scope `a1f33a1..4053082` rc=0)
  - 검토 확인: 상수·`Metric`·`BatchRequest`(frozen, extra forbid)·`BatchLimitError`·검증 문구 4종이 계약 5절과 같고 값 원문을 넣지 않는다. 순수 함수(네트워크·`rest.py` import 없음).
    크기는 빈 봉투(`run_id`, 빈 배열 3개) + 항목 JSON + 같은 배열 안 두 번째부터 쉼표 1바이트로 누적해 계약 식과 바이트 단위로 같다(테스트가 정확한 한도·한도−1에서 확인).
    합성 무작위 200회(따옴표·역슬래시·제어문자·한글·이모지·U+2028, 한도 1 MB·20000·7000)에서 파라미터→태그→지표 순서·입력 순서 유지, 빠짐·중복 없음, 개수 한도(100·100·1000·합 1000), 빈 요청 없음, 계약 크기 ≤ 한도를 확인했다.
    빈 입력 → `[]`. 250자(코드 포인트 기준, 이모지 250개 포함)는 통과, 251자·빈 키·NaN·±inf·`step`/`timestamp` −1은 거절. 소수 timestamp는 pydantic이 거절한다.
    한 항목만으로도 봉투+항목이 한도를 넘으면 계약에 없는 `BatchLimitError("batch entry exceeds maximum request body size")`를 낸다 — 실제 한도에서는 `run_id`가 약 1 MB일 때만 닿고 문구에 값이 없어 수용한다(결정 기록).
    참고: `Metric.value`에 `True`를 넣으면 pydantic lax 변환으로 `1.0`이 된다(계약 검증 대상 밖, 호출자가 정하는 Y5 영역).
  - T6 인계(준비 완료): 계약 식은 `ensure_ascii=True` 기준이고 httpx 0.28.1 `json=`은 `ensure_ascii=False, separators=(",", ":"), allow_nan=False`로 인코딩한다. 비ASCII는 실제 본문이 더 작고 ASCII는 같으므로 무작위 확인에서 httpx 본문 ≤ 계약 크기였다.
    따라서 `log_batch`는 기존 `request(..., body=...)`(httpx `json=`)로 보내고, 본문은 `{"run_id", "params":[{"key","value"}], "tags":[{"key","value"}], "metrics":[metric.model_dump()]}` 외 필드를 더하지 않아야 한도가 유지된다. 비유한 값은 T5가 미리 거절하므로 `allow_nan=False`에 닿지 않는다. 수정 파일은 rest.py·test_tracking_rest.py뿐이며 batch.py는 import만 한다.

### T6 기록 묶음·Run 상태·태그 요청을 계약 형식으로 보낸다
- 담당: Codex
- AC: AC-10
- 테스트: unit — tests/test_tracking_rest.py::test_batch_update_and_tag_requests_match_contract
- 수정 파일: src/setlister/tracking/rest.py
- 메모:
  - contract.md 5절 `rest.py` 표 그대로(`RunStatus`, `log_batch`, `update_run`, `set_tag`). `log_batch`는 T5의 `BatchRequest`를 받는다(`batch.py` import).
  - 한 테스트에서 세 호출의 경로·메서드·JSON 본문을 비교한다. 예: `update_run("r1", RunStatus.FINISHED, 1766361600000)` → `{"run_id": "r1", "status": "FINISHED", "end_time": 1766361600000}`.
    `set_tag`에 251자 값 → 요청 0개로 `BatchLimitError`. 세 작업이 503에서 `TRANSIENT`(멱등)인지 parametrize 한 줄로 확인한다.
- 커밋: feat(tracking): send batch, status and tag requests
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`1f43c53`; Codex 전체 1335 passed·100%, Claude 독립 검토 통과: 범위 테스트 4 passed, `tests/test_tracking_rest.py`·`tests/test_tracking_batch.py` 89 passed·rest.py 라인·브랜치 100%(175문·38분기)·batch.py 100%, 수집 1335(e2e 8 제외)로 보고 수와 일치, ruff·format·mypy(`setlister` 96파일) 통과, 변경 파일 rest.py·test_tracking_rest.py 2개, 트레일러 `Task: 094-T6`·`Co-Authored-By: Codex`, agent_scope `7d65731..1f43c53` rc=0. 전체 파이프라인·E2E는 이 검토에서 다시 돌리지 않았다)
  - 검토 확인: `RunStatus` 4값(`SCHEDULED` 없음), 세 메서드의 경로·메서드·JSON 본문이 계약 5절 표와 같고 응답은 무시한다(`None` 반환). `set_tag`는 T5 `_validate_key_value("tag", …)`를 재사용해 빈 키·251자 키·251자 값을 요청 0개로 거절한다.
    모의 전송 추가 확인: 세 작업 모두 408·429·5xx·ReadTimeout·RemoteProtocolError·ConnectError → TRANSIENT, 3xx·400·404·2xx 비JSON → PERMANENT로 계약 3절 멱등 열과 같다. 오류 문구에 본문·URI가 없다.
    한글·이모지·U+2028 묶음의 httpx 본문(155 B)이 계약 크기 식(175 B) 이하이고 내용은 계약 봉투와 같다. 빈 `BatchRequest`는 빈 배열 3개로 보낸다.
  - 남는 위험(결정 기록): `log_batch`는 받은 `BatchRequest`를 다시 검증하지 않는다. `split_batch`를 거치지 않고 직접 만든 묶음은 개수·크기 한도를 넘을 수 있고, NaN 지표는 httpx `allow_nan=False`에서 `TrackingTransportError`가 아닌 `ValueError`로 요청 전에 실패한다(값 원문 없음). 계약은 검증을 `split_batch`에 두므로 수용하고, Y5 호출 규칙에 "묶음은 항상 `split_batch` 결과만 보낸다"를 넣는다.
    `batch._validate_key_value`를 모듈 밖에서 import하는 것은 계약 5절 "검증 함수 재사용"의 직접 구현이라 수용한다(공개 이름으로 바꿀지는 후속 정리).
