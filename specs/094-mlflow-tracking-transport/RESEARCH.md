# 094 조사 기록

조사일 2026-12-22, HEAD `6b002fe`. 문서 읽기만 했다(실제 MLflow 접속·설치·테스트 실행 없음). 문서 사이트는 v3.19.0, 소스는 GitHub `master` 기준이므로
Dev에 둘 이미지 버전(089 권장 `v3.18.2`)과 다를 수 있다 — 후속 Y6에서 실제 서버로 다시 확인한다.

## 1. 공식 문서·소스에서 확인한 것

| 사실 | 출처 |
|---|---|
| REST는 `/api` 아래, POST는 `Content-Type: application/json` 필수. 경로 예 `/api/2.0/mlflow/runs/create` | https://mlflow.org/docs/latest/api_reference/rest-api.html |
| `GET 2.0/mlflow/experiments/get-by-name`(`experiment_name`) → `experiment`. "Throws `RESOURCE_DOES_NOT_EXIST` if no experiment with the specified name exists." "This endpoint will return deleted experiments, but prefers the active experiment…" | 같은 문서 |
| `POST 2.0/mlflow/experiments/create`(`name`, `artifact_location`, `tags`) → `experiment_id`. "Throws `RESOURCE_ALREADY_EXISTS` if a experiment with the given name exists." | 같은 문서 |
| `POST 2.0/mlflow/runs/search`(`experiment_ids`, `filter`, `run_view_type`, `max_results` 기본 1000, `order_by`, `page_token`) → `runs`, `next_page_token`. 태그 필터 형식 `tags."key" = 'value'` | 같은 문서 |
| `POST 2.0/mlflow/runs/create`(`experiment_id`, `run_name`, `start_time` ms, `tags`) → `run.info.run_id`, `run.info.artifact_uri`("URI of the directory where artifacts should be uploaded") | 같은 문서 |
| `POST 2.0/mlflow/runs/log-batch`: 요청 1 MB, 지표 ≤1000, 파라미터 ≤100, 태그 ≤100, 합계 ≤1000, 키 ≤250자, 파라미터·태그 값 ≤250자. "logging the same param (key, value) is permitted - that is, logging a param is idempotent." 다른 값은 오류 | 같은 문서 |
| `POST 2.0/mlflow/runs/update`(`run_id`, `status`, `end_time`) → `run_info`. RunStatus `RUNNING`·`SCHEDULED`·`FINISHED`·`FAILED`·`KILLED` | 같은 문서 |
| `POST 2.0/mlflow/runs/set-tag`(`run_id`, `key`, `value`) | 같은 문서 |
| Artifact 프록시 `PUT 2.0/mlflow-artifacts/artifacts/<path:artifact_path>`(GET 다운로드, DELETE 삭제). 프록시 모드 Run의 URI는 `mlflow-artifacts:/…` | 같은 문서, https://mlflow.org/docs/latest/self-hosting/architecture/tracking-server/ |
| 오류 본문 `{"error_code": ..., "message": ...}`(`MlflowException.serialize_as_json`) | https://github.com/mlflow/mlflow/blob/master/mlflow/exceptions.py |
| HTTP 상태: `RESOURCE_DOES_NOT_EXIST` 404, `RESOURCE_ALREADY_EXISTS` 400, `INVALID_PARAMETER_VALUE` 400, `BAD_REQUEST` 400, `INVALID_STATE` 500, `INTERNAL_ERROR` 500, `TEMPORARILY_UNAVAILABLE` 503, `REQUEST_LIMIT_EXCEEDED` 429, `PERMISSION_DENIED` 403, `UNAUTHENTICATED` 401, 알 수 없는 코드 500 (`ERROR_CODE_TO_HTTP_STATUS`). proto 주석은 `RESOURCE_ALREADY_EXISTS`를 레거시로 500이라 하지만 서버가 쓰는 표는 400 | 같은 파일, https://github.com/mlflow/mlflow/blob/master/mlflow/protos/databricks.proto |
| 공식 클라이언트 재시도 코드 `_TRANSIENT_FAILURE_RESPONSE_CODES = {408, 429, 500, 502, 503, 504}`. 재시도 안전 목록에 없는 POST(CreateRun·CreateExperiment 포함)는 `_UNPROCESSED_REQUEST_RESPONSE_CODES = {408, 429}`에서만 재시도. 주석: "MLflow's own server can return 503 after it commits a write, so 503 isn't one." | https://github.com/mlflow/mlflow/blob/master/mlflow/utils/request_utils.py , …/rest_utils.py |
| Run 생성 멱등 키·client request id 없음 | REST 문서(089 RESEARCH.md 1과 같음) |

## 2. 확인하지 못한 것 (구현 전 남은 결정)

| 항목 | 영향 | 처리 |
|---|---|---|
| `artifact_uri`(`mlflow-artifacts:/<exp>/<run>/artifacts`)를 PUT 경로 `<path>`로 그대로 쓰는지, 헤더·응답 | Artifact 업로드 | 094 범위에서 제외, Y1에서 로컬 MLflow 또는 Dev로 확인 |
| 삭제된 실험 이름으로 새 생성이 막히는지 | 실험 이름 재사용 | 094는 삭제된 실험을 PERMANENT로 멈춘다(복원·재생성 안 함). 운영자가 처리 |
| `Experiment.lifecycle_stage`·`experiment_id` 필드 이름 원문 | 응답 모델 | 같은 문서의 Experiment 구조 필드로 널리 쓰이는 이름. Y6에서 실제 응답으로 확인 |
| `v3.18.2` 서버의 오류 코드·상태가 위 `master` 표와 같은지 | 분류 | Y6 |

## 3. 설계 근거 요약

- 생성 작업만 응답 미수신·5xx를 `UNKNOWN_OUTCOME`으로 둔 것은 공식 클라이언트가 생성 POST를 408·429에서만 재시도하는 이유와 같다.
- `resolve_run`이 결과를 모르는 생성 뒤 생성 대신 검색을 한 번 더 하는 것은, 생성 요청에 분석 키 태그를 함께 넣기 때문에 반영됐다면 검색으로 찾을 수 있어서다.
  SQLite 백엔드 단일 서버에서는 커밋된 Run이 바로 검색된다고 가정한다(Y6에서 확인). 검색에도 없으면 판단을 호출자에게 넘긴다.
- 검색 `max_results=10`은 중복을 알리기 위한 값이다(정상은 0~1개). `next_page_token`이 있으면 `duplicate_count`는 하한이다.
- 모의 전송은 `httpx.MockTransport`(httpx 0.28, 기존 의존성)로 충분하다. 고정 포트 `http.server`는 쓰지 않는다(089 초안의 integration 테스트 방식을 대체).
