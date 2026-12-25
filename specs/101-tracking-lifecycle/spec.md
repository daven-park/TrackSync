---
id: "101"
title: MLflow 추적 수명주기 (outbox 경로·기록기·백그라운드 전송·앱 lifespan 연결)
status: Done
milestone: Post-MVP
domains: [ING]
prd: [FR-15, NFR-01, NFR-04, NFR-10]   # 운영 관측 FR 추가는 089 X8-Doc
depends_on: ["089", "094", "099"]
---

# 101 MLflow 추적 수명주기 (Z1-Lifecycle)

> 작성 기준: A 워크트리 `feature/mlflow-service-tracking`, HEAD `cc12e79`(099 T1~T8 구현·최종 spec-verify `Done`).
> 099 spec.md "후속 연동" **Z1-Lifecycle**과 099 contract 8절(후속 인터페이스)·9절(연결 규칙), 089 contract 2절("설정 오류는 경고 후 추적 끔")·11절(소유권),
> 094 contract의 `build_http_client`·`MlflowRestClient`, 지시서 A절("비동기 전송·재시작 복구·연동 비활성화·MLflow 장애가 분석이나 오디오 삭제를 막지 않음")을 따른다.
> 총괄 배정: A가 `src/setlister/api/main.py`의 **추적 수명주기 연결**을 단독 소유한다. 문서 작성 단계에서 제품 소스·테스트·DB·`specs/README.md`·공용 문서는 바꾸지 않았다.

## 배경

099로 추적 전용 outbox, 리스·재시도 전송자(`OutboxSender`), 예외 없는 기록기(`OutboxRecorder`)가 생겼지만 **앱 어디에서도 만들거나 돌리지 않는다**.
없는 것은 다음 다섯 가지다.

1. outbox 파일을 **어디에** 둘지(오디오 삭제 `remove_source_dir`가 지우는 `DATA_ROOT/<id>` 밖, 앱 DB와 별개, Dev 영속 볼륨 안).
2. 기록기와 전송자가 **같은 엔진 하나**를 나눠 쓰고, 그 엔진·HTTP 클라이언트를 **누가 닫는지**.
3. 전송자를 **주기적으로, 한 번에 정해진 만큼만** 돌리는 백그라운드 스레드.
4. 앱 종료 때 진행 중인 HTTP 호출과 **경합 없이** 멈추고 자원을 놓는 방법.
5. FastAPI `lifespan`에 넣되, 추적이 꺼져 있거나 고장 나도 **앱 시작·분석·오디오 삭제가 지금과 똑같은 것**.

이 스펙은 위 다섯 가지를 `src/setlister/tracking/lifecycle.py`(새 모듈)와 `api/main.py` lifespan 몇 줄로 닫는다.
**파이프라인은 여전히 기록기를 부르지 않는다**(Z2). 그래서 이 스펙만 배포돼도 outbox에는 새 행이 생기지 않으며, 전송 스레드는 빈 outbox를 10초마다 한 번 조회할 뿐이다.

## 범위와 완료 조건

T1~T5로 끝난다. 새 모듈 `src/setlister/tracking/lifecycle.py`와 새 테스트 2개(`tests/test_tracking_lifecycle.py`, `tests/test_tracking_lifespan.py`),
`src/setlister/api/main.py` lifespan, `tests/conftest.py` 자동 픽스처 한 개만 바꾼다. 임시 디렉터리의 실제 SQLite 파일, `httpx.MockTransport` 가짜 MLflow,
`TestClient`만으로 RED → GREEN → VERIFY(라인·브랜치 100%)를 통과하는 것이 완료 조건이다.
`pipeline.py`·`resume.py`·`orchestrator.py`·`db/models.py`·앱 DB 스키마·099/094/089 모듈(`outbox.py`·`sender.py`·`recorder.py`·`rest.py`·`batch.py`·`keys.py`·`config.py`)·
의존성·락파일·배포 설정·`docs/`·`specs/README.md`는 바꾸지 않는다.

## 사용자 스토리

- 운영자로서 `SETLISTER_TRACKING_URI`를 넣지 않으면 추적이 완전히 꺼져(파일·디렉터리·스레드·네트워크 없음) 지금과 똑같이 동작하길 원한다.
- 운영자로서 추적 설정이 잘못됐거나 outbox를 열 수 없어도 앱은 뜨고, 경고 한 줄로 이유를 알길 원한다(비밀·경로·URI 원문 없이).
- 운영자로서 MLflow가 느리거나 죽어 있어도 앱 시작·`/health`·종료가 막히지 않길 원한다.
- 운영자로서 오디오 정리가 추적 기록(outbox)을 지우지 않고, Dev 컨테이너를 다시 만들어도 outbox가 영속 볼륨에 남길 원한다.
- 운영자로서 백엔드 프로세스가 둘 이상 같은 outbox를 열어도 분석 하나의 Run은 하나이길 원한다.

## 요구사항

- R1. 추적 꺼짐이 기본이다. `load_tracking_config`가 `None`이면 수명주기는 `None`을 돌려주고 파일·디렉터리·엔진·HTTP 클라이언트·스레드를 만들지 않는다.
  설정 오류(`TrackingConfigError`)는 그 고정 문구만 경고하고 추적을 끈다. 앱 시작을 막지 않는다. (NFR-01, 089 contract 2절)
- R2. outbox 경로는 `SETLISTER_TRACKING_OUTBOX_PATH`(절대 경로)이고, 없으면 `<DATA_ROOT 절대 경로의 부모>/tracking/outbox.db`다. 어느 쪽이든 `DATA_ROOT` **안**이면 거절해 추적을 끈다
  (오디오 삭제와 격리). 기본 경로일 때만 `tracking` 디렉터리 한 단계를 만든다. 경로 원문은 어떤 메시지·로그에도 넣지 않는다. (NFR-04, NFR-10)
- R3. 켜진 수명주기는 프로세스당 **outbox 엔진 1개·HTTP 클라이언트 1개·전송 스레드 1개**를 소유한다. 기록기와 전송자는 같은 엔진(같은 `TrackingOutbox`)을 쓴다.
  여는 도중 어느 단계가 실패하면 그때까지 만든 자원을 모두 놓고 `None`을 돌려준다. 예외를 호출자에게 던지지 않는다. (NFR-01)
- R4. 전송 스레드는 데몬 스레드 1개이며, 한 주기에 `run_once`를 최대 20번(`IDLE`이면 바로 끝) 부르고 10초 쉰다. 주기 사이·패스 사이에 멈춤 신호를 확인한다.
  한 패스가 예외를 내도 스레드는 죽지 않는다(클래스 이름만 경고). 프로세스가 여럿이면 각자 스레드를 돌리고 099 리스가 한 행 한 전송자를 보장한다. (NFR-01, FR-15)
- R5. 종료는 멈춤 신호 → 정해진 시간(기본 10초)까지 스레드 합류 → 합류했을 때만 HTTP 클라이언트 `close()`·엔진 `dispose()` 순서다.
  합류하지 못하면(진행 중 HTTP) 자원을 닫지 않고 경고한 뒤 `False`를 돌려준다. 다시 부르면 다시 시도한다. 두 번 닫아도 안전하다. 닫힌 뒤 기록기는 예외 없이 `bool`을 돌려준다. (NFR-01)
- R6. 앱 lifespan은 `jwt_secret()` → `create_all` → 수명주기 열기(`app.state.tracking`) → `recover_on_startup` → `recover_monitors_on_startup` → 전송 시작 → `yield` → 종료 순서다.
  열기 뒤 어느 단계가 실패해도 `finally`에서 닫는다. 수명주기는 `setlister.ingest`·`setlister.db`·`setlister.api`를 import하지 않고 `DATA_ROOT`를 인자로 받는다.
  `setlister.ingest`·`setlister.db`는 이 스펙에서도 `setlister.tracking`을 import하지 않는다. (NFR-01, CONTRIBUTING 3.1)
- R7. 추적이 켜져 있고 MLflow가 응답하지 않아도 앱 시작과 `/health`는 네트워크를 기다리지 않고, 종료는 합류 상한 안에 끝난다. 이 스펙은 기록기를 파이프라인에 연결하지 않으며
  artifact 업로더는 `None`이다. Z5 결정 전에는 Z2가 종료 기록을 켜지 않는다(계약 7절 관문). (FR-15, NFR-01)
- R8. 기존 테스트는 개발자 환경변수와 무관하게 추적 꺼짐으로 돈다(`tests/conftest.py` 자동 픽스처가 `SETLISTER_TRACKING_URI`·`SETLISTER_TRACKING_OUTBOX_PATH`를 지운다). (NFR-10)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `DATA_ROOT=tmp/data/sources`, When `resolve_outbox_path`를 경로 변수 없이 부르면, Then `tmp/data/tracking/outbox.db`(절대)이고 `tracking` 디렉터리가 생긴다. 경로 변수가 절대 경로면 그대로(디렉터리를 만들지 않음), 상대 경로·`DATA_ROOT` 안(기본값 포함, 예: `DATA_ROOT`가 `/`, 기본 `tracking`·`outbox.db`가 링크로 `DATA_ROOT` 안을 가리킴 — 판정은 `resolve()` 기준)·기본 디렉터리를 못 만듦이면 `TrackingLifecycleError`이고 고정 문구에 경로 원문이 없다. `DATA_ROOT/1`을 지워도 outbox 파일은 남는다 | R2 | integration |
| AC-2 | Given 환경에 URI가 없음, When `open_tracking_runtime`을 부르면, Then `None`이고 `tracking` 디렉터리·outbox 파일·스레드가 없으며 `make_outbox_engine`·`build_http_client`를 부르지 않는다. Given 잘못된 URI·짧은 salt, Then `None`이고 경고가 `TrackingConfigError` 고정 문구뿐이며 URI·salt 원문이 로그에 없다 | R1 | integration |
| AC-3 | Given 켜진 설정, When `open_tracking_runtime`을 부르면, Then 엔진은 1번만 만들어지고(기록기·전송자 공유) `runtime.recorder.analysis_finished(...)`가 `True`이며 그 행이 outbox 파일에 `pending`으로 남는다(스레드는 아직 없음). 시작 전 `close()`는 `True`이고 클라이언트 `close`·엔진 `dispose`가 1번씩이다. Given 경로 거절·스키마 준비 실패(손상 파일)·HTTP 클라이언트 생성 실패, Then `None`이고 그때까지 만든 엔진은 `dispose` 1번, 클라이언트는 `close` 1번이며 예외가 밖으로 나오지 않는다. 경고에는 클래스 이름·고정 문구만 있다 | R2, R3 | integration |
| AC-4 | Given 종료 사건 25건이 쌓인 outbox와 주기 60초, When `start()` 뒤 첫 주기가 끝나면, Then 정확히 20건만 `FINALIZED`이고 5건은 그대로다. `close()`는 주기 대기 중인 스레드를 즉시 깨워 1초 안에 `True`를 돌려주고 스레드가 살아 있지 않다. 한 패스가 예외를 내도 다음 패스가 돈다(경고는 클래스 이름만) | R4, R5 | integration |
| AC-5 | Given 같은 outbox 파일을 연 수명주기 2개(프로세스 2개 흉내, 각자 엔진·클라이언트·스레드)와 종료 1건, When 둘 다 `start()`하면, Then MLflow `runs/create`는 1번, 완료 태그는 1번이고 행은 `finalized`다 | R3, R4 | integration |
| AC-6 | Given `runs/search` 요청에서 막혀 있는 가짜 MLflow, When `close(join_seconds=0.2)`를 부르면, Then `False`이고 HTTP 클라이언트·엔진을 닫지 않았으며(막힌 요청이 풀린 뒤 같은 패스가 그 클라이언트로 계속 진행), 막힘을 푼 뒤 다시 `close()`하면 `True`·자원 해제 1번씩이다. 세 번째 `close()`는 `True`이고 해제를 반복하지 않는다. 닫힌 뒤 `start()`는 `RuntimeError`, 기록기 호출은 예외 없이 `bool`이다 | R5 | integration |
| AC-7 | Given 추적 꺼짐(픽스처가 변수를 지움), When `TestClient(app)`로 앱을 시작·종료하면, Then `app.state.tracking is None`이고 `tracking` 디렉터리·추적 스레드가 없으며 기존 시작 순서(`recover_on_startup`·`recover_monitors_on_startup` 각 1번)가 그대로다 | R1, R6, R8 | integration |
| AC-8 | Given 켜진 설정과 모든 요청에서 막히는 가짜 MLflow, When 앱을 시작해 `/health`를 부르고 종료하면, Then 시작·`/health`는 200으로 바로 끝나고 복구 함수는 각 1번, 수명주기는 열기→복구→`start` 순서이며 종료는 합류 상한 안에 끝난다. Given 열기 뒤 `recover_on_startup`이 예외를 냄, Then 앱 시작은 그 예외로 실패하고 수명주기는 시작되지 않은 채 닫혀(`closed`) 스레드가 없다 | R5, R6, R7 | integration |
| AC-9 | Given 저장소 소스, When `ast`로 import를 읽으면, Then `tracking/lifecycle.py`는 `setlister.api`·`setlister.ingest`·`setlister.db`를 import하지 않고, `setlister/ingest`·`setlister/db`의 어떤 모듈도 `setlister.tracking`을 import하지 않는다 | R6, R7 | integration |

## 계약

[contract.md](contract.md). 1~6절은 **확정**이며 T1~T5의 기준이다. 7절(후속 관문)은 완료 조건이 아니다.

## 데이터 변경

앱 DB 변경 없음. outbox 파일 위치만 정한다: `SETLISTER_TRACKING_OUTBOX_PATH` 또는 `<DATA_ROOT 부모>/tracking/outbox.db`.
Dev(`deploy/compose.yaml`의 `SETLISTER_DATA_ROOT=/srv/tracksync/sources`)에서는 `/srv/tracksync/tracking/outbox.db`가 되어 기존 영속 볼륨 `/srv/tracksync` 안, 오디오 디렉터리 밖이다.
배포 설정·`deploy/README.md`는 바꾸지 않는다(백업·운영 절차는 Z6·089 X7).

## 범위 밖

- 파이프라인·복구에서 기록기 호출, 시작 시 종료 재조정(Z2), `RunOpening.tags`·`RunRecord` 내용(Z4), artifact 업로더(Z5), 앱 DB 이전(Z3), 멈춘 행 CLI·백업·Dev 장애 검증(Z6).
- 099·094·089 모듈 수정, 의존성·락파일, `deploy/`, `docs/`, `specs/README.md`.
- 실제 MLflow·Dev 서버·실제 프로세스 2개·포트·설치·무거운 부하 시험·실제 `data/`.

## 결정 기록

- 2026-12-23 총괄 배정: 101 번호, A가 `src/setlister/api/main.py` 추적 수명주기 연결 단독 소유, 기준 `cc12e79`. 설계 문서 3개만 로컬 커밋한다.
- 2026-12-23 T1 설계 검토: 기본 경로도 `mkdir` 뒤 `resolve()`로 오디오 루트 포함을 판정하고 링크를 푼 경로를 돌려준다. 이미 있던 `tracking` 디렉터리나 `outbox.db`가 심볼릭 링크·junction으로 `DATA_ROOT` 안을 가리키면 outbox가 `remove_source_dir` 삭제 대상에 들어가기 때문이다. 회귀 테스트는 `Path.resolve`를 기본 경로에만 바꿔 이식 가능하게 한다.
- 2026-12-23 설계: 경로는 **새 환경변수 + 기본값**으로 정한다. 089-T1 `config.py`를 다시 열지 않기 위해 경로 변수는 `lifecycle.py`가 읽는다(099 "config.py를 다시 열지 않음").
  기본값은 099 8절 후보 `$SETLISTER_DATA_ROOT/../tracking/outbox.db` 그대로이며 Dev 영속 볼륨 안이다. `DATA_ROOT` 안 경로는 오디오 정리와 섞이므로 거절한다.
  e2e(`data/e2e-sources`)와 로컬 개발(`data/sources`)은 기본값이 같은 `data/tracking/outbox.db`가 되지만, 두 환경 모두 추적을 켜지 않는 것이 기본이고 켜면 099 리스가 섞임을 막는다(행 키는 salt별로 다르다).
- 2026-12-23 설계: 기록기는 `open_recorder`가 아니라 **수명주기가 직접** `OutboxRecorder(TrackingOutbox(engine), salt=...)`로 만든다. `open_recorder`는 엔진을 따로 만들고 돌려주지 않아
  전송자와 엔진을 나눌 수 없고 실패 때 엔진을 놓지 않는다(099 T7 수용 위험). `recorder.py`는 바꾸지 않는다.
- 2026-12-23 설계: 전송 스레드는 `drain(limit=20)` 대신 `run_once`를 최대 20번 직접 부른다. 패스 사이에 멈춤 신호를 보기 위해서다(099 8절 "10초마다 `drain(limit=20)`"과 같은 상한·주기).
- 2026-12-23 설계: 종료 때 스레드가 합류하지 못하면 자원을 **닫지 않는다**. 진행 중 요청이 쓰는 클라이언트를 다른 스레드가 닫는 경합을 없애기 위해서다. 데몬 스레드라 프로세스가 끝나면 사라지고,
  잡고 있던 리스(120초)가 만료된 뒤 다음 프로세스가 같은 종료 사건을 처음부터 다시 보낸다(099 멱등 재전송).
- 2026-12-23 설계: 수명주기는 복구 **앞**에서 열고 전송은 복구·모니터 복구 **뒤**에 시작한다. Z2가 복구 중 종료 재조정(099 9절 4)을 기록기로 할 수 있게 하고, 시작 직후 네트워크 작업이 복구와 겹치지 않게 한다.
- 2026-12-23 설계: Dockerfile은 `--workers 1`이지만 여러 프로세스(작업자 수 증가, 롤링 재시작 겹침)도 허용한다. 각 프로세스가 자기 수명주기를 갖고 099 `BEGIN IMMEDIATE` 리스가 한 행 한 전송자를 보장한다.
  outbox는 **같은 호스트의 로컬 파일시스템**에 있어야 한다(SQLite WAL은 네트워크 파일시스템에서 잠금을 보장하지 않는다). Dev의 Docker 볼륨은 로컬이다.
- 2026-12-23 T1 검토: outbox 경로(`9fe3ab0`)가 AC-1과 `4125ee9` 계약 2절과 같다(`root = data_root.resolve()`, 변수 경로는 절대 경로 검사 뒤 `resolve()` 포함 판정·디렉터리 생성 없음, 기본 경로는 어휘 검사 → `mkdir(exist_ok=True)`(부모 없음) → `resolve()` 포함 판정, 고정 문구·`from None`, 링크를 푼 경로 반환). 두 갈래가 마지막 `resolve()` 판정을 공유하는 구조는 계약 순서와 같아 수용한다. 문서 정정 없음. T2를 시작해도 된다.
- 2026-12-23 T2 검토: 수명주기 열기(`ebb9981`)가 AC-2·AC-3과 `73f083b` 계약 3절과 같다(자원 전 인자 검사, 단계 1~5 예외 집합·경고 한 줄·클래스 이름, 만든 것만 역순 정리·정리 예외 삼킴, 엔진 1개를 기록기·전송자가 공유, 열기만으로 네트워크 없음, 시작 전 `close()` 1회 해제·재호출 무해). `__init__` 스레드 생성·`running`은 T3가 `start()`와 함께 채운다. 문서 정정 없음. T3를 시작해도 된다.
- 2026-12-23 T3 검토: 백그라운드 전송(`4f57405`)이 AC-4·AC-5와 계약 4절·5절 정상 합류 경로와 같다(`__init__`에서 데몬 스레드 `SENDER_THREAD_NAME`을 만들기만 함, `start()`는 `ident`로 한 번만 시작, 본문은 주기 → `stop.wait(interval)`로 즉시 깨어 끝남, 주기 안 `drain_limit`번 상한·패스 앞 멈춤 확인·넓은 catch는 클래스 이름 경고 뒤 다음 패스·`IDLE`이면 끝, `close()`는 멈춤 신호 → 시작했을 때만 합류 → 해제). 합류 실패 분기와 닫힌 뒤 `start()` 거절은 계약대로 T4다. 문서 정정 없음. T4를 시작해도 된다.
- 2026-12-23 T4 검토: 종료 경합 방지(`8449f4b`)가 AC-6과 `1811936` 계약 4절·5절과 같다(`start()`는 닫혔으면 `RuntimeError("tracking runtime is closed")`, `close()`는 `join_seconds` 인자 검사 → 멈춤 신호 → 시작했을 때만 합류 → 살아 있으면 `tracking sender still running at shutdown` 경고 뒤 자원을 닫지 않고 `False` → 다음 `close()`가 다시 합류해 해제 1번 → 이후 `True`·반복 해제 없음). 인자 검사가 `closed` 확인보다 앞이라 닫힌 수명주기에 잘못된 `join_seconds`를 넘겨도 `ValueError`인 것은 5절 "인자는 유한하고 `> 0`이어야 한다"와 맞아 수용한다. 문서 정정 없음. T5를 시작해도 된다.
- 2026-12-23 T5 검토: 앱 lifespan 연결(`e56bdea`)이 AC-7·AC-8·AC-9와 `77d9a29` 계약 6절과 같다(열기는 `create_all` 뒤·복구 앞, `start()`는 복구 2개 뒤, 열기 뒤 실패는 `finally`가 시작 전 수명주기를 닫음, `close()`의 `False`가 앱 종료를 막지 않음, conftest 자동 픽스처로 추적 기본 꺼짐, `pipeline.DATA_ROOT`를 호출 시점에 읽음, lifecycle.py↔ingest/db/api 결합 없음). 문서 정정 없음. T1~T5가 모두 끝나 spec-verify를 시작해도 된다.

## 미결 사항

없음. 7절 후속 관문은 이 스펙의 완료 조건이 아니다.

## 후속 연동 (이 스펙 밖)

| ID | 101이 남기는 것 | 관문 |
|---|---|---|
| Z2-Pipeline | `app.state.tracking.recorder`(꺼짐이면 `app.state.tracking is None`). 복구 앞에서 열려 있어 시작 시 재조정에 쓸 수 있다. 백그라운드 작업에 넘기는 방법은 Z2가 정한다 | 총괄 배정(공용 `pipeline.py`), contract 7절 |
| Z3-AppDB | 엔진을 앱 엔진으로 바꾸면 `open_tracking_runtime`의 경로·엔진 단계만 바뀐다 | 총괄·사용자 |
| Z4-Payload | 수명주기는 태그·지표를 만들지 않는다 | A↔D/E |
| Z5-Artifact | `open_tracking_runtime(..., upload_artifacts=...)` 통과 인자 | A, 094 Y1. Z2 종료 기록 활성화 전 결정 |
| Z6-Ops | outbox 경로·백업·`requeue` CLI·Dev 장애 검증, `deploy/README.md` 경로 안내 | 총괄 배포 조율 |

## 검증 기록

- 2026-12-23 최종 spec-verify (이 스펙 범위만 `Done`). 커밋 범위 `4125ee9..dc50d0c`(구현 `9fe3ab0`·`ebb9981`·`4f57405`·`8449f4b`·`e56bdea`와 각 검토 기록).
  `cc12e79..HEAD`의 코드 변경은 `src/setlister/api/main.py`·`src/setlister/tracking/lifecycle.py`·`tests/conftest.py`·`tests/test_tracking_lifecycle.py`·`tests/test_tracking_lifespan.py` 5개뿐이고
  `pyproject.toml`·`uv.lock`·`deploy/`·`docs/`·099/094/089 모듈은 바뀌지 않았다. 모든 명령은 `PYTHONUTF8=1 uv run --no-sync`로 실행했다(설치·동기화 없음).
- 백엔드 고정 순서(프론트엔드는 이 스펙이 건드리지 않아 돌리지 않음):
  1. `ruff check .` — All checks passed!
  2. `ruff format --check .` — 718 files already formatted
  3. `mypy` — Success: no issues found in 100 source files
  4. `pytest -m unit --no-cov -v` — 1019 passed, 434 deselected, 8 warnings
  5. `pytest -m integration --no-cov -v` — 433 passed, 1020 deselected, 2 warnings(서드파티 httpx 폐기 예고 2개)
  6. `pytest -q`(기본, e2e 제외) — 1445 passed, 8 deselected. `Required test coverage of 100% reached. Total coverage: 100.00%`

     | Name | Stmts | Miss | Branch | BrPart | Cover |
     |---|---|---|---|---|---|
     | `src/setlister/api/main.py` | 52 | 0 | 6 | 0 | 100% |
     | `src/setlister/tracking/lifecycle.py` | 145 | 0 | 40 | 0 | 100% |
     | TOTAL | 5367 | 0 | 1106 | 0 | 100% |
  7. `pytest -m e2e --no-cov -v -rs`(격리: `SETLISTER_DATABASE_URL=sqlite:///data/e2e.db`, `SETLISTER_DATA_ROOT=data/e2e-sources`, 임시 JWT 비밀값, 추적 변수 없음) — 7 passed, 1 skipped.
     건너뜀 1개는 `test_e2e_panns.py::test_panns_classifier_runs_on_the_real_checkpoint`(로컬에 PANNs 체크포인트 없음, 모델을 받지 않았다). 101과 무관한 테스트지만 실행되지 않았음을 그대로 남긴다.
     사전 점검: 3000·8000·8099·8101에 LISTEN 없음(이전 연결의 TIME_WAIT만), 셸에 `SETLISTER_*` 변수 없음, 저장된 `data/e2e.db`를 읽기 전용(`mode=ro`)으로 열어 `sources`·`chunks`에 행이 없음(미완료 행 없음)을 확인했다.
     정리 확인: 뒤에도 네 포트 LISTEN 없음, `data/e2e.db` 크기(135168)·수정 시각 그대로, `data/e2e-sources`·`data/tracking` 생성 안 됨, `git status` 깨끗함.
- 수용 기준 대조(5번 integration `-v` 출력에서 이름 확인, 101 테스트 34개 모두 PASSED):

  | AC | 테스트 | 결과 |
  |---|---|---|
  | AC-1 | `test_tracking_lifecycle.py::test_default_outbox_path_sits_beside_the_audio_root`(2), `test_outbox_path_rejects_relative_or_audio_locations`(6), `test_default_outbox_path_rejects_a_link_into_the_audio_root` | 통과 |
  | AC-2 | `test_tracking_lifecycle.py::test_disabled_or_invalid_tracking_creates_nothing`(5) | 통과 |
  | AC-3 | `test_tracking_lifecycle.py::test_runtime_shares_one_engine_and_releases_it`(3), `test_partial_open_failure_releases_what_was_created`(6) | 통과 |
  | AC-4 | `test_tracking_lifecycle.py::test_sender_thread_drains_a_bounded_batch_per_cycle`(2), `test_sender_thread_survives_a_failing_pass`(2) | 통과 |
  | AC-5 | `test_tracking_lifecycle.py::test_two_runtimes_on_one_outbox_create_one_run` | 통과 |
  | AC-6 | `test_tracking_lifecycle.py::test_close_leaves_resources_to_an_unfinished_pass`, `test_closed_runtime_refuses_to_restart` | 통과 |
  | AC-7 | `test_tracking_lifespan.py::test_app_starts_without_tracking_by_default` (+ 기존 `test_startup_recovery`·`test_health`) | 통과 |
  | AC-8 | `test_tracking_lifespan.py::test_unreachable_mlflow_does_not_block_startup_or_shutdown`, `test_failed_recovery_closes_the_unstarted_runtime` | 통과 |
  | AC-9 | `test_tracking_lifespan.py::test_pipeline_and_db_stay_independent_of_tracking` (+ 기존 `test_architecture`) | 통과 |
- 계약 대조: 1절 import 규칙(`lifecycle.py`는 표준 라이브러리·`httpx`·`sqlalchemy`·`setlister.tracking`만, api/ingest/db 없음), 2절 상수·`resolve_outbox_path`·고정 문구, 3절 `open_tracking_runtime` 서명(`upload_artifacts: ArtifactUpload | None = None`)·인자 검사·예외 집합·만든 것만 역순 정리·`tracking enabled`/`tracking disabled: <클래스 이름 또는 설정 고정 문구>`,
  4절 데몬 스레드 `setlister-tracking-sender`·`drain_limit` 상한·넓은 catch, 5절 합류 실패 시 자원 유지·`False`·재시도·반복 해제 없음, 6절 lifespan 순서(`jwt_secret` → `create_all` → 열기 → 복구 2개 → `start` → `yield` → `finally` 닫기)·`pipeline.DATA_ROOT` 호출 시점 읽기·docstring 한 문장·conftest `tracking_disabled` 자동 픽스처가 코드와 같다.
  3.1 설계: diff에 `Any`·맨 컬렉션·`# type: ignore`·도메인 → `setlister.api` import·구현 하나뿐인 새 추상화 없음. 앱 DB·ERD 변경 없음. 계약 정정 없음.
- 화면 확인: 해당 없음(UI 도메인 없음).
- 남은 한계(이 스펙의 완료 조건 밖, 그대로 유지): 파이프라인·복구는 여전히 기록기를 부르지 않는다(Z2 배선 보류). artifact 업로더는 `None`이며 **G-Z5**(Z5 결정) 전에는 Z2가 종료 기록을 켜지 않는다(계약 7절).
  실제 MLflow·실제 프로세스 2개·Dev 볼륨·실제 서비스 장애는 검증하지 않았다(가짜 MLflow `httpx.MockTransport`·임시 SQLite·`TestClient`로만 검증). PANNs E2E는 체크포인트가 없어 건너뛰었다.
  `specs/README.md` 현황·"다음 차례" 갱신은 이 스펙 범위 밖(범위와 완료 조건)이라 총괄 몫으로 남긴다.
