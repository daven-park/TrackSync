---
id: "094"
title: MLflow 추적 전송 계층 (익명 분석 키·REST 클라이언트·오류 분류)
status: Done
milestone: Post-MVP
domains: [ING]
prd: [FR-15, NFR-01, NFR-04, NFR-10]
depends_on: ["089"]
---

# 094 MLflow 추적 전송 계층

> 작성 기준: A 워크트리 `feature/mlflow-service-tracking`, HEAD `6b002fe`(089-T1 `141b3d4` + 검토 보완). 공용 기준은 qa `9d066fb`이며
> 089~093 예약 뒤 번호다. 089 후속 연동 X1-Key·X2-REST 중 **로컬에서 독립 검증할 수 있는 부분**만 이 스펙으로 확정한다.
> 외부 근거와 조사 기록은 [RESEARCH.md](RESEARCH.md).

## 배경

089-T1로 `src/setlister/tracking/config.py`가 생겼다. 추적 설정(`TrackingConfig`)은 읽지만, 분석을 익명 키로 식별하는 방법과
MLflow 서버와 주고받는 코드는 아직 없다. 089 계약 2절 끝(익명 키)과 5절(REST)은 설계 초안이며 오류 처리 규칙이 정해지지 않았다.

- MLflow REST에는 Run 생성 멱등 키가 없다(RESEARCH.md 1). 응답을 받지 못한 생성 요청은 서버에 반영됐는지 알 수 없다.
- MLflow 공식 Python 클라이언트도 생성(`CreateRun`·`CreateExperiment`)은 408·429에서만 재시도하고, 서버가 쓰기를 마친 뒤 503을 줄 수 있다고 적는다.
- 앱에는 이미 `httpx`가 의존성으로 있고 `httpx.MockTransport`로 네트워크 없이 시험할 수 있다. 새 패키지는 필요 없다.

## 범위와 완료 조건

이 스펙은 **T1~T6**으로 끝난다. 새 모듈 `src/setlister/tracking/keys.py`, `rest.py`, `batch.py`와 그 테스트만 바꾸며,
`httpx.MockTransport`와 합성 입력만으로 RED → GREEN → VERIFY(라인·브랜치 커버리지 100%)를 통과하는 것이 완료 조건이다.
앱 어디에서도 이 코드를 호출하지 않는다. 서비스 시작·DB 스키마·전송 큐·실제 MLflow 접속·Dev 배포·이미지·A/D/E 데이터 연동은 "후속 연동"이다.

## 사용자 스토리

- 운영자로서 기록에 원래 분석 번호·제출 시각·salt가 드러나지 않되, 같은 분석은 언제나 같은 Run으로 모이길 원한다.
- 운영자로서 MLflow가 잠시 응답하지 않아도 "다시 보내도 되는 실패", "고쳐야 하는 실패", "반영됐는지 모르는 생성"이 구분되어
  나중에 중복 Run을 만들지 않고 이어서 보낼 수 있길 원한다.

## 요구사항

- R1. 익명 분석 키는 `HMAC-SHA256(salt, "source:<id>:<created_at UTC ISO>")`의 소문자 hex 앞 32자다. 같은 입력은 같은 키,
  salt·id·시각 중 하나라도 다르면 다른 키다. 키·오류 메시지·`repr` 어디에도 salt·id·시각 원문이 나오지 않는다. (FR-15, NFR-04)
- R2. REST 요청 결과를 `TRANSIENT`(다시 보내도 안전) / `PERMANENT`(같은 요청은 다시 실패) / `UNKNOWN_OUTCOME`(쓰기 반영 여부 모름)
  으로 분류한다. 생성 요청의 응답 미수신·5xx는 `UNKNOWN_OUTCOME`이다. 오류에는 작업 이름·분류·HTTP 상태·검증된 오류 코드만 담고
  URI·응답 본문·요청 값은 담지 않는다. (NFR-01, NFR-04)
- R3. 실험은 이름으로 찾고 없을 때만 만든다. 이름이 이미 있다는 응답이면 다시 찾는다. 삭제된 실험이나 `TrackSync/service-`가 아닌 이름은 거절한다. (FR-15, NFR-10)
- R4. Run은 분석 키 태그로 찾고 없을 때만 만든다. 생성 결과를 모르면 생성을 다시 보내지 않고 한 번 다시 찾는다. 같은 키 Run이 여럿이면
  가장 먼저 시작한 Run을 고르고 중복 수를 알린다. (FR-15)
- R5. 기록 묶음은 MLflow 한도(파라미터 100, 태그 100, 지표 1000, 합계 1000, 키·값 250자, 요청 1 MB) 안으로 나눠 보내고, 한도를 넘는 항목은
  보내기 전에 거절한다. Run 상태 갱신과 태그 설정 요청 형식을 고정한다. (FR-15, NFR-10)
- R6. 이 계층은 재시도 루프·대기·지속 상태를 갖지 않는다. 호출자가 다음 시도를 정할 수 있게 분류만 돌려준다. 정확히 한 번은 보장하지 않으며
  보장하지 못하는 경우를 계약에 적는다. (NFR-01)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 같은 salt·id·시각(naive는 UTC로 간주, aware는 UTC로 변환), When 키를 만들면, Then 32자 소문자 hex로 같고 salt·id·시각 하나만 달라도 다르다. naive와 같은 순간의 `+09:00` aware 시각은 같은 키다 | R1 | unit |
| AC-2 | Given salt 32바이트 미만 또는 id가 0 이하·`bool`, When 키를 만들면, Then `AnalysisKeyError`이고 메시지가 계약 문구와 같으며 salt·id 원문이 없다 | R1 | unit |
| AC-3 | Given 모의 전송이 연결 실패·응답 시간 초과·408·429·500·503·400·404·302·깨진 JSON을 돌려줌, When 멱등 작업과 생성 작업을 부르면, Then 계약 3절 표대로 분류되고 메시지는 계약 2절 형식이며 URI·본문·salt가 없다 | R2 | unit |
| AC-4 | Given 이름 조회가 404 `RESOURCE_DOES_NOT_EXIST`, When 실험을 얻으면, Then 생성을 한 번 부르고 id를 돌려준다. 생성이 `RESOURCE_ALREADY_EXISTS`면 다시 조회해 그 id를 쓴다 | R3 | unit |
| AC-5 | Given 조회 결과가 삭제된 실험이거나 이름이 `TrackSync/service-`로 시작하지 않음, When 실험을 얻으면, Then 요청 없이 또는 조회 뒤 `PERMANENT`이고 생성·복원 요청을 보내지 않는다 | R3 | unit |
| AC-6 | Given 같은 키 Run이 0개·1개·2개, When Run을 얻으면, Then 0개면 생성 1회(키 태그 포함), 1개면 생성 0회, 2개면 시작 시각이 이른 Run과 중복 수 1을 돌려준다 | R4 | unit |
| AC-7 | Given 생성 요청이 응답 시간 초과 또는 503, When Run을 얻으면, Then 생성을 다시 보내지 않고 검색을 한 번 더 하며 찾으면 그 Run(`found_after_unknown`), 못 찾으면 `UNKNOWN_OUTCOME` 오류 | R4, R6 | unit |
| AC-8 | Given 파라미터 150·태그 20·지표 1200, When 묶음을 나누면, Then 모든 요청이 한도·1 MB 안이고 항목이 빠짐·중복 없이 한 번씩 들어간다 | R5 | unit |
| AC-9 | Given 키나 값이 250자 초과·비유한 지표·같은 파라미터 키에 다른 값, When 묶음을 나누면, Then 보내기 전에 `BatchLimitError`이고 메시지에 값 원문이 없다 | R5 | unit |
| AC-10 | Given 모의 전송, When 묶음 기록·상태 갱신·태그 설정을 부르면, Then 경로·메서드·JSON 본문이 계약 5절과 같다 | R5 | unit |

## 계약

[contract.md](contract.md). 이 스펙의 계약은 1~6절이다. 7절(Artifact)·8절(후속 인터페이스)은 후속 연동용이며 완료 조건이 아니다.

## 데이터 변경

없음.

## 범위 밖

- 재시도 대기·백오프 스케줄, 지속 상태(DB/outbox), 백그라운드 전송 스레드, 앱 lifespan 연결.
- Artifact 업로드 구현(경로 대응이 공식 문서로 확정되지 않음 — contract 7절).
- 실제 MLflow 서버 접속, Dev 배포, Compose 오버레이, 이미지 버전.
- 기록할 파라미터·지표 내용(089 X3-Payload), D 구간 집계·E 평가 연동.
- 089 문서·공용 문서(`specs/README.md`, `docs/`, `DESIGN.md`) 편집.

## 결정 기록

- 2026-12-22 총괄: 094 번호 배정. 089 X1-Key·X2-REST의 로컬 독립 부분만 확정하고 나머지는 후속으로 보존.
- 2026-12-22 설계: 익명 키는 089 초안의 HMAC-SHA256 정의를 유지한다. 키 함수는 `config.py`가 아니라 새 `keys.py`에 둔다(089-T1 파일과 테스트를 다시 열지 않기 위해).
- 2026-12-22 설계: 서버 응답 모델은 `extra="ignore"`로 받는다. MLflow 응답에는 버전마다 필드가 더 붙기 때문이며, 우리가 쓰는 필드만 타입으로 검증한다.
- 2026-12-22 T3 검토: 생성 뒤 재조회(`RESOURCE_ALREADY_EXISTS`·`UNKNOWN_OUTCOME`)가 404가 아닌 이유로 실패하면 그 조회 오류를 그대로 던진다(원래 오류는 `__context__`로만 남는다).
  재조회는 한 번뿐이고 생성은 다시 보내지 않는다. 실험 이름은 서버에서 유일하므로 호출자가 처음부터 다시 해도 중복이 생기지 않는다. T4 `resolve_run`의 재검색 실패도 같은 규칙을 따른다.
- 2026-12-22 T4 검토: `resolve_run`은 검색 결과를 `(start_time, run_id)`로 정렬해 가장 이른 Run(같은 시각이면 run_id가 작은 쪽)을 고른다. 결과를 모르는 생성 뒤 재검색 실패는 T3처럼 그 검색 오류를 던진다.
  검색 응답의 실험 소속은 요청의 `experiment_ids` 필터에 맡기며 응답에서 다시 비교하지 않는다(`MlflowRun` 계약에 실험 id 없음).
- 2026-12-22 T5 검토: `split_batch`의 크기 식은 계약대로 `json.dumps(separators=(",", ":"))`(기본 `ensure_ascii=True`) UTF-8 길이이며, T6 전송(httpx `json=`, `ensure_ascii=False`)의 실제 본문은 이 값 이하라 한도가 보수적으로 지켜진다.
  봉투와 한 항목만으로 한도를 넘으면 계약 문구 밖의 `BatchLimitError("batch entry exceeds maximum request body size")`를 낸다. 실제 한도에서는 비정상적으로 긴 `run_id`에서만 닿고 값 원문이 없어 수용한다.
- 2026-12-23 T6 검토: `log_batch`는 `BatchRequest`를 다시 검증하지 않는다. 한도·비유한 값 검증은 `split_batch`(T5)가 맡고, 직접 만든 NaN 묶음은 요청 전 `ValueError`로 끝난다. 호출자(Y5)는 `split_batch` 결과만 보낸다.

## 미결 사항

없음. 아래 후속 연동은 이 스펙의 완료 조건이 아니다.

## 후속 연동 (이 스펙 밖, 별도 검토)

| ID | 내용 | 연동 상대 / 관문 | 출처 |
|---|---|---|---|
| Y1-Artifact | Artifact 프록시 업로드(`PUT …/mlflow-artifacts/artifacts/<path>`)와 `artifact_uri` 대응 검증 | A, 로컬 MLflow 또는 Dev 확인 관문 | contract.md 7절 |
| Y2-Retry | 재시도 대기(30초×2^(n−1), 최대 1시간)와 시도 횟수 지속 | A, 089 X4-State | 089 contract 4절 |
| Y3-State | DB 상태 테이블·리스·`run_id` 커밋으로 중복 생성 창 줄이기 | A 단일 편집, 스키마·SQLite 마이그레이션 관문 | 089 contract 4절, contract.md 6절 |
| Y4-Lifecycle | 앱 시작 시 설정 읽기·전송 스레드 | A, 수명주기 관문 | 089 X4-State |
| Y5-Payload | 파라미터·지표·결측·금지 필드, D 092·E 093 연동 | A↔D/E | 089 X3·X6 |
| Y6-Deploy | 실제 서버 대상 계약 확인(이미지 버전, `/api/2.0/mlflow` 경로, 오류 본문), Dev 배포 | 사용자·총괄 | 089 X7 |

## 검증 기록

- 날짜: 2026-12-23. 검증 HEAD `029df07`(= 검토된 `8b15dbd` + 099 문서 `edfbb12` + 099 계약 코드 블록 포맷 `029df07`). 094 구현 범위 `f57a704..1f43c53`(T1~T6 구현·검토 커밋).
- 범위: 백엔드만(094는 `src/setlister/tracking/`과 테스트만 바꿨다). 프론트엔드는 이 스펙이 건드리지 않아 돌리지 않았다.
- 고정 게이트(모두 `PYTHONUTF8=1 uv run --no-sync`, 순서대로):
  1. `ruff check .` — All checks passed!
  2. `ruff format --check .` — 첫 실행은 `specs/099-tracking-outbox-retry/contract.md` 코드 블록 1건(094 밖, `edfbb12`)으로 실패. 총괄 지시로 공백·줄바꿈만 포맷한 별도 docs 커밋 `029df07`을 남기고 1단계부터 다시 실행 → 706 files already formatted.
  3. `mypy` — Success: no issues found in 96 source files.
  4. `pytest -m unit --no-cov -v` — 1019 passed, 324 deselected.
  5. `pytest -m integration --no-cov -v` — 323 passed, 1020 deselected.
  6. `pytest -q` — 1335 passed, 8 deselected. Required test coverage of 100% reached. Total coverage: 100.00% (TOTAL 4685문·0 누락, 952분기·0 부분).
     094 파일: `tracking/keys.py` 16문·6분기 100%, `tracking/rest.py` 175문·38분기 100%, `tracking/batch.py` 72문·22분기 100% (`config.py` 65·24 100%).
  7. 격리 E2E `pytest -m e2e --no-cov -v -rs`(`SETLISTER_DATABASE_URL=sqlite:///data/e2e.db`, `SETLISTER_DATA_ROOT=data/e2e-sources`) — 7 passed, 1 skipped.
     건너뜀: `test_e2e_panns.py::test_panns_classifier_runs_on_the_real_checkpoint` — 이 PC에 PANNs 체크포인트가 없음(`~/panns_data/Cnn14_DecisionLevelMax.pth`). 모델을 받지 않았다.
     사전 점검: 3000·8000·8099 LISTEN 없음, `data/e2e.db`를 읽기 전용(`mode=ro`)으로 열어 `sources`·`chunks` 0행(미완료 행 없음). 정리 확인: `e2e.db` SHA-256 전후 동일, `data/e2e-sources` 생성 안 됨, 세 포트 다시 비어 있음.
- 외부 접속·실제 MLflow·모델·설치·`.env`·Dev·제품 코드 변경 없음.

| AC | 테스트 (tests/…) | 결과 (4단계 -v 실행 수) |
|---|---|---|
| AC-1 | test_tracking_keys.py::test_analysis_key_is_stable_and_salted | 1 passed |
| AC-2 | test_tracking_keys.py::test_analysis_key_rejects_bad_inputs_without_echoing_them | 4 passed |
| AC-3 | test_tracking_rest.py::test_responses_are_classified_by_status_and_operation, ::test_transport_errors_never_echo_uri_body_or_salt | 40 + 4 passed |
| AC-4 | test_tracking_rest.py::test_experiment_is_found_or_created_once | 5 passed |
| AC-5 | test_tracking_rest.py::test_deleted_or_foreign_experiment_is_rejected | 11 passed |
| AC-6 | test_tracking_rest.py::test_run_is_reused_by_analysis_key | 5 passed |
| AC-7 | test_tracking_rest.py::test_unknown_create_outcome_is_resolved_by_search | 8 passed |
| AC-8 | test_tracking_batch.py::test_batch_is_split_within_mlflow_limits | 1 passed |
| AC-9 | test_tracking_batch.py::test_oversized_entries_are_rejected | 11 passed |
| AC-10 | test_tracking_rest.py::test_batch_update_and_tag_requests_match_contract (+ ::test_batch_update_and_tag_requests_classify_503_as_transient) | 1 + 3 passed |

- 계약 대조: `inspect`로 `keys`·`rest`·`batch`의 상수·열거값·시그니처·모델 설정(frozen·extra)을 contract.md 1~6절과 비교해 모두 같다. 7·8절은 범위 밖이라 구현이 없다.
  094 diff(`src`)에 `Any`·`# type: ignore`·맨 컬렉션·`setlister.api` import 없음. `setlister.tracking`을 import하는 앱 코드 없음(범위 "앱 어디에서도 호출하지 않는다"와 일치). DB·ERD 변경 없음.
- 화면 확인: UI 도메인 없음(해당 없음).
- `specs/README.md` 현황 갱신은 이 스펙 범위 밖(공용 문서)이라 하지 않았다. 총괄이 반영한다.
