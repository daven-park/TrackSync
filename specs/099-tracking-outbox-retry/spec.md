---
id: "099"
title: MLflow 추적 로컬 지속 outbox (재시도·재시작 복구·단일 Run 보장)
status: Done
milestone: Post-MVP
domains: [ING]
prd: [FR-15, NFR-01, NFR-04, NFR-10]   # 운영 관측 FR 추가는 089 X8-Doc
depends_on: ["089", "094"]
---

# 099 MLflow 추적 로컬 지속 outbox

> 작성 기준: A 워크트리 `feature/mlflow-service-tracking`, HEAD `8b15dbd`(094 T1~T6 구현·검토 완료, **094 최종 spec-verify는 대기 중**).
> 089 후속 연동 X4-State 중 **앱 DB·파이프라인을 건드리지 않고 로컬에서 독립 검증할 수 있는 부분**과 094 계약 8절 Y2-Retry·Y3-State를 이 스펙으로 확정한다.
> 문서 작성 단계에서 제품 소스·테스트·DB·마이그레이션·`specs/README.md`·공용 문서는 바꾸지 않았다.

## 배경

094로 MLflow REST 한 번의 호출과 그 실패 분류(`TRANSIENT`·`PERMANENT`·`UNKNOWN_OUTCOME`)는 생겼지만, 실패한 기록을 **언제·몇 번 다시 보낼지**,
**프로세스가 죽은 뒤 어디서 이어갈지**, **두 전송자가 같은 분석을 동시에 다루지 않게 할 방법**은 없다. 094 계약 6절은 이 빈자리를 Y2·Y3으로 남겼다.

- MLflow REST에는 Run 생성 멱등 키가 없다(094 RESEARCH 1). 응답을 받지 못한 생성은 서버에 반영됐는지 모른다. 094 `resolve_run`은 한 번의 호출 안에서만 재생성을 막는다.
- 089 RESEARCH 3절은 앱 DB 새 테이블(종료 커밋과 같은 트랜잭션)을 추천했지만, 그 길은 `db/models.py`·SQLite 마이그레이션·`pipeline.py`를 함께 바꾼다.
  이번 배정은 이 공용 파일을 **총괄이 따로 배정하는 후속 작업**으로 남기라고 정했다.
- 그래서 099는 추적 모듈이 **스스로 소유하는 별도 SQLite 파일**(outbox)에 지속 상태를 두고, 그 위에 리스·재시도·재시작 복구·단일 Run 식별을 만든다.
  앱 DB와 파이프라인에 연결하는 방법(어느 파일 경로, 어느 커밋 지점)은 인터페이스로만 정한다.
- SQLAlchemy 2.0.52(기존 의존성)와 Python 내장 SQLite 3.49.1로 충분하다. 새 패키지는 필요 없다.

## 범위와 완료 조건

이 스펙은 **T1~T8**로 끝난다. 새 모듈 `src/setlister/tracking/outbox.py`, `sender.py`, `recorder.py`와 그 테스트 파일 3개만 만들며,
임시 디렉터리의 **실제 SQLite 파일**과 `httpx.MockTransport` 가짜 MLflow만으로 RED → GREEN → VERIFY(라인·브랜치 커버리지 100%)를 통과하는 것이 완료 조건이다.
앱 어디에서도 이 코드를 부르지 않는다. `pipeline.py`·`resume.py`·`api/main.py`·`db/models.py` 연결, 앱 DB 스키마, 전송 스레드 기동, 실제 MLflow 접속,
Dev 배포는 "후속 연동"이다.

## 사용자 스토리

- 운영자로서 MLflow가 몇 시간 내려가 있어도, 살아나면 빠진 분석 기록이 **한 번만** 채워지길 원한다.
- 운영자로서 백엔드가 기록을 보내는 도중 재시작돼도 같은 분석의 Run이 둘로 갈라지지 않길 원한다.
- 운영자로서 고칠 수 없는 실패(형식 오류, 삭제된 실험)는 무한히 재시도하지 않고 멈춰 이유를 남기고, 고친 뒤 다시 걸 수 있길 원한다.
- 사용자로서 추적 기능이 꺼져 있거나 고장 나도 분석과 오디오 삭제가 지금과 똑같이 끝나길 원한다.

## 요구사항

- R1. outbox는 추적 모듈 전용 SQLite **파일** 하나다(앱 DB와 분리, `:memory:` 거절). 모든 쓰기 트랜잭션은 `BEGIN IMMEDIATE`로 시작해 프로세스·스레드 사이에
  직렬화되고, WAL·`synchronous=FULL`로 커밋 뒤 전원·프로세스 종료에도 남는다. 기존 의존성(SQLAlchemy Core)만 쓴다. (NFR-01)
- R2. 분석 하나는 outbox 행 하나(익명 분석 키가 기본 키)이며 Run ID는 한 번 정해지면 바뀌지 않는다. 사건(진행·종료)은 분석별 증가 순번으로 쌓이고,
  같은 사건을 다시 넣어도 하나만 남는다. 종료 사건은 분석당 하나이며 첫 종료가 이긴다. 종료 뒤의 진행 사건은 받지 않고, 아직 안 보낸 진행 사건은 **다음에 들어오는 진행이나 종료가 대체**한다
  (그래서 어느 순간이든 보낼 사건은 진행 최대 1건 또는 종료 1건이다). (FR-15)
- R3. 전송자는 행 하나를 **리스**(소유자 토큰 + 만료 시각)로 잡은 뒤에만 다루며, 모든 상태 쓰기는 "내가 아직 리스를 가졌을 때만" 반영된다(펜싱).
  리스를 잃으면 더 쓰지 않고 물러난다. 죽은 전송자의 리스는 만료 뒤 다른 전송자가 이어받는다. (NFR-01)
- R4. 실패는 094 분류로 처리한다. `TRANSIENT`·`UNKNOWN_OUTCOME`은 `min(30초 × 2^(n−1), 3600초)` 뒤 다시 하며 연속 48번 실패하면 멈춘다.
  `PERMANENT`와 기록 한도 위반은 바로 멈춘다. 멈춘 행은 운영자가 다시 걸 수 있다. 성공한 전송 한 번은 연속 실패 수를 0으로 되돌린다. (NFR-01, NFR-10)
- R5. 결과를 모르는 Run 생성은 **생성 의도를 먼저 지속한 뒤** 보낸다. 의도가 남아 있는 동안(응답 미수신·5xx·생성 직후 프로세스 종료)은 검색만 하고 다시 만들지 않는다.
  검색에 끝내 안 보이면 정착 시간(600초)이 지난 뒤에만 다시 만들며, 생성 시도는 분석당 최대 3번이다. 같은 키 Run이 여럿이면 가장 이른 Run을 쓰고 중복 수를 남긴다. (FR-15)
- R6. 종료 기록은 `split_batch` → `log_batch`(묶음마다) → artifact 단계(후속 Y1 자리) → `update_run` → `set_tag tracksync.finalized=true` → outbox 완료 순서로 보낸다.
  `split_batch`는 `log_batch` 바로 앞에서만 부르고 outbox에는 나누기 전 기록만 저장한다. 중간 실패는 다음 시도에서 종료 사건 처음부터 다시 하며, 모두 멱등이다. (FR-15)
- R7. 기록기(recorder)는 앱이 부를 유일한 입구다. 네트워크를 부르지 않고, 어떤 오류도 호출자에게 던지지 않으며(`False`를 돌려주고 경고 로그), SQLite 잠금 대기는 2초 이하다.
  추적 설정이 꺼져 있으면 기록기를 만들지 않고 outbox 파일도 만들지 않는다. (NFR-01)
- R8. outbox·로그·오류 기록에 분석 id·생성 시각 원문·salt·URL·이메일·영상 제목·채널명·메모·토큰을 남기지 않는다. 키 이름이 금지 토큰이거나 값에 `://`·이메일 형태가 있으면 넣기 전에 거절한다.
  `last_error`는 094 오류 문구(원문·본문 없음)나 예외 클래스 이름뿐이며 200자 이하다. (NFR-04)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 임시 디렉터리의 outbox 파일, When 엔진을 만들고 스키마를 두 번 준비하면, Then `journal_mode=wal`·`synchronous=2`·`foreign_keys=1`·`user_version=1`이고 테이블 2개가 한 번만 생긴다. `:memory:`·없는 디렉터리·다른 `user_version`은 `OutboxError` | R1 | integration |
| AC-2 | Given 등록된 분석, When 같은 등록·같은 진행·같은 종료를 다시 넣으면, Then `DUPLICATE`이고 행·사건 수가 그대로다. 진행 3→5→4 순서면 4는 `STALE`, 종료 뒤 진행은 `AFTER_TERMINAL`, 다른 결과의 두 번째 종료는 `CONFLICT`이며 첫 종료가 남는다. 종료는 안 보낸 진행을 `superseded`로 바꾼다 | R2 | integration |
| AC-3 | Given 금지 토큰 키(`source_url`·`user.email`·`note`)나 값에 `https://`·`a@b.co`, 예약 태그(`tracksync.outcome` 등), 잘못된 키 형식, When 넣으면, Then 아무것도 쓰지 않고 `OutboxPayloadError`이며 메시지에 값 원문이 없다 | R8 | integration |
| AC-4 | Given 같은 outbox 파일을 연 엔진 2개와 스레드 2개, When 같은 시각에 `claim_next`를 부르면, Then 정확히 하나만 행을 얻는다. 리스가 만료되기 전에는 다른 소유자가 못 얻고, 만료 뒤에는 얻는다 | R3 | integration |
| AC-5 | Given 리스를 다른 소유자에게 빼앗긴 claim, When `set_run_id`·`mark_event_sent`·`finalize`·`record_failure`·`renew`를 부르면, Then `LeaseLostError`이고 행은 바뀌지 않는다. 이미 정해진 Run ID는 다른 값으로 바뀌지 않는다 | R2, R3 | integration |
| AC-6 | Given 연속 실패, When `TRANSIENT`를 기록하면, Then 다음 시도가 30·60·120…3600초(상한)로 늘고 48번째에 `stopped(attempts_exhausted)`다. `PERMANENT`는 첫 번에 `stopped(permanent)`, `requeue`는 멈춘 행만 되살리고 실패 수를 0으로 한다. 성공 패스는 실패 수를 0으로 한다 | R4 | integration |
| AC-7 | Given 가짜 MLflow에 같은 키 Run이 0·1·2개, When 전송자가 Run을 정하면, Then 0개면 생성 의도를 먼저 커밋한 뒤 생성 1번, 1개면 생성 0번, 2개면 이른 Run과 `duplicate_count=1`을 저장한다 | R2, R5 | integration |
| AC-8 | Given 생성이 응답 시간 초과·503(서버에는 생성됨)이거나 생성 의도를 남긴 채 프로세스가 끝남, When 다음 시도를 하면, Then 생성을 다시 보내지 않고 검색으로 그 Run을 쓴다. 검색에 없으면 600초 안에서는 검색만 하고, 그 뒤에만 다시 만들며 4번째 생성은 하지 않고 `stopped(create_unconfirmed_limit)`다 | R5 | integration |
| AC-9 | Given 등록된 분석, When 진행 1을 넣고 한 패스(`DELIVERED`) → 진행 2를 넣고 한 패스(`DELIVERED`) → 종료를 넣고 한 패스(`FINALIZED`)를 차례로 하면(각 사건을 다음 사건을 넣기 **전에** 보낸다), Then 전체 요청이 `get-by-name` → `search` → `create` → `log-batch`(진행 1) → `log-batch`(진행 2) → `log-batch`(종료 묶음, `split_batch` 결과 순) → artifact 훅 → `runs/update` → `runs/set-tag finalized` 순서이고, 상태는 `done`/`partial`→`FINISHED`·`failed`→`FAILED`, 지표 timestamp는 종료 시각, 행은 `finalized`다. 보내기 전에 쌓인 진행은 마지막 것만, 종료가 들어오면 안 보낸 진행은 보내지 않는다(`superseded`). 묶음 한도 위반은 `stopped(payload_invalid)` | R2, R6 | integration |
| AC-10 | Given 진행 1을 보낸 뒤 넣은 종료가 두 번째 종료 묶음·artifact 훅·`update_run`·`set_tag` 중 한 곳에서 처음 한 번 실패, When 시계를 백오프(30초) 뒤로 옮겨 다시 보내면, Then 종료 사건을 처음부터 다시 보내 `FINALIZED`이고 Run은 하나·생성 1번·진행 `log-batch` 1번이다. 실패 지점보다 **앞 단계는 두 번 성공**(같은 값의 멱등 재전송)하고 실패 지점은 실패 1번 + 성공 1번, 뒤 단계는 성공 1번이다(그래서 `set_tag` 실패면 `update` 성공 2번, 완료 태그 성공 1번). 논리 최종 상태(Run 상태·end_time·파라미터·태그, 지표의 서로 다른 (키·값·timestamp·step) 집합)는 실패 없는 전송과 같다 | R4, R6 | integration |
| AC-11 | Given 추적 설정 `None`, When 기록기를 열면, Then `None`이고 outbox 파일이 생기지 않는다. Given 다른 연결이 쓰기 잠금을 쥐고 있거나 outbox가 망가짐, When 기록기의 세 메서드를 부르면, Then 예외 없이 `False`를 돌려주고 잠금 대기 상한 안에 끝나며 네트워크 요청은 0이다 | R7 | integration |
| AC-12 | Given 분석 id `987654321`·생성 시각·salt로 시작·진행·종료를 기록하고 전송 실패까지 남김, When outbox 파일의 모든 행과 로그를 읽으면, Then id·시각 원문·salt·URI가 없고 분석 키와 `last_error` 고정 문구만 있다 | R8 | integration |
| AC-13 | Given MLflow가 내려간 동안 종료가 기록됨, When 새 outbox·전송자 인스턴스(재시작)로 시계를 백오프 뒤로 옮겨 `drain`하면, Then Run 하나·`FINISHED` 하나로 끝난다. 죽은 소유자의 리스는 만료 전에는 건너뛰고 만료 뒤 이어받는다. 전송자 2개가 동시에 `drain`해도 생성은 1번이다 | R1, R3, R5 | integration |

## 계약

[contract.md](contract.md). 1~7절은 **확정**이며 T1~T8의 기준이다. 8절(후속 인터페이스)·9절(연결 규칙)은 후속 연동용이며 완료 조건이 아니다.

## 데이터 변경

앱 DB 변경 없음. 추적 모듈 전용 outbox SQLite 파일(테이블 `tracking_outbox_runs`, `tracking_outbox_events`)을 새로 정의한다(contract.md 2절).
파일 위치와 백업은 후속 Z1-Lifecycle·089 X7-Deploy에서 정한다. `docs/erd.md`는 앱 DB 문서이므로 바꾸지 않는다(outbox는 앱 DB가 아님).

## 범위 밖

- `pipeline.py`·`orchestrator.py`·`resume.py`·`api/main.py`·`db/models.py` 편집, 앱 DB 스키마·마이그레이션, 종료 커밋과의 원자성 — 총괄 배정 후속(Z2-Pipeline·Z3-AppDB).
- 전송 스레드 기동·종료, outbox 파일 경로 환경변수(089-T1 `config.py`를 다시 열지 않음) — Z1-Lifecycle.
- 파라미터·지표·태그 내용과 허용 목록(089 X3, 094 Y5), artifact 생성·업로드(094 Y1). 099는 받은 기록을 그대로 저장·전송한다.
- 소급 등록 CLI(089 X5) — 094 `resolve_run`을 쓰며 outbox를 거치지 않을 수 있다.
- 실제 MLflow·Dev 서버, 포트, 설치, 무거운 부하 시험, 실제 Dev 데이터.

## 결정 기록

- 2026-12-23 총괄 배정: 099 번호, A 범위 로컬 지속 outbox·재시도·복구(089 X4 일부, 094 Y2·Y3). `pipeline.py`·DB 연결은 총괄이 따로 배정한다. 094 최종 spec-verify는 대기 상태로 둔다.
- 2026-12-23 설계: 지속 상태를 앱 DB 새 테이블(089 RESEARCH 3 추천) 대신 **추적 전용 SQLite 파일**에 둔다. 앱 DB 스키마·`models.py`를 이번에 바꾸지 않기 위해서다.
  대가는 종료 커밋과 outbox 쓰기 사이의 비원자성이며, 후속 Z2가 "종료 커밋 뒤 기록 + 시작 시 재조정(멱등 종료 재기록)"으로 메운다(contract 9절). outbox 함수는 테이블 정의를
  자체 `MetaData`에 두어, 나중에 총괄이 앱 DB 안으로 옮기기로 정해도 같은 코드가 동작하게 한다.
- 2026-12-23 설계: 089 초안의 "재시도 횟수 제한 없음"을 바꿔 연속 48번(약 42시간)으로 묶는다(배정의 bounded retry). 멈춘 행은 `requeue`로 되살린다.
- 2026-12-23 설계: 전송자는 094 `resolve_run` 대신 `find_runs`·`create_run`을 직접 부르고, 그 사이에 "생성 의도"를 지속한다. `resolve_run`은 한 호출 안에서만
  재생성을 막아, 생성 요청 직후 프로세스가 죽는 창을 덮지 못하기 때문이다. `resolve_run`은 소급 CLI가 계속 쓴다.
- 2026-12-23 설계: 진행 사건은 `progress.chunks_done` 하나만 정의한다. 다른 진행 지표는 Y5가 정한다.
- 2026-12-23 T1 검토: outbox 엔진·스키마(`9f23b0c`)가 계약 2절과 같다. 카운터 기본값 `'0'`(텍스트 리터럴, INTEGER 친화성으로 0)과 1 ms 미만 timeout의 `busy_timeout=0` 내림은 수용한다. 최종 spec-verify는 T8 뒤로 대기한다.
- 2026-12-23 T2 검토: 사건 넣기·검증(`994a3b3`)이 계약 3절과 같다(멱등·순서·종료 충돌·superseded·백오프 보존·쓰기 전 거절). 시각 검사가 `run_name` 검사보다 앞서는 순서는 계약이 정하지 않아 수용한다. 최종 spec-verify는 T8 뒤로 대기한다.
- 2026-12-23 T3 검토: 리스·펜싱(`7117860`)이 계약 4절과 같다(`BEGIN IMMEDIATE` 단일 소유, 만료 경계 `>= now`/`< now`, 결정적 순서, 7개 쓰기 펜스·롤백, `finalize`·`release` 의미). 계약 1절 import 문장을 `FailureKind`·`MlflowRun`으로 정정했다. `finalize`가 종료 순번인지 따로 확인하지 않는 점은 수용한다. 최종 spec-verify는 T8 뒤로 대기한다.
- 2026-12-23 T4 검토: 실패·백오프·멈춤(`1556de0`)이 계약 5절과 같다(30초부터 두 배·3600초 상한, 48번째 `attempts_exhausted`, `PERMANENT` 즉시 멈춤, `UNKNOWN_OUTCOME` 같은 백오프, `stop`의 `attempts` 유지, `stopped` 전용 `requeue`, 자르기 전 검사하는 `last_error` 정리, 펜스·리스 해제). 문서 정정 없음. T5를 시작해도 된다. 최종 spec-verify는 T8 뒤로 대기한다.
- 2026-12-23 T5 검토: 식별·생성 정착(`d661ea6`)이 계약 6절 식별·생성 절차·예외 처리 표와 같다(생성 전 의도 커밋, 검색 우선 `runs[0]`·`duplicate_count`, 600초 안 검색만, 3회 뒤 `create_unconfirmed_limit`, `TRANSIENT`만 의도 해제, 만료 리스 펜스). `run_once` 바깥의 넓은 `except`는 수용한다. 문서 정정 없음. T6을 시작해도 된다. 최종 spec-verify는 T8 뒤로 대기한다.
- 2026-12-23 T6 설계 정정(`3b157a0` 기준, 제품 코드 변경 없음): ① T2 `_append`(`outbox.py` 330~335)는 새 진행·종료가 들어올 때마다 `pending` 진행을 모두 `superseded`로 바꾸므로,
  "진행 2건 + 종료를 미리 넣고 한 패스"는 진행을 하나도 보내지 못한다. AC-9를 공개 API로 닿는 순서(사건마다 넣고 → 한 패스)로 고치고, 대체(coalescing)는 따로 단언한다.
  ② 종료 재전송은 실패 지점 앞 단계를 다시 성공시키므로 `set_tag` 실패 때 `update_run`은 두 번 성공한다. AC-10의 "상태 갱신·완료 태그 한 번씩"을 실패 지점별 횟수와
  논리 최종 상태로 나눴다(계약 6절 "재전송 횟수" 표). 테스트 이름·커버리지·수정 파일 범위는 그대로다.
- 2026-12-23 T6 검토: 전달·종료 재전송(`7f6d40d`)이 `88e9e7a`로 고친 AC-9·AC-10과 계약 6절 "전달"·"보낼 사건의 모양"·"재전송 횟수" 표와 같다(사건마다 넣고 → 한 패스, 대체된 진행 미전송, 종료 묶음 → 훅 → `update` → `set-tag` → `finalize`, HTTP·훅 직전마다 `renew`, `split_batch`는 `log_batch` 바로 앞에서만). `finalize`에 종료 전 `claim` 객체를 넘기지만 펜스가 DB의 소유자·리스 만료로 판정하므로 수용한다. 문서 정정 없음. T7을 시작해도 된다. 최종 spec-verify는 T8 뒤로 대기한다.
- 2026-12-23 T7 검토: 기록기(`ce1044d`)가 AC-11·AC-12와 계약 7절과 같다(추적 꺼짐 = 기록기 없음·파일 없음, 세 메서드 예외 없이 `False`·클래스 이름만 경고, 잠금 대기는 엔진 busy timeout 안, 정수 ms 변환, `httpx`·`rest`·`sender` import 없음, DB·로그에 id·시각·salt·URI 없음). 손상 파일을 따로 만들지 않은 점과 `open_recorder` 실패 때 엔진 미정리는 수용한다. 문서 정정 없음. T8을 시작해도 된다. 최종 spec-verify는 T8 뒤로 대기한다.
- 2026-12-23 T8 검토: 재시작·동시 전송(`202f755`)이 AC-13과 계약 6절 `drain`과 같다(재시작 = 같은 파일의 새 엔진·outbox·새 소유자 전송자, 백오프 뒤 Run 1개·`FINISHED`·완료 태그 1번, 죽은 소유자 리스는 만료 전 건너뛰고 `+120001ms` 뒤 이어받음, `limit` 검증·상한, 엔진 2개 동시 `run_once`에서 생성 1번). 음수 `limit` 미단언은 수용한다. 문서 정정 없음. T1~T8이 모두 끝나 최종 spec-verify를 시작해도 된다.
- 2026-12-23 최종 spec-verify: 고정 게이트(백엔드 1~7) 통과, AC-1~13 모두 실행된 테스트로 통과, 계약 1~7절 이름 대조 일치. 이 범위(로컬 독립 outbox)로 `Done`. 앱 연결·실제 서비스 검증은 Z1~Z6 후속이다.

## 미결 사항

없음. 아래 후속 연동은 이 스펙의 완료 조건이 아니다.

## 후속 연동 (이 스펙 밖, 별도 검토)

| ID | 내용 | 연동 상대 / 관문 | 출처 |
|---|---|---|---|
| Z1-Lifecycle | outbox 경로 설정, `open_recorder`, 전송 스레드(`OutboxSender.drain` 주기 호출) 기동·종료, httpx 클라이언트 수명 | A, `api/main.py` 총괄 배정 | contract.md 8절 |
| Z2-Pipeline | `pipeline.py`·`resume.py`에서 기록기 호출 지점, 시작 시 종료 재조정 | 총괄 배정(공용 `pipeline.py`) | contract.md 9절 |
| Z3-AppDB | outbox를 앱 DB로 옮겨 종료 커밋과 같은 트랜잭션에 넣을지 | 총괄·사용자, 스키마·마이그레이션 관문 | contract.md 9절, 089 Q2 |
| Z4-Payload | `RunOpening.tags`·`RunRecord` 내용과 허용 목록 | A↔D/E, 094 Y5 | 089 contract 3·6·9절 |
| Z5-Artifact | `ArtifactUpload` 구현 | A, 094 Y1 관문 | 094 contract 7절 |
| Z6-Ops | 멈춘 행 확인·`requeue` CLI, outbox 백업, Dev 장애 검증(089 AC-17) | 총괄 배포 조율 | 089 X5·X7 |

## 검증 기록

- 날짜: 2026-12-23. 범위: `353fd7c..9a27c49`(T1 `9f23b0c` ~ T8 `202f755`, 각 검토 기록 포함). 검증은 이 범위의 제품 코드를 바꾸지 않았다.
- 실행 환경: `PYTHONUTF8=1 uv run --no-sync`, 설치·`uv sync`·`.env`·외부 접속·실제 MLflow·모델·Dev 없음. 백엔드만 바뀌어 프론트엔드 파이프라인은 돌리지 않았다(이 스펙에 프론트 변경 없음).
- 백엔드 고정 순서(test-pipeline):
  1. `ruff check .` — All checks passed!
  2. `ruff format --check .` — 712 files already formatted
  3. `mypy` — Success: no issues found in 99 source files
  4. `pytest -m unit --no-cov` — 1019 passed, 400 deselected
  5. `pytest -m integration --no-cov -v` — 399 passed, 1020 deselected
  6. `pytest -q`(기본, 커버리지 게이트) — 1411 passed, 8 deselected, TOTAL 5213문·1062분기 Miss 0·BrPart 0, `Required test coverage of 100% reached. Total coverage: 100.00%`
  7. `pytest -m e2e --no-cov -v`(격리: `SETLISTER_DATABASE_URL=sqlite:///data/e2e.db`, `SETLISTER_DATA_ROOT=data/e2e-sources`, 임시 JWT 비밀값) — 7 passed, 1 skipped.
     건너뜀 1개는 `test_e2e_panns.py::test_panns_classifier_runs_on_the_real_checkpoint`(로컬에 PANNs 체크포인트 없음, 모델을 받지 않았다). 099와 무관한 테스트지만 실행되지 않았음을 그대로 남긴다.
     사전 점검: 3000·8000·8099에 LISTEN 없음, 저장된 `data/e2e.db`를 읽기 전용(`mode=ro`)으로 열어 `sources`·`chunks`에 행이 없음(미완료 행 없음)을 확인했다. 정리 확인: 뒤에도 세 포트 LISTEN 없음, `data/e2e.db` 크기·수정 시각 그대로, `data/e2e-sources` 생성 안 됨, `git status` 깨끗함.
- 추적 모듈 파일별 커버리지(`coverage report -m --include=src/setlister/tracking/*`):

  | 파일 | Stmts | Miss | Branch | BrPart | Cover |
  |---|---|---|---|---|---|
  | tracking/__init__.py | 0 | 0 | 0 | 0 | 100% |
  | tracking/batch.py | 72 | 0 | 22 | 0 | 100% |
  | tracking/config.py | 65 | 0 | 24 | 0 | 100% |
  | tracking/keys.py | 16 | 0 | 6 | 0 | 100% |
  | tracking/outbox.py | 338 | 0 | 74 | 0 | 100% |
  | tracking/recorder.py | 55 | 0 | 2 | 0 | 100% |
  | tracking/rest.py | 175 | 0 | 38 | 0 | 100% |
  | tracking/sender.py | 135 | 0 | 34 | 0 | 100% |

- 수용 기준(5단계 `-v` 출력에서 이름으로 확인, 모두 PASSED):

  | AC | 테스트 | 결과 |
  |---|---|---|
  | AC-1 | `test_tracking_outbox.py::test_outbox_engine_uses_durable_serialized_sqlite`, `::test_outbox_engine_rejects_unsafe_locations_and_versions`(5) | 통과 |
  | AC-2 | `test_tracking_outbox.py::test_events_are_idempotent_ordered_and_terminal_wins` | 통과 |
  | AC-3 | `test_tracking_outbox.py::test_private_or_reserved_payload_is_rejected_before_writing`(23) | 통과 |
  | AC-4 | `test_tracking_outbox.py::test_only_one_owner_claims_a_due_row` | 통과 |
  | AC-5 | `test_tracking_outbox.py::test_writes_without_the_lease_are_fenced`(7) | 통과 |
  | AC-6 | `test_tracking_outbox.py::test_failures_back_off_until_bounded_stop`, `::test_stopped_rows_can_be_requeued_and_errors_are_sanitized` | 통과 |
  | AC-7 | `test_tracking_sender.py::test_run_identity_is_found_or_created_once`(4) | 통과 |
  | AC-8 | `test_tracking_sender.py::test_unconfirmed_creation_is_settled_by_search_before_recreating`(14) | 통과 |
  | AC-9 | `test_tracking_sender.py::test_events_are_delivered_in_order_and_finalized`(6) | 통과 |
  | AC-10 | `test_tracking_sender.py::test_interrupted_terminal_delivery_is_replayed_idempotently`(4) | 통과 |
  | AC-11 | `test_tracking_recorder.py::test_recorder_is_absent_when_disabled_and_never_raises` | 통과 |
  | AC-12 | `test_tracking_recorder.py::test_recorder_keeps_only_anonymous_values` | 통과 |
  | AC-13 | `test_tracking_sender.py::test_drain_recovers_after_restart_with_a_single_run`, `::test_concurrent_senders_create_one_run` | 통과 |

- 계약 대조: contract.md 1~7절 코드 블록의 공개 이름 67개(클래스·함수·상수·메서드)가 `outbox`·`sender`·`recorder`에 모두 있다. 시그니처·문구·순서는 T1~T8 검토 기록(결정 기록)에서 절별로 대조했고 이번에 바뀐 코드는 없다.
  범위 diff는 스펙 문서 3개·새 모듈 3개·새 테스트 3개뿐이며 `keys`·`rest`·`batch`·`config`, 앱 DB·`db/models.py`·`pipeline.py`·`api/` 변경이 없다. 앱 어디에서도 `tracking.outbox`·`sender`·`recorder`를 import하지 않는다(완료 조건 "앱에서 부르지 않음" 그대로).
  CONTRIBUTING 3.1: 6개 파일에 `Any`·`# type: ignore`·맨 컬렉션 주석·`cast(`·`setlister.api` import 없음. API·화면·ERD 변경 없음(outbox는 앱 DB 밖).
- 화면 확인: UI 도메인 없음(해당 없음).
- 남는 한계(이 스펙 밖, 그대로 유지): 실제 프로세스 2개·실제 MLflow·Dev 서버로는 확인하지 않았다(스레드·엔진 2개와 `httpx.MockTransport` 흉내). 앱 연결·전송 스레드 수명·outbox 경로·앱 DB와의 원자성·artifact·기록 내용·운영 CLI는 "후속 연동" Z1~Z6로 남는다.
  각 태스크 검토의 "남는 위험(수용)" 항목은 그대로 유효하다. `specs/README.md` 현황 갱신은 이번 배정 범위(099 spec·tasks만 커밋) 밖이라 총괄에 남긴다.
