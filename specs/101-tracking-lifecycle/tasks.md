# 101 태스크

이 스펙의 태스크는 T1~T5다. 새 모듈 `src/setlister/tracking/lifecycle.py`, 새 테스트 2개, `src/setlister/api/main.py` lifespan, `tests/conftest.py` 자동 픽스처만 바꾼다.
`tmp_path`의 실제 SQLite 파일, `httpx.MockTransport` 가짜 MLflow, `TestClient`만으로 검증한다. 파이프라인 연결·기록 내용·artifact·앱 DB·운영 CLI는 spec.md "후속 연동"이다.

## 공통

- **구현은 Codex**(codex-relay), 태스크 하나씩. 값·이름·문구·시그니처는 [contract.md](contract.md) 1~6절에서 **그대로 복사**한다. 7절은 범위가 아니다.
- 기준: `cc12e79`(099 Done). 099·094·089 공개 이름을 import만 한다. `outbox.py`·`sender.py`·`recorder.py`·`rest.py`·`batch.py`·`keys.py`·`config.py`, 그 테스트,
  `tests/test_architecture.py`는 **수정 파일이 아니다**. 바꿔야 할 것 같으면 멈추고 보고한다.
- 백엔드 VERIFY: `PYTHONUTF8=1 uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q`(라인·브랜치 100%).
  설치·`uv sync`·락파일 변경 금지. e2e·고정 포트·실제 네트워크·실제 MLflow·`data/`·`.env`를 쓰지 않는다.
- 두 테스트 파일 맨 위 `pytestmark = pytest.mark.integration`(파일 기반 SQLite·스레드·`TestClient` — CONTRIBUTING 5.2).
- `DATA_ROOT`는 언제나 `tmp_path / "data" / "sources"`(필요하면 `mkdir(parents=True)`), 기대 outbox는 `tmp_path / "data" / "tracking" / "outbox.db"`.
  추적을 켜는 환경은 테스트가 만든 `dict[str, str]`로 넘긴다: `SETLISTER_TRACKING_URI="http://mlflow:5000"`, `SETLISTER_TRACKING_SALT="s" * 32`.
  `os.environ`을 쓰는 T5만 `monkeypatch.setenv`로 같은 값을 넣는다.
- 가짜 MLflow: `tests/test_tracking_lifecycle.py` 안에 **스레드 안전한** 작은 `LifecycleMlflow`(락 하나)를 새로 둔다. `test_tracking_sender.py`의 `FakeMlflow`를 import하지 않는다(테스트 파일 사이 import 금지).
  흉내 낼 엔드포인트: `experiments/get-by-name`(id `"1"`), `runs/search`(태그 키로 찾기), `runs/create`(`r{n}`, `artifact_uri`), `runs/log-batch`·`runs/update`·`runs/set-tag`.
  엔드포인트별 요청 수 `counts: dict[str, int]`, 완료 태그 수, 그리고 선택적 `gate: threading.Event | None`(설정되면 지정 엔드포인트에서 `gate.wait(10)` 뒤 응답)와
  `entered: threading.Event`(막힌 요청이 들어왔음을 알림)를 둔다. T5는 같은 클래스를 `tests/test_tracking_lifespan.py`에 작게 다시 둔다(막힘만 필요).
- 종료 사건은 `runtime.recorder.analysis_finished(source_id, created_at, started_at=…, tags={}, outcome=Outcome.DONE, ended_at=…, record=RunRecord(params={}, tags={}, metrics=[]))`로 넣는다
  (`source_id`를 바꿔 여러 건). `created_at`·`started_at`·`ended_at`은 고정된 **과거** UTC 시각(예: 2026-01-01)이어서 기본 시계(`wall_clock_ms`)로 바로 보낼 차례가 된다
  (outbox는 `next_attempt_ms = ended_at ms`로 예약한다).
- 기다림: `time.sleep` 대신 `threading.Event.wait(timeout)`과 마감 시각을 둔 조건 확인(최대 10초)을 쓴다. 모든 테스트 끝에 `SENDER_THREAD_NAME` 스레드가 살아 있지 않음을 단언하고,
  열린 수명주기는 `finally`에서 `close()`한다(막힘을 푼 뒤).
- 로그 단언은 `caplog`(`setlister.tracking`). 경로 문자열(`str(tmp_path)`), URI(`mlflow:5000`), salt(`"s" * 32`)가 어떤 레코드에도 없음을 확인한다.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 가짜 응답 JSON은 `JsonValue`나 구체 타입으로 좁힌다.
- C 드라이브 여유 공간이 500 MB 미만이면 AGENTS.md 5절대로 멈추고 보고한다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1 |
| AC-2, AC-3 | T2 |
| AC-4, AC-5 | T3 |
| AC-6 | T4 |
| AC-7, AC-8, AC-9 | T5 |

## 태스크

### T1 오디오 디렉터리 밖의 outbox 경로를 정한다
- 담당: Codex
- AC: AC-1
- 테스트: integration — tests/test_tracking_lifecycle.py::test_default_outbox_path_sits_beside_the_audio_root, tests/test_tracking_lifecycle.py::test_outbox_path_rejects_relative_or_audio_locations, tests/test_tracking_lifecycle.py::test_default_outbox_path_rejects_a_link_into_the_audio_root
- 수정 파일: src/setlister/tracking/lifecycle.py
- 메모:
  - contract.md 2절 그대로: `OUTBOX_PATH_ENV`, `DEFAULT_OUTBOX_DIRNAME`, `DEFAULT_OUTBOX_FILENAME`, `TrackingLifecycleError`, `resolve_outbox_path`. 3절 이후 이름은 만들지 않는다.
  - `test_default_outbox_path_sits_beside_the_audio_root`: 변수 없음·빈 문자열 각각 → `tmp_path/data/tracking/outbox.db`(절대), `tracking` 디렉터리 생김, 두 번 불러도 같음(`exist_ok`).
    `DATA_ROOT`가 아직 없어도 됨. 절대 경로 변수 `tmp_path/"elsewhere"/"o.db"`(디렉터리 없음) → 그 경로 그대로이고 `elsewhere`·`data/tracking`을 만들지 않음.
    격리: 기본 경로에 빈 파일을 만들고 `DATA_ROOT/1/a.wav`를 만든 뒤 `shutil.rmtree(DATA_ROOT / "1")` → outbox 파일이 남는다.
  - `test_outbox_path_rejects_relative_or_audio_locations`(parametrize): 상대 경로 `"outbox.db"` → `tracking outbox path must be absolute`;
    `DATA_ROOT/"x"/"o.db"`, `DATA_ROOT` 자체, `DATA_ROOT/".."/"sources"/"o.db"`(resolve하면 안) → `…outside the audio data root`;
    `data_root=Path(tmp_path.anchor)`(파일시스템 루트)에 변수 없음 → 같은 문구(디렉터리를 만들지 않음);
    `DATA_ROOT`의 부모가 없어 `tracking`을 만들 수 없음(`tmp_path/"missing"/"sources"`) → `tracking outbox directory could not be created`.
    각 경우 메시지가 계약 문구와 정확히 같고 `str(tmp_path)`가 없으며 `__cause__`가 `None`이다.
  - `test_default_outbox_path_rejects_a_link_into_the_audio_root`(contract 2절 3의 링크 판정, 실제 링크 없이 이식 가능하게): `data_root = tmp_path/"data"/"sources"`(만들어 둠),
    `original = Path.resolve`를 잡고 `monkeypatch.setattr(Path, "resolve", fake)` — `fake(self, strict=False)`는 `self == tmp_path/"data"/"tracking"/"outbox.db"`(resolve한 `tmp_path` 기준)일 때만
    `original(data_root)/"captured"/"outbox.db"`를 돌려주고 나머지는 `original(self, strict=strict)`. 변수 없음 → `tracking outbox path must be outside the audio data root`,
    `str(tmp_path)` 없음, `__cause__ is None`. `fake`가 기본 경로로 불렸음을 확인한다(어휘 검사만으로 통과하는 구현은 RED).
    심볼릭 링크·junction을 실제로 만들지 않는다(Windows 권한·OS 차이). 기존 두 테스트의 기대값은 바꾸지 않는다(반환값은 `resolve()` 결과이고, 링크가 없으면 같은 경로다).
- 커밋: feat(tracking): place the tracking outbox outside the audio data root
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`9fe3ab0`; Codex 보고: RED 모듈 부재 수집 실패·링크 테스트 `DID NOT RAISE`, GREEN 9 passed, 전체 1420 passed·100%. Claude 독립 검토 통과: `tests/test_tracking_lifecycle.py` 9 passed(5회 반복 모두 통과)·lifecycle.py 라인·브랜치 100%(24문·8분기), 두 파일 ruff·format·mypy 통과, 변경 파일 lifecycle.py·test_tracking_lifecycle.py 2개, 트레일러 `Task: 101-T1`·`Co-Authored-By: Codex`, agent_scope `4125ee9..9fe3ab0` rc=0. 전체 파이프라인·E2E는 이 검토에서 다시 돌리지 않았다)
  - 검토 확인: 변수 경로(비어 있지 않음)는 상대 경로면 `absolute` 문구, 아니면 `resolve()`가 `root`와 같거나 안이면 `outside` 문구이고 `mkdir`을 부르지 않는다(테스트가 `elsewhere`·`data/tracking` 미생성 단언). 기본 경로(변수 없음·빈 문자열)는 `root.parent/tracking/outbox.db`를 어휘 검사(파일시스템 루트 거절, 디렉터리 생성 전) → `mkdir(exist_ok=True)`(`parents` 없음, `OSError` → `could not be created`) → `resolve()` 포함 판정.
    모든 오류는 모듈 상수 문구라 경로 원문이 없고 `from None`으로 `__cause__ is None`. `Path.resolve` 대체 테스트는 기본 경로에서만 `DATA_ROOT` 안을 돌려주고 호출 여부(`called`)를 단언해 어휘 검사만 하는 구현을 RED로 만든다. import는 `collections.abc`·`pathlib`뿐이고 3절 이후 이름은 없다.
  - 남는 위험(수용): 실제 심볼릭 링크·junction은 만들지 않는다(계약대로 `resolve` 대체로 흉내). Codex가 `core.hooksPath=.agent-reports/codex-hooks/hooks`로 커밋했으나 같은 검사(ruff·mypy·pytest·agent scope)를 돌렸고 범위 검사를 이 검토에서 다시 통과시켰다. `tracking`이 파일로 이미 있으면 `mkdir`의 `FileExistsError`가 `could not be created`로 바뀌는 경우는 단언하지 않는다(같은 `OSError` 분기).

### T2 수명주기를 열고 실패하면 만든 자원을 놓는다
- 담당: Codex
- AC: AC-2, AC-3
- 테스트: integration — tests/test_tracking_lifecycle.py::test_disabled_or_invalid_tracking_creates_nothing, tests/test_tracking_lifecycle.py::test_runtime_shares_one_engine_and_releases_it, tests/test_tracking_lifecycle.py::test_partial_open_failure_releases_what_was_created
- 수정 파일: src/setlister/tracking/lifecycle.py
- 메모:
  - contract.md 3절 그대로: 상수 4개, `wall_clock_ms`, `TrackingRuntime`(`__init__` 검사, `recorder`·`running`·`closed`, **시작 전** `close()`만 — 합류·스레드 본문은 T3),
    `open_tracking_runtime`(단계 1~5·정리 표·경고 문구). `start()`는 T3이므로 이 태스크에서는 만들지 않는다.
  - `test_disabled_or_invalid_tracking_creates_nothing`(parametrize): `{}`, `{"SETLISTER_TRACKING_URI": ""}` → `None`, `tmp_path/data/tracking` 없음, 경고 없음.
    `monkeypatch`로 `lifecycle.make_outbox_engine`·`lifecycle.build_http_client`를 호출 시 실패하는 함수로 바꿔 두어 부르지 않았음을 확인한다.
    잘못된 URI `"ftp://mlflow"`·짧은 salt → `None`, 경고 한 줄이 `tracking disabled: ` + 089 고정 문구, 레코드에 `ftp://mlflow`·salt 원문 없음, `tracking` 디렉터리 없음(경로 단계 전).
    경로 거절(상대 경로 변수) → `None`, `tracking disabled: tracking outbox path must be absolute`, 엔진 생성 0번.
    `interval_seconds=0`·`drain_limit=0`·`join_seconds=float("nan")` → 설정이 꺼져 있어도 `ValueError`(계약 문구).
  - `test_runtime_shares_one_engine_and_releases_it`: 켜진 환경, `transport=httpx.MockTransport(fake.handler)`, `make_outbox_engine`을 호출 수를 세는 감싸개로 바꿈 → 1번.
    `runtime.running is False`, `closed is False`. `recorder.analysis_finished(...)` → `True`, 별도 `TrackingOutbox(make_outbox_engine(path))`의 `snapshot(키)`가 `pending`.
    가짜 MLflow 요청 수 0(열기만으로 네트워크 없음). 정보 로그 `tracking enabled`. 엔진 `dispose`·클라이언트 `close`를 감싸 세어 `close()` → `True`, 각 1번, `closed is True`; 다시 `close()` → `True`, 추가 호출 없음.
  - `test_partial_open_failure_releases_what_was_created`(parametrize 3): ① 기본 경로에 쓰레기 바이트를 쓴 손상 파일 → 스키마 준비 실패 → 엔진 `dispose` 1번, 클라이언트 생성 0번;
    ② `lifecycle.build_http_client`가 `RuntimeError` → 엔진 `dispose` 1번; ③ `lifecycle.OutboxSender`가 `RuntimeError` → 클라이언트 `close` 1번·엔진 `dispose` 1번.
    모두 `None`, 예외가 밖으로 나오지 않음, 경고는 `tracking disabled: <클래스 이름>` 한 줄(메시지 원문·경로 없음). 정리 중 `dispose`가 다시 실패해도(④ ①에 `dispose`가 `RuntimeError`) `None`이고 예외 없음.
- 커밋: feat(tracking): open the tracking runtime with one shared outbox engine
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`ebb9981`. Claude 독립 검토 통과: `tests/test_tracking_lifecycle.py` 23 passed(4회 반복 모두 통과)·lifecycle.py 라인·브랜치 100%(115문·24분기), 두 파일 ruff·format·mypy 통과, 변경 파일 lifecycle.py·test_tracking_lifecycle.py 2개, 트레일러 `Task: 101-T2`·`Co-Authored-By: Codex`, agent_scope `73f083b..ebb9981` rc=0. 전체 파이프라인·E2E는 이 검토에서 다시 돌리지 않았다)
  - 검토 확인: 인자 검사(`interval_seconds`·`join_seconds` 유한·양수, `drain_limit` `bool`·`<1` 거절)를 자원 생성 전에 계약 문구로 먼저 하고, 설정이 꺼져 있어도 `ValueError`다. 단계 1(`None`이면 조용히 `None`, `TrackingConfigError`는 `tracking disabled: <고정 문구>`) → 단계 2(경로 거절도 같은 형식, 설정 오류면 경로 단계 전이라 `tracking` 디렉터리 없음) → 단계 3(`OutboxError`·`SQLAlchemyError`·`OSError`만, 클래스 이름) → 단계 4~5(`Exception`, 클래스 이름). 실패 때 만들어진 것만 역순(`http.close` → `engine.dispose`)으로 놓고 정리 예외는 삼켜 경고는 `tracking disabled: <클래스>` 한 줄뿐이다.
    기록기·전송자는 같은 `TrackingOutbox(engine)` 하나를 받고 `open_recorder`를 부르지 않는다(엔진 생성 1번 단언). 열기만으로 가짜 MLflow 요청 0(핸들러가 `pytest.fail`). 시작 전 `close()`는 `close`·`dispose` 1번씩 뒤 `True`, 재호출은 반복 없음, 해제 예외는 `tracking cleanup failed: <클래스>`로 경고하고 계속한다. 비활성 테스트의 대체 함수는 `pytest.fail`(BaseException)이라 `except Exception`에 삼켜지지 않는다. 모든 로그에 경로·URI·salt·예외 메시지 원문이 없음을 단언한다. import는 `setlister.tracking` 안(config·outbox·recorder·rest·sender)뿐이다.
  - 남는 위험(수용, T3 인계): 계약 3절은 `__init__`에서 데몬 스레드(`SENDER_THREAD_NAME`)를 만들어만 둔다고 하나 T2는 스레드 객체를 아직 만들지 않고 `running`이 상수 `False`다. 스레드 본문·`start()`가 T3 범위이므로 T3가 `__init__` 스레드 생성·`running`(스레드 생존)·`close()` 합류 경로를 함께 채운다. `close(join_seconds=…)`는 이미 닫힌 뒤에도 인자를 먼저 검사해 `ValueError`를 낸다(계약 5절 인자 규칙과 모순 없음). 단계 3에서 계약 집합 밖 예외(예: `ValueError`)는 밖으로 나간다 — 계약 표 그대로다.

### T3 정해진 주기·상한으로 outbox를 백그라운드에서 비운다
- 담당: Codex
- AC: AC-4, AC-5
- 테스트: integration — tests/test_tracking_lifecycle.py::test_sender_thread_drains_a_bounded_batch_per_cycle, tests/test_tracking_lifecycle.py::test_sender_thread_survives_a_failing_pass, tests/test_tracking_lifecycle.py::test_two_runtimes_on_one_outbox_create_one_run
- 수정 파일: src/setlister/tracking/lifecycle.py
- 메모:
  - contract.md 4절 `start()`·스레드 본문, 5절 `close()`의 **정상 합류 경로**(멈춤 신호 → `join` → 자원 해제). 합류 실패 분기·닫힌 뒤 `start()` 거절은 T4다.
  - `test_sender_thread_drains_a_bounded_batch_per_cycle`: `interval_seconds=60`, `drain_limit=20`. 시작 전 종료 사건 25건(`source_id` 1~25). 가짜가 20번째 완료 태그에서 `Event`를 세움 → `wait(10)` 참.
    `close()`를 부른 순간부터 1초 안에 `True`(`time.monotonic`으로 잼), `running is False`. 별도 outbox로 25개 행 중 `finalized` 20개·`pending` 5개, 완료 태그 20번.
    `start()`를 두 번 불러도 스레드 1개(`threading.enumerate()`의 `SENDER_THREAD_NAME` 수 1). 사건 0건으로 시작한 수명주기는 첫 패스 `IDLE`로 주기를 끝낸다(요청은 0 — `claim_next`가 `None`).
  - `test_sender_thread_survives_a_failing_pass`: `monkeypatch.setattr(lifecycle.OutboxSender, "run_once", …)`로 첫 호출만 `RuntimeError`를 내고 이후 원래 메서드를 부르는 감싸개를 건다
    (밑줄 속성에 손대지 않는다). `interval_seconds=0.05`, 종료 1건 → 결국 완료 태그 1번, 경고 `tracking sender pass failed: RuntimeError`.
  - `test_two_runtimes_on_one_outbox_create_one_run`: 같은 환경·같은 가짜(락)로 `open_tracking_runtime`을 두 번(엔진·클라이언트·소유자 각자), `interval_seconds=0.05`. 한쪽 기록기로 종료 1건.
    둘 다 `start()` → 완료 태그 `Event` 대기 → 둘 다 `close()` `True`. `runs/create` 1번, 완료 태그 1번, 행 `finalized`.
- 커밋: feat(tracking): drain the outbox on a bounded background cycle
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`4f57405`. Claude 독립 검토 통과: `tests/test_tracking_lifecycle.py` 28 passed(4회 반복 모두 통과)·lifecycle.py 라인·브랜치 100%(140문·36분기), 두 파일 ruff·format 통과, 변경 파일 lifecycle.py·test_tracking_lifecycle.py 2개, 트레일러 `Task: 101-T3`·`Co-Authored-By: Codex`, agent_scope `3409ecc..4f57405` rc=0. 전체 파이프라인·E2E는 이 검토에서 다시 돌리지 않았다)
  - 검토 확인: `__init__`이 `threading.Event`와 데몬 스레드(`SENDER_THREAD_NAME`, `target=_run`)를 만들기만 하고, `running`은 `is_alive()`다. `start()`는 `ident is None`일 때만 시작해 두 번 불러도 스레드 1개다. `_run`은 주기 → `stop.wait(interval_seconds)`가 참이면 끝(첫 주기 대기 없음, 60초 대기 중 `close()`가 즉시 깨움). `_cycle`은 `drain_limit`번 상한, 패스마다 앞에서 멈춤 확인, `run_once` 예외는 `tracking sender pass failed: <클래스>` 뒤 다음 패스, `IDLE`이면 주기 끝. `close()`는 멈춤 신호 → 시작했을 때만 `join(인자 또는 기본)` → `http.close`·`engine.dispose` 1번씩.
    테스트: 25건·주기 60초에서 20번째 완료 태그와 **스레드가 60초 대기에 들어감**을 함께 기다려 주기 상한을 증명(태그만으로 닫으면 무한 주기를 가릴 수 있음), `finalized` 20·`pending` 5, `close()` 1초 안 `True`. 0건이면 `run_once` 결과 `[IDLE]` 하나·요청 0. 실패 패스는 `limit` 1·20 모두 다음 패스(1이면 다음 주기)가 완료 태그 1번을 내고 경고 원문(`short-secret`) 없음, 성공 패스를 `join` 시작까지 붙잡아 멈춤 뒤 추가 패스가 없음(`calls == 2`). 두 수명주기는 `runs/create` 1번·완료 태그 1번·`finalized`. 모든 테스트가 `_check_logs`에서 `SENDER_THREAD_NAME` 스레드가 남지 않음을 단언한다.
  - 남는 위험(T4 인계): ① 합류가 시간 안에 끝나지 않아도 지금은 자원을 닫고 `True`를 돌려준다 — 계약 5절 `still running at shutdown`·`False`·자원 유지는 T4 범위다. ② 닫힌 뒤 `start()`는 아직 거절하지 않는다(멈춤 신호가 이미 서 있어 새 스레드는 패스 없이 바로 끝나므로 해는 없음) — T4가 `RuntimeError`로 바꾼다. ③ 테스트 파일을 `mypy --strict`로 따로 돌리면 `lifecycle.OutboxSender`(암시적 재수출) 6건이 나온다. 프로젝트 mypy 관문(`packages = ["setlister"]`)은 `src`만 보므로 VERIFY 실패는 아니지만, T2 검토가 확인한 두 파일 mypy 통과가 깨졌다. T4에서 테스트가 `setlister.tracking.sender`의 `OutboxSender`를 직접 import해 `monkeypatch.setattr(OutboxSender, "run_once", …)`로 바꾼다(같은 클래스 객체라 동작 동일).

### T4 진행 중 전송과 경합하지 않고 종료한다
- 담당: Codex
- AC: AC-6
- 테스트: integration — tests/test_tracking_lifecycle.py::test_close_leaves_resources_to_an_unfinished_pass, tests/test_tracking_lifecycle.py::test_closed_runtime_refuses_to_restart
- 수정 파일: src/setlister/tracking/lifecycle.py
- 메모:
  - contract.md 5절의 합류 실패 분기(`still running at shutdown` 경고, 자원 유지, `False`), `join_seconds` 인자 검사, 4절 닫힌 뒤 `start()`의 `RuntimeError`.
  - `test_close_leaves_resources_to_an_unfinished_pass`: 가짜의 `gate`를 `runs/search`에 건다. 종료 1건, `start()` → `entered.wait(10)`. `close(join_seconds=0.2)` → `False`, 경고 1줄,
    클라이언트 `close`·엔진 `dispose` 감싸개 호출 0번, `closed is False`, `running is True`. `gate.set()` → 막힌 패스가 같은 클라이언트로 이어져 완료 태그 1번(그 패스는 끝까지 간다 — 멈춤은 패스 사이에서만 본다).
    다시 `close()` → `True`, 해제 1번씩. 세 번째 `close()` → `True`, 추가 해제 없음. `close(join_seconds=0)` → `ValueError`(첫 `close` 전에 확인).
  - `test_closed_runtime_refuses_to_restart`: 시작하지 않고 `close()` → `start()`는 `RuntimeError("tracking runtime is closed")`. 닫힌 뒤 `recorder.analysis_started(...)`·`analysis_finished(...)`는 예외 없이 `bool`.
- 커밋: feat(tracking): stop the sender without racing an unfinished pass
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`8449f4b`. Claude 독립 검토 통과: `tests/test_tracking_lifecycle.py` 30 passed(3회 반복 모두 통과)·lifecycle.py 라인·브랜치 100%(145문·40분기), 두 파일 ruff·format·`mypy --strict` 통과, 변경 파일 lifecycle.py·test_tracking_lifecycle.py 2개, 트레일러 `Task: 101-T4`·`Co-Authored-By: Codex`, agent_scope `1811936..8449f4b` rc=0. 전체 파이프라인·E2E는 이 검토에서 다시 돌리지 않았다)
  - 검토 확인: `start()`가 `_closed`면 고정 문구 `RuntimeError`, 아니면 `ident is None`일 때만 시작. `close()`는 `join_seconds`가 주어지면 3절 검사(`ValueError`), 닫혔으면 `True`, 아니면 멈춤 신호 → 시작한 스레드만 `join` → `running`(`is_alive`)이면 경고 한 줄 뒤 `False`(클라이언트 `close`·엔진 `dispose` 없음, `closed` 그대로) → 아니면 해제 1번씩·`closed = True`.
    테스트: `runs/search`에서 막힌 가짜로 `close(join_seconds=0.2)` → `False`·`closed is False`·`running is True`·자원 이벤트가 `["engine", "http"]` 그대로, 막힘을 풀면 같은 패스가 그 클라이언트로 완료 태그 1번, 다시 `close()` → `True`·`close`·`dispose` 1번씩, 세 번째 `close()` → 추가 해제 없음, 경고는 `still running at shutdown` 1줄뿐. `close(join_seconds=0)`은 `ValueError`. 닫힌 뒤 `start()` `RuntimeError`, 기록기 `analysis_started`·`analysis_finished`는 예외 없이 `bool`. T3 인계 위험 ①②가 닫혔고 ③은 테스트가 `setlister.tracking.sender.OutboxSender`를 직접 import해 `mypy --strict` 두 파일 통과로 해소됐다.
  - 남는 위험(T5 인계): 합류 실패 뒤 `close()`를 다시 부르지 않으면 클라이언트·엔진은 데몬 스레드와 함께 프로세스 종료까지 남는다(계약 5절 의도). T5 lifespan은 `finally`에서 `close()`를 한 번 부르고 `False`여도 앱 종료를 막지 않아야 한다(AC-8 "종료는 합류 상한 안에 끝난다").

### T5 앱 lifespan에서 추적 수명주기를 열고 닫는다
- 담당: Codex
- AC: AC-7, AC-8, AC-9
- 테스트: integration — tests/test_tracking_lifespan.py::test_app_starts_without_tracking_by_default, tests/test_tracking_lifespan.py::test_unreachable_mlflow_does_not_block_startup_or_shutdown, tests/test_tracking_lifespan.py::test_failed_recovery_closes_the_unstarted_runtime, tests/test_tracking_lifespan.py::test_pipeline_and_db_stay_independent_of_tracking
- 수정 파일: src/setlister/api/main.py, tests/conftest.py
- 메모:
  - contract.md 6절 그대로(lifespan 순서, `app.state.tracking`, `finally` 닫기, `pipeline` 모듈 import, docstring 한 문장, conftest 자동 픽스처 `tracking_disabled`). 라우터·미들웨어·`/health`는 그대로.
  - 공통 픽스처(파일 안): `test_startup_recovery.py`처럼 `CLASSIFIER_ENV="stub"`, `monkeypatch.setattr(pipeline, "DATA_ROOT", tmp_path/"data"/"sources")`,
    `setlister.api.main.recover_on_startup`·`recover_monitors_on_startup`을 호출 순서를 기록하는 가짜로 바꾼다(실제 복구·DB를 돌리지 않음). 앱 DB 엔진은 `test_startup_recovery.py`처럼 in-memory로 바꾼다.
  - 켜는 테스트는 `monkeypatch.setenv`로 URI·salt를 넣고, `setlister.api.main.open_tracking_runtime`을 **실제 함수를 부르는 감싸개**로 바꿔 `transport=MockTransport(막히는 가짜)`,
    `join_seconds=0.2`를 넣고 만든 수명주기를 붙잡는다(호출 순서 기록에 "open"·"start"도 남긴다 — `start`는 붙잡은 객체의 메서드를 감싼다). 실제 네트워크를 쓰지 않는다.
  - `test_app_starts_without_tracking_by_default`: `with TestClient(app) as client:` → `app.state.tracking is None`, `/health` 200, 복구 2개 각 1번. 뒤에 `tmp_path/data/tracking` 없음, `SENDER_THREAD_NAME` 스레드 없음.
  - `test_unreachable_mlflow_does_not_block_startup_or_shutdown`: 모든 엔드포인트에서 막히는 가짜. 진입과 `/health` 200이 2초 안, 호출 순서 `open → recover_on_startup → recover_monitors_on_startup → start`,
    `app.state.tracking is` 붙잡은 수명주기. `TestClient` 종료가 2초 안에 끝나고(합류 0.2초 뒤 `False`), 그 뒤 `gate.set()` → 붙잡은 수명주기 `close()`가 `True`, 스레드 없음.
  - `test_failed_recovery_closes_the_unstarted_runtime`: 켜진 환경, 가짜 `recover_on_startup`이 `RuntimeError` → `TestClient(app)` 진입이 `RuntimeError`, 붙잡은 수명주기 `closed is True`, `start` 호출 0번, 스레드 없음.
  - `test_pipeline_and_db_stay_independent_of_tracking`: `ast`로 `src/setlister/tracking/lifecycle.py`의 import에 `setlister.api`·`setlister.ingest`·`setlister.db`가 없고,
    `src/setlister/ingest/**/*.py`·`src/setlister/db/**/*.py` 어느 것도 `setlister.tracking`을 import하지 않는다(상대 import 포함, `test_architecture.py`의 방식을 이 파일에 작게 다시 쓴다 — 그 파일은 수정하지 않는다).
  - 기존 `tests/test_startup_recovery.py`·`tests/test_health.py` 등이 그대로 통과해야 한다(conftest 픽스처로 추적 꺼짐).
- 커밋: feat(api): open and close the tracking runtime in the app lifespan
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (`e56bdea`. Claude 독립 검토 통과: `tests/test_tracking_lifespan.py` 4 passed(3회 반복 모두 통과, 경고 2개는 서드파티 httpx 폐기 예고), 세 파일 ruff·format·`mypy --strict` 통과, 변경 파일 main.py·conftest.py·test_tracking_lifespan.py 3개, 트레일러 `Task: 101-T5`·`Co-Authored-By: Codex`, agent_scope `77d9a29..e56bdea` rc=0. 전체 파이프라인·커버리지 관문·E2E는 이 검토에서 돌리지 않았다 — spec-verify 몫)
  - 검토 확인: lifespan이 계약 6절 코드와 같다(`jwt_secret()` → `create_all` → `open_tracking_runtime(os.environ, data_root=pipeline.DATA_ROOT)` → `app.state.tracking` → `try` 복구 2개 → `start()` → `yield` / `finally` `close()`, 반환값 무시). import 2줄·docstring 한 문장 추가 외 라우터·미들웨어·`/health` 변경 없음. conftest `tracking_disabled`는 계약 문구 그대로.
    테스트: 기본 꺼짐에서 `app.state.tracking is None`·복구 각 1번·`data/tracking` 없음(스레드 없음은 파일 자동 픽스처가 매 테스트 뒤 단언). 켜짐+모든 요청 막힘에서 순서 `open → recover_on_startup → recover_monitors_on_startup → start`, 진입·`/health` 2초 안, 종료 2초 안에 `close()`가 `False`여도 앱 종료가 끝나고(경고 1줄, `running`·`not closed`), 막힘 해제 뒤 `close()` `True`, 경로·URI·salt 로그 없음. 복구 예외면 시작이 그 예외로 실패하고 `start` 0번·`closed is True`. AST 검사는 상대 import를 패키지 기준으로 풀어 lifecycle.py→api/ingest/db, ingest/db→tracking 모두 없음.
  - 사소한 점(수용): 감싸개 `monkeypatch.setattr(main, "open_tracking_runtime", ..., raising=False)`의 `raising=False`는 RED 단계 흔적으로 지금은 불필요하다. 동작에 영향 없어 고치지 않는다.
