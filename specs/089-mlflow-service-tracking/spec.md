---
id: "089"
title: MLflow 서비스 분석 추적 (Dev 전용 서버·분석당 Run·지속 재전송·소급 등록)
status: Done           # 범위 T1 검증 완료(2026-12-22). 나머지는 "후속 연동"
milestone: Post-MVP
domains: [ING, SEG, REC]
prd: [FR-15, NFR-01, NFR-04, NFR-10]   # 운영 관측 FR 추가는 후속 연동 X8-Doc
depends_on: ["015", "016", "018", "071", "072", "082"]
---

# 089 MLflow 서비스 분석 추적

> 작성 기준: Windows Orca 워크트리 `feature/mlflow-service-tracking`, HEAD `9d066fbbc4e8d1fcd07220c77a544a9f455d6b22`(2026-12-22).
> 구현 검증 범위는 T1뿐이다("범위와 완료 조건"). 문서 작성 단계에서 제품 소스·테스트·배포 설정은 바꾸지 않았다. 외부 근거와 조사 기록은 [RESEARCH.md](RESEARCH.md).

## 배경

서비스 분석은 지금 결과를 앱 DB에만 남긴다. 한 분석이 얼마나 걸렸는지, 어떤 모델·임계값으로 돌았는지, 청크가
몇 개 실패했는지를 나중에 비교할 기록이 없다.

- 처리 흐름은 `src/setlister/ingest/pipeline.py`의 `process_youtube_job`(196–218)·`process_upload_job`(227–245) →
  `_extract_chunks_and_finish`(76–112) → `finalize_source`(151–183)다. `finalize_source`는 병합·후보·종료 상태·알림·음량을
  **한 커밋**(182)에 쓰고 바로 오디오를 지운다(183). 실패 분기(213–218, 240–245)도 상태 커밋 뒤 오디오를 지운다.
- 시각은 `sources.created_at`/`updated_at`(`db/models.py` 131–134)뿐이다. 단계별 시작·끝, 청크별 소요, 대기 시간은 저장하지 않는다.
- `chunks.attempt_count`(models.py 145)는 항상 0으로 만들어지고(pipeline.py 96) 어디서도 늘리지 않는다. 즉 "재시도 0"은
  측정값이 아니다.
- 모델·임계값은 코드 상수다: `PANNS_MODEL="panns@1"`, `PANNS_THRESHOLDS(singing=0.05, speech=0.1)`, `PANNS_SMOOTH_SECONDS=1`
  (`segmentation/panns.py` 23, 31–32), `MERGE_GAP_SECONDS=10`, `MIN_CANDIDATE_SECONDS=30`(`segmentation/spans.py` 17–18),
  청크 600초·겹침 15초(`ingest/ffmpeg.py` 46–47), 작업자 2개(`pipeline.py` 65). 분석 결과에는 `segments.model`만 남는다.
- 재시작 복구는 `ingest/resume.py`의 `recover_on_startup`(367–377)이 lifespan(`api/main.py` 32–46)에서 돈다.
- 사용자 수정은 `track_corrections`(models.py 241–259)에 전후 스냅샷으로 남지만, 원래 예측을 가리키는 키가 없다.
  후보를 다시 만들면 `track_id`가 NULL이 된다(`tracklist/service.py` 246–251). 추천을 확정해도(164–197) 고른 `song_id`는
  기록하지 않고 제목·아티스트만 남는다.
- 연구용 MLflow(034·035·069)는 Windows 로컬 서버 `127.0.0.1:5050`, SQLite·artifact `E:/TrackSync/experiments`, 실험
  `TrackSync/recognition-validation`이다. 스크립트(`scripts/track_034.py` 62–79, `scripts/observe_035.py`, `scripts/log_069.py` 68·101)가
  이 주소와 이름을 직접 쓴다. 앱의 `pyproject.toml`·`uv.lock`에는 MLflow가 없다(034 R4). 이 연구 기록은 그대로 보존한다.

## 사용자 스토리

- 운영자로서 Dev에서 분석 하나가 끝나면 그 분석의 설정·처리 시간·청크 성패·분류별 시간·후보 수를 MLflow 한 화면에서 보고 싶다.
- 운영자로서 MLflow가 죽어 있어도 분석과 오디오 삭제가 평소대로 끝나고, MLflow가 살아나면 빠진 기록이 한 번만 채워지길 원한다.
- 평가자로서 예측, 사용자 수정, 검증된 정답을 구분해 정답이 없는 지표를 "평가 불가"로 보고 싶다.
- 운영자로서 이미 끝난 분석 1을 재분석 없이 등록하되, 측정하지 않은 값을 추정해 채우지 않길 원한다.

## 범위와 완료 조건

이 스펙은 **T1 — 추적 설정 모듈 `src/setlister/tracking/config.py`** 하나로 끝난다. 완료 조건은 T1이 로컬 합성 입력(dict 환경변수)만으로
RED → GREEN → VERIFY(라인·브랜치 커버리지 100%)를 통과하는 것이다. 앱 어디에서도 설정을 호출하지 않으며 API, DB, 파이프라인,
배포 설정, 프런트엔드, Dev 데이터, 네트워크는 건드리지 않는다. 설계·배포·A↔D/E 공용 연동과 T2 이후 태스크는 아래 "후속 연동"으로 넘긴다.

## 요구사항

- R1. 서비스 기록은 별도 MLflow 서버의 실험 `TrackSync/service-analysis-dev`에만 쓴다. 클라이언트는 실험 이름이
  `TrackSync/service-` 로 시작하지 않으면 거절하고, 연구 실험·연구 서버에는 읽기·쓰기를 하지 않는다. (FR-15, NFR-10)
- R3. 백엔드는 `http://mlflow:5000`에만 보낸다. 추적 URI 환경변수가 없으면 추적은 꺼지고 분석 동작은 지금과 같다. (NFR-01)
- R3a. 설정의 비밀(salt)과 인라인 인증정보가 섞일 수 있는 URI 원문은 오류 메시지·`repr`에 나오지 않는다. (NFR-04)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 추적 URI 환경변수가 없거나 빈 문자열, When 설정을 읽으면, Then `None`(추적 꺼짐)이고 다른 추적 환경변수는 잘못된 값이어도 검증하지 않는다 | R3 | unit |
| AC-2 | Given 실험 이름이 `TrackSync/service-` 접두사가 아니거나(예: `TrackSync/recognition-validation`), URI가 http(s)가 아니거나 호스트가 비었거나 포트가 비었거나·숫자가 아니거나·1~65535 밖이거나, 인라인 인증정보·경로·query·fragment·공백이 있거나, salt가 없거나 32바이트 미만이거나, timeout이 (0, 30] 밖이거나 유한하지 않거나, Git SHA가 7~40자 소문자 hex가 아니면, When 설정을 읽으면, Then `TrackingConfigError`이고 메시지에 URI 원문·salt가 없으며 원인 예외를 연결하지 않는다 | R1, R3, R3a | unit |
| AC-2a | Given 올바른 URI(끝 `/` 포함)와 salt, When 설정을 읽으면, Then 끝 `/`를 뗀 URI·기본 실험·기본 timeout 5.0이 들어가고 `repr`에 salt가 없다 | R3, R3a | unit |

## 계약

[contract.md](contract.md). 이 스펙의 계약은 **2절(설정)**이다. 1·3~11절은 후속 연동용 설계이며 9절은 D 092 정의 재사용으로 합의됐다.

## 데이터 변경

없음. (앱 DB 변경은 후속 연동 X4-State.)

## 범위 밖

- 연구 실험(034·035·069)의 이동·병합·재게시, 연구 서버 접속.
- 외부 공개, 인증 프록시, Postgres·S3 백엔드, 운영(Production) 배포.
- 워커 안쪽의 순수 추론 시간(청크 처리기 반환 형식 변경 필요) — 후속 태스크로 분리.
- 정답 라벨 수집 화면, 자동 확정, 임계값 재조정(E·D 범위).
- 화면 문구 변경(B), 파형 표시(C).

## 결정 기록

- 2026-12-22 총괄: 643282b의 기술 결정(설정 계약, 092 집계 재사용, E 인식 모드·수정 연결 원칙, 소유권 배정) 승인.
- 2026-12-22 총괄: 이 스펙의 구현 검증 범위는 T1로 한정하고 나머지는 후속 연동으로 분리한다(092와 같은 방식).

## 미결 사항

없음. 아래 후속 연동은 이 스펙의 완료 조건이 아니다.

## 후속 연동 (이 스펙 밖, 별도 검토)

| ID | 내용 | 연동 상대 / 관문 | 출처 |
|---|---|---|---|
| X1-Key | 익명 분석 키(옛 T2) | A 단독, 다음 로컬 단계 후보 | contract.md 2절 끝, tasks.md 후속 T2 |
| X2-REST | REST 전송·타임아웃·검색 후 생성(T4·T5) | A | contract.md 5절 |
| X3-Payload | 파라미터·지표·결측·금지 필드·artifact(T3·T6·T7·T8) | A↔D(092 `coverage.py` 통합)·panns 상수 위치 | contract.md 3·6·9절 |
| X4-State | 추적 상태 테이블·종료 커밋 원자성·전송 스레드·lifespan(T9–T11) | A 단일 편집, 스키마·SQLite 마이그레이션·수명주기 관문 | contract.md 4절, 11절 |
| X5-Backfill | 소급 CLI(T12·T13), 분석 1 등록·Dev 대조(T17) | 총괄 배포 조율 | contract.md 7절 |
| X6-Eval | 예측·사용자 수정·검증 정답, 인식 모드(T14) | A↔E(093), 수정 연결 메타데이터 | contract.md 10절 |
| X7-Deploy | Dev Compose 오버레이·이미지 버전/digest·IAP 접속·장애 검증(T15·T16) | 사용자·총괄 | contract.md 8절, RESEARCH.md |
| X8-Doc | 새 FR(운영 관측), `docs/erd.md`·`docs/prd.md` | 총괄(공용 문서) | contract.md "후속 연동 결정" |

### 후속 요구사항 초안 (원문 보존)

- R2. Dev 전용 Compose 오버레이가 공식 이미지(태그+digest 고정)로 MLflow를 띄운다. 메타데이터 SQLite와 artifact는
  `/srv/tracksync-state/mlflow/`에 앱 DB와 분리해 둔다. worker 1개, 메모리 1 GiB, healthcheck, 로그 제한, 재시작 정책을 둔다.
  호스트 게시는 VM loopback뿐이다. 허용 Host·CORS Origin은 명시 목록이며 와일드카드가 없다. (NFR-04)
- R4. 분석 하나는 Run 하나다. Run 식별자는 비밀 salt로 만든 익명 분석 키로 정하고, 키가 같으면 새 Run을 만들지 않는다. (FR-15)
- R5. 시작·진행·완료·부분 성공·실패를 Run 상태와 태그로 남긴다. 종료 기록 요청은 분석의 종료 상태 커밋과 **같은 트랜잭션**에
  지속 상태로 남는다. 전송은 별도 스레드에서 타임아웃·지수 백오프·재시작 뒤 재개로 이어지며, 전송 실패가 분석·오디오
  삭제를 막거나 늦추지 않는다. (NFR-01, NFR-04)
- R6. Run에 실행 환경·Git SHA·모델·체크포인트 SHA·실제 임계값·병합 설정·장치·카탈로그·기록 스키마 버전을 남긴다. (FR-15)
- R7. 측정한 값만 지표로 남긴다: 단계별 벽시계 시간, 영상 길이 대비 배속, 청크 성공·실패, 재시작 복구 횟수, 분류별 시간
  (D 092 정의), 후보 수, 가창 점수 분포, 추천 수, 측정 가능한 자원. 측정하지 않은 값은 0이 아니라 결측으로 기록하고 이유를 남긴다. (NFR-10)
- R8. artifact로 요약·설정 JSON, 구간·트랙 CSV, 음량 JSON, 가창 점수 히스토그램, 파형·분류 타임라인·분포 SVG, HTML 리포트를
  남긴다. 원본 영상·음성, URL, 이메일, 인증 정보, 사용자 메모, 영상 제목·채널명, 사용자가 입력한 곡명 원문은 넣지 않는다. (NFR-04)
- R9. 소급 등록 CLI는 분석 ID를 받아 앱 DB를 읽기 전용으로 열고, dry-run, 중복 방지, `backfill` 태그, 원래 분석 시각과
  등록 시각 구분을 지원한다. 과거에 측정하지 않은 값은 결측이다. (FR-15, NFR-10)
- R10. 예측·사용자 수정·검증 정답을 분리해 기록하고, 검증 정답이 0건이면 정확도·정밀도·재현율은 `not_evaluable`이다. (FR-15, NFR-10)
- R11. 컨테이너 재생성, 전송 실패, 중복 전송, 서비스 재시작, 장애 복구, 실제 분석 동시 부하를 검증한다. (NFR-01)

### 후속 수용 기준 초안 (원문 보존)

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-3 | Given 같은 salt·같은 분석(id, created_at), When 키를 두 번 만들면, Then 같은 32자리 hex이고 salt나 created_at이 다르면 다르다. salt가 32바이트 미만이면 거절 | R4 | unit |
| AC-4 | Given 금지 필드(url·email·title·channel·note·token)가 섞인 요약, When 기록 페이로드를 만들면, Then 그 키·값이 페이로드 어디에도 없다 | R8 | unit |
| AC-5 | Given 가짜 MLflow REST 서버, When 키로 Run을 얻으면, Then 같은 키의 Run이 있으면 그 Run을 쓰고 없을 때만 `runs/create`를 한 번 부른다 | R4 | integration |
| AC-6 | Given 가짜 서버가 응답하지 않음, When 전송하면, Then 설정한 타임아웃 안에 `TrackingTransportError`로 끝나고 다음 시도 시각이 백오프로 늘어난다 | R5 | integration |
| AC-7 | Given 분석이 `done`/`partial`/`failed`로 끝남, When 종료 커밋을 하면, Then 같은 커밋에 추적 상태가 `terminal_pending`으로 남고 MLflow를 부르지 않는다 | R5 | integration |
| AC-8 | Given 추적 상태가 `terminal_pending`이고 MLflow가 내려가 있음, When 분석이 끝나면, Then 오디오 디렉터리는 지워지고 상태는 그대로 남아 서버 재시작 뒤 전송된다 | R5 | integration |
| AC-9 | Given 같은 분석의 종료 전송이 두 번(재시작·동시 스레드) 일어남, When 전송하면, Then MLflow Run은 하나이고 상태는 `FINISHED`/`FAILED` 하나다 | R4, R5 | integration |
| AC-10 | Given 끝난 분석, When 요약을 만들면, Then 파라미터에 모델·임계값·병합·청크·작업자·스키마 버전이 실제 상수값으로 있다 | R6 | unit |
| AC-11 | Given 재시도 횟수·대기 시간처럼 측정하지 않은 값, When 요약을 만들면, Then 지표 키가 없고 `missing`에 이름과 이유가 있다 | R7 | unit |
| AC-12 | Given 구간·트랙·음량, When artifact를 만들면, Then CSV·JSON·SVG·HTML이 계약의 경로·열 이름으로 생기고 금지 필드가 없다 | R8 | unit |
| AC-13 | Given 분석 ID와 `--dry-run`, When 소급 CLI를 돌리면, Then 앱 DB를 읽기 전용으로 열고 보낼 요약만 출력하며 MLflow를 부르지 않는다 | R9 | integration |
| AC-14 | Given 이미 소급 등록한 분석, When 소급 CLI를 다시 돌리면, Then 새 Run을 만들지 않고 기존 Run ID를 알린다 | R9 | integration |
| AC-15 | Given 사용자 수정은 있고 검증 정답은 없음, When 평가 요약을 만들면, Then 정확도 계열은 `not_evaluable`이고 사용자 수정 수는 따로 센다 | R10 | unit |
| AC-16 | Given Dev 오버레이, When `docker compose config`를 보면, Then 이미지가 digest로 고정되고 포트는 `127.0.0.1`에만, 허용 Host·Origin에 `*`가 없고 메모리 1 GiB·worker 1이다 | R2 | integration |
| AC-17 | Given Dev VM, When 컨테이너 재생성·MLflow 중단 중 분석·백엔드 재시작·동시 분석 2건을 하면, Then Run 수·상태·DB 대조가 맞고 기존 연구 run 수는 그대로다 | R11 | Dev 실행 확인 |
| AC-18 | Given 승인된 배포 뒤, When 분석 1을 소급 등록하면, Then MLflow UI·REST의 값이 앱 DB 읽기 결과와 같다 | R9, R11 | Dev 실행 확인 |

### 후속 데이터 변경 초안 (원문 보존)

**Draft — 공용 소유권 결정 필요.** 앱 DB에 새 테이블 `analysis_tracking` 하나(contract.md "추적 상태 테이블").
기존 테이블·컬럼은 바꾸지 않는다(`create_all`은 새 테이블만 만든다). 확정되면 같은 커밋에서 `docs/erd.md`를 고친다.
MLflow 메타데이터·artifact는 앱 DB 밖 `/srv/tracksync-state/mlflow/`에 둔다.

### 이전 미결 정리 (643282b 시점)

- **T1 관문(contract.md 2절 설정, AC-1·AC-2·AC-2a): 없음.** 2026-12-22 총괄 검토로 독립 구현 관문으로 확정했다.
- 나머지는 하위 관문이다: 새 FR·공용 문서, 이미지 버전/digest, 앱 DB 테이블·SQLite 마이그레이션, 추적 수명주기, E 인식 모드·수정 연결 메타데이터,
  백필·Dev 접속(contract.md "후속 연동 결정" Q1·Q2·Q4·Q6·Q8·Q9). 이 하위 관문들은 위 X1~X8로 옮겼고, 이 스펙의 status는 T1 범위로 Planned다.

## 검증 기록

### T1 구현·독립 VERIFY (2026-12-22, spec-verify 전 중간 기록)

- 구현 커밋: `141b3d4` feat(tracking): read service tracking config from the environment, `6b002fe` fix(tracking): reject empty query/fragment markers and DEL in tracking URI.
  둘 다 `Task: 089-T1`·Codex 트레일러가 있고 `scripts/agent_scope.py --range ac1c0cb..6b002fe` 통과(rc=0).
  변경 파일은 `src/setlister/tracking/__init__.py`, `src/setlister/tracking/config.py`, `tests/test_tracking_config.py`, `tests/test_architecture.py`(`tracking` 추가)뿐이다.
- Claude 독립 VERIFY(HEAD `79e5615`, 094 문서 커밋 뒤 — 코드는 `6b002fe`와 동일). 기존 uv 잠금 환경, `PYTHONUTF8=1`, `uv run --no-sync`, 설치 없음.
  원문은 `.agent-reports/089-T1-claude-verify.txt`(gitignore).

```text
ruff check .                → All checks passed!
ruff format --check .       → 697 files already formatted
mypy                        → Success: no issues found in 93 source files
pytest (T1 named 4개 함수)  → 44 passed in 0.40s
pytest -q                   → 1241 passed, 8 deselected, 8 warnings in 125.05s
src/setlister/tracking/config.py   65 Stmts 0 Miss 24 Branch 0 BrPart 100%
TOTAL                       4422 Stmts 0 Miss 886 Branch 0 BrPart 100%
```

- 계약 대조(contract.md 2절, dbe038c 기준): 꺼짐(없음·빈 값 → `None`, 다른 변수 미검증), URI 규칙 1~7(DEL·원문 `?`·`#` 포함), 실험 접두사,
  salt 32바이트·`repr` 비노출, timeout 유한 (0, 30], Git SHA 7~40자 소문자 hex, 오류 문구 원문·salt 비노출·`from None` — 모두 일치.
- (중간 기록 당시 미실행이던 전체 E2E는 아래 spec-verify에서 실행했다.)

### spec-verify (2026-12-22, HEAD `52ab556`, 코드는 `6b002fe`와 동일)

- 조건: 총괄이 A 워크트리 단독 고정 포트 슬롯 배정, 실제 `data/setlister.db` 미완료 분석 0건(총괄 읽기 전용 확인), 실행 직전·직후 3000/8000/8099 Listen 없음.
  `PYTHONUTF8=1`, `uv run --no-sync`(설치 없음). E2E는 프로세스 한정 `SETLISTER_DATABASE_URL=sqlite:///data/e2e.db`, `SETLISTER_DATA_ROOT=data/e2e-sources`.
  `.env`·실제 DB·라이브 서버를 읽거나 바꾸지 않았고 모델·체크포인트를 내려받지 않았다. 다른 프로세스를 끄지 않았다.
- 원문: `.agent-reports/089-spec-verify-backend.txt`(unit·integration·e2e), `.agent-reports/089-T1-claude-verify.txt`(lint·format·mypy·기본 게이트, gitignore).

```text
1 ruff check .               → All checks passed!
2 ruff format --check .      → 697 files already formatted
3 mypy                       → Success: no issues found in 93 source files
4 pytest -m unit --no-cov    → 925 passed, 324 deselected, 8 warnings
5 pytest -m integration      → 323 passed, 926 deselected, 2 warnings
6 pytest -q (기본 게이트)     → 1241 passed, 8 deselected, TOTAL 4422/0 Miss, 886/0 BrPart, 100%
7 pytest -m e2e --no-cov     → 7 passed, 1 skipped, 1241 deselected
  SKIPPED tests\test_e2e_panns.py:23: no PANNs checkpoint at C:\Users\user\panns_data\Cnn14_DecisionLevelMax.pth (기존 공식 skip)
```

- 프런트엔드 파이프라인은 변경 파일이 없어 실행하지 않았다.

| AC | 검증 테스트 | 결과 |
|---|---|---|
| AC-1 | `tests/test_tracking_config.py::test_tracking_is_disabled_without_uri` (없음·빈 값·다른 변수 잘못돼도 `None`) | 통과 |
| AC-2 | `tests/test_tracking_config.py::test_invalid_tracking_config_is_rejected` (URI 규칙 1~7·DEL·원문 `?`·`#`, 실험·salt·timeout·Git SHA, 문구·원문 비노출·`__cause__ is None`) | 통과 |
| AC-2a | `tests/test_tracking_config.py::test_valid_tracking_config_is_parsed` (끝 `/` 제거, 기본값, `repr`에 salt 없음) | 통과 |
| 아키텍처 | `tests/test_architecture.py::test_every_domain_package_is_covered_by_the_layering_guards` (`tracking` 등록) | 통과 |

| 계약(contract.md 2절) | 구현 위치 | 결과 |
|---|---|---|
| 꺼짐 규칙 | `src/setlister/tracking/config.py` `load_tracking_config` 첫 분기 | 일치 |
| URI 규칙 1~7, 처음 어긴 규칙 문구 | `_normalize_uri` | 일치 |
| 실험 접두사·공백 | `load_tracking_config` | 일치 |
| salt 32바이트·`repr=False` | `load_tracking_config`, `TrackingConfig` | 일치 |
| timeout 유한 (0, 30], 기본 5.0 | `load_tracking_config` | 일치 |
| Git SHA 7~40 소문자 hex, 빈 값 `None` | `load_tracking_config` | 일치 |
| 오류 문구 원문·salt 비노출, `from None` | 전체 | 일치 |
| 추가됨 | 비 UTF-8 salt를 고정 문구로 거절(계약에 없던 방어, 범위 안) | 허용 |

- 범위: `scripts/agent_scope.py --range ac1c0cb..6b002fe` rc=0, 변경 4개 파일·`Task: 089-T1` 트레일러. 094 문서 커밋 뒤에도 코드 변화 없음.
- 참고: unit 925 + integration 323 = 1248이 기본 게이트 1241보다 많은 것은 두 마커를 함께 단 기존 테스트가 있어서다(기본 게이트 수치가 기준).


