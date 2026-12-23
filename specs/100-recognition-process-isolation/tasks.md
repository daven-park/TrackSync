# 100 태스크

상태: 완료 — 2026-12-23 spec-verify 통과(`204668c..3223077`, 백엔드 1~7단계, 1283 passed·100%, e2e 12 passed·1 skipped, 격리 e2e 5건 명시 재실행 5 passed·자식 잔존 0). 기록은 [spec.md](spec.md) "검증 기록". 실제 활성화 관문 1~4는 미충족(4번은 격리 수단만 준비됨)이며 기본 OFF를 유지한다. 계약은 [contract.md](contract.md).

## 공통

- VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` — 백엔드 라인·브랜치 100%. T3은 추가로 `uv run pytest -m e2e --no-cov -v tests/test_e2e_recognition_isolation.py`.
- T1·T2는 unit 티어(`pytestmark = pytest.mark.unit`)다. 실제 서브프로세스를 만들지 않는다. 실제 OS 파이프(`multiprocessing.Pipe()`)와 스레드는 쓴다. 시간 상한은 0.05~0.5초로 짧게 둔다.
- T3은 e2e 티어다(CONTRIBUTING 5.4: 실제 서브프로세스 실행은 e2e). 합성 로더만 쓴다.
- 실제 번들·모델·카탈로그·GPU·네트워크·Dev·`data/`·다운로드·설치는 쓰지 않는다. 벤치마크는 하지 않는다.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 새 의존성 금지. `# pragma: no cover`는 `ChildProcess` Protocol 스텁에만.
  `pipeline.py`, `db/`, `api/`, `scripts/`, `pyproject.toml`, `uv.lock`, `tests/test_architecture.py`, `candidates.py`, `specs/README.md`는 고치지 않는다.
- 모든 테스트는 끝에서 막힌 가짜를 풀고 스레드를 `join(timeout=1)`, 격리 순위기를 `close()`해 남은 스레드·프로세스·파이프가 없게 한다.
- 세 태스크는 순서대로 한다. T2는 T1의 `IsolatedSongRanker`를 테스트에서 쓰고, T3은 T1·T2를 모두 쓴다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1(상한 모델), T2(관문 뒤에서만 시작) |
| AC-2, AC-3, AC-4, AC-5 | T1 |
| AC-6 | T2 |
| AC-7 | T3 |

### T1 순위기를 spawn 자식 하나에서 상한 있게 실행하고 끝낸다

- 담당: Codex
- 상태: 완료(c7193f7, Claude 독립 검토 통과, 2026-12-23)
- AC: AC-1(상한 모델), AC-2, AC-3, AC-4, AC-5
- 의존: 없음(095 Done 위에서 시작)
- 테스트: unit — tests/test_recognition_isolation.py
  - `test_limits_defaults_and_bounds` — 기본값 120·20·5·65,536. 0, 음수, 상한 초과, 모르는 필드는 `ValidationError`. frozen이다.
  - `test_spawn_child_uses_spawn_context` — `multiprocessing.get_context`를 가짜 컨텍스트로 바꾼다. 인자 `"spawn"`, `target is child_main`, args 순서, `name == "song-recognition-worker"`, `daemon is True`, `start()` 1회, 반환값이 그 프로세스다.
  - `test_start_returns_ready_ranker_and_round_trips` — 스레드 가짜 자식(`child_main`을 실제 `Pipe`로 실행, `parent=lambda: None`). `start()`는 자기 자신, `model`은 가짜 순위기 값, `rank()`는 `RankedSong` 리스트를 그대로 돌려준다. 시작 전 `model`은 `IsolatedRankerError`. 부모의 자식 끝은 시작 직후 닫혀 있다.
  - `test_start_failures_clean_up` — parametrize: 로더 예외(`ValueError("C:/secret")`) → `IsolatedRankerError("ValueError")`, `Ready` 없이 막힘(로드 상한 0.1초) → `RecognitionTimeout`, `start_child` 예외 → `IsolatedRankerError`, 자식이 바로 죽음 → `IsolatedRankerError("child_lost")`, `ranked`를 먼저 보냄 → `invalid_message`. 모두 가짜 프로세스가 끝나 있고 `close()` 1회 이하, 파이프 닫힘, `alive` False. caplog에 `secret`이 없고 경고가 1회다. 두 번째 `start()`는 `already_started`이고 `start_child` 호출 수가 그대로다.
  - `test_rank_failures` — parametrize: 자식 순위기 예외 → `IsolatedRankerError("RuntimeError")`이고 다음 `rank()`가 성공(자식 유지). 추론 상한(0.1초) 초과 → `RecognitionTimeout`, 자식 종료. 자식 사망 → `child_lost`. 크기 초과 원시 바이트 → `child_lost`. 잘못된 JSON·`ready` 재전송 → `invalid_message`. 자식 쪽 응답이 상한을 넘으면 `failed(reply_too_large)` → `IsolatedRankerError("reply_too_large")`이고 자식 유지. 닫힌 뒤 `rank()`는 파이프에 아무것도 보내지 않고 `IsolatedRankerError("closed")`.
  - `test_one_request_in_flight` — 가짜 순위기가 동시 진입 수를 기록하고 0.02초 멈춘다. 스레드 4개의 `rank()` 결과가 모두 돌아오고 최대 동시 진입 수는 1이다. 호출 잠금을 쥔 채 막힌 요청 뒤의 호출은 자기 마감에 `RecognitionTimeout`이다.
  - `test_close_escalates_with_bounded_waits` — 스크립트된 가짜 프로세스로 세 경우: `stop`으로 끝남(terminate 0회), terminate로 끝남, kill로도 안 끝남(경고 `did not exit` 1회, `process.close()` 0회). 모든 `join` 인자가 `shutdown_grace_seconds`이고 None이 없다. 끝난 경우만 `process.close()` 1회. 스레드 8개의 동시 `close()`에서 종료 절차는 1회다. 시작 전 `close()`는 자식을 만들지 않는다.
  - `test_close_during_inference_returns_promptly` — 추론 상한 5초, 막힌 가짜 순위기. 다른 스레드에서 `close()` → 막힌 `rank()`가 1초 안에 `IsolatedRankerError("child_lost")`로 끝나고 `stop`은 보내지 않았고 파이프가 닫혀 있다.
  - `test_child_main_protocol` — `child_main`을 실제 `Pipe`로 직접 돌린다. 로드 성공 → `ready`, 로드 예외 → `failed`(클래스 이름만)로 끝남. `rank` 요청마다 `ranked`, `stop`·EOF·크기 초과 요청·잘못된 요청에서 돌아가고 자식 끝이 닫혀 있다. 보내기 `OSError`에서도 돌아간다. `parent`가 sentinel 있는 가짜를 주면 `watch_parent`가 시작된다.
  - `test_watch_parent_exits_when_parent_ends` — 실제 `Pipe`의 한쪽을 sentinel로 주고 다른 쪽을 닫으면 가짜 `exit_process`가 `70`으로 1회 불린다. 스레드는 daemon이고 이름이 `song-recognition-parent-watch`다.
- 수정 파일: src/setlister/recognition/isolation.py
- 커밋: `feat(recognition): run suggestions in a bounded spawn worker`
- 메모:
  - contract.md 1절(1.1~1.5)을 그대로 구현한다. 메시지는 pydantic 모델과 `TypeAdapter`, `send_bytes`/`recv_bytes(max)`만 쓴다. pickle `send`/`recv` 금지.
  - 받기 전에 항상 `poll(남은 시간)`. `poll`·`recv_bytes`의 `EOFError`·`OSError`는 `child_lost`. `join()`은 항상 `timeout`을 준다.
  - 파이프는 호출 잠금을 가진 쪽만 닫는다. `close()`는 호출 잠금을 `acquire(timeout=0)`으로만 시도한다.
  - 가짜 프로세스(테스트 안 클래스)는 `ChildProcess`를 만족해야 한다(mypy). `terminate`·`kill`은 막힌 가짜 순위기의 `Event`를 set하고 자식 끝을 닫아 스레드 자식을 끝낸다.
  - 커버리지는 이 unit 테스트만으로 isolation.py 100%여야 한다. 자식 프로세스 안에서만 도는 줄에 기대지 않는다.
- [x] RED — Codex 기록(`.agent-reports/100-T1.md`): isolation 모듈이 없어 수집 단계 `ImportError`. RED 원문 출력은 이 검토에서 보지 못했다.
- [x] GREEN — Codex 기록 29 passed(분기 보강 뒤 34). Claude 재실행: `PYTHONUTF8=1 UV_OFFLINE=1 UV_NO_SYNC=1 uv run pytest tests/test_recognition_isolation.py -q --no-cov` 34 passed(1.6초). 실제 자식 없이 스레드 가짜와 실제 `Pipe`만 쓴다.
- [x] VERIFY — Claude 독립 검토(2026-12-23, HEAD c7193f7, 구현 무변경). 전체 스위트는 다시 돌리지 않았고 Codex 기록을 근거로 한다: ruff check·format(704개)·mypy(95개) 통과, 1274 passed·8 deselected, 백엔드 라인·브랜치 100.00%(4828/4828, 960/960), isolation.py 213줄·50분기 100%.
  - 계약 1.1 메시지: 모든 메시지가 frozen·`extra="forbid"` pydantic 모델이고 `kind` 판별 `TypeAdapter`로 검증한다. `send_bytes`/`recv_bytes(max_message_bytes)`만 쓰고 pickle `send`/`recv`는 없다. 자식은 상한을 넘는 응답을 `failed(reply_too_large)`로 바꾸고 산다. 부모는 `poll`·`recv_bytes`의 `EOFError`·`OSError`를 `child_lost`, `ValidationError`와 단계에 맞지 않는 `kind`(start의 `ranked`, rank의 `ready`)를 `invalid_message`로 본다.
  - 계약 1.2 자식: `spawn_child`는 플랫폼과 무관하게 `get_context("spawn")`, `target=child_main`, 이름·daemon이 계약대로다. `child_main`은 감시 스레드 → 로드(`failed`는 클래스 이름만) → `ready` → 요청 루프 순서이고, `stop`·EOF·`OSError`·크기 초과·검증 실패에서 조용히 돌아가며 `with conn`으로 자식 끝을 닫는다. `watch_parent`는 `wait([sentinel])` 뒤 `exit_process(70)`, daemon, 이름 `song-recognition-parent-watch`.
  - 계약 1.3 시간 상한: start·rank 모두 `time.monotonic()` 마감을 먼저 잡고, 받기 전에 `poll(남은 시간)`이 참일 때만 `recv_bytes`를 부른다. 호출 잠금 대기도 같은 마감을 쓰고 못 얻으면 종료 절차 후 `RecognitionTimeout`. 종료 절차의 `join`은 모두 `timeout=g`이고 None이 없다.
  - 계약 1.3·1.4 소유와 정리: 파이프는 호출 잠금 보유자만 읽고 쓰고 닫는다(`_release`). `start`는 상태 잠금 안에서 호출 잠금을 쥐고 시작하므로 그동안 `close()`는 `stop`을 보내지 않고 terminate로 간다. 부모의 자식 끝은 `with remote:`로 `start_child` 성공·실패 모두 바로 닫힌다. `start_child` 예외는 `from None`. 종료 절차는 `_stop`의 상태 잠금 안 닫힘 표시로 한 번만 하며, `start_child` 도중 `close()`가 끼면(프로세스 미등록) start 쪽이 `cancelled`로 받아 직접 끝내므로 둘이 같은 프로세스를 이중으로 끝내지 않는다. 끝난 자식만 `process.close()`(ValueError 무시), 안 끝나면 경고 1회·핸들 유지. `close()`는 예외를 던지지 않는다.
  - 경쟁 확인: 추론 중 `close()` → idle 실패 → terminate → 그 `rank`가 `child_lost`로 깨어나 파이프를 닫는다(경고 없음, 정상 닫힘). 잠금 대기 중인 두 번째 `rank`는 잠금을 얻은 뒤 닫힘을 다시 보고 `closed`. 잠금 순서는 상태 잠금 안에서 호출 잠금을 `timeout=0`으로만 잡아 교착이 없다.
  - 마스킹: 경고는 `stopped: <토큰|클래스 이름>`과 `did not exit`뿐이고 `exc_info`·경로·pid가 없다. `failed.error`는 `max_length=100`에 더해 식별자 패턴(`^[A-Za-z_][A-Za-z_0-9]*$`)으로 검증해 자식이 경로·메시지를 실어 보낼 수 없다(계약보다 엄격, 허용). 테스트가 `C:/secret`이 caplog에 없음을 확인한다.
  - 연결 없음: `src/`·`scripts/`에서 isolation.py를 import하는 곳이 없고 runtime.py는 바뀌지 않았다. 서비스 OFF 기본값 그대로.
  - 낮음 — 계약 밖 보강: 직렬화한 `rank` 요청이 `max_message_bytes`를 넘으면 보내기 전에 `invalid_message`로 자식을 끝낸다. 보냈더라도 자식이 크기 초과로 끝나 `child_lost`가 됐을 경로라 결과(자식 종료·닫힘)는 같다. 64KB 넘는 경로는 현실적이지 않다. T2 계약은 영향 없음.
  - 낮음 — 잔여 위험(결함 아님): `send_bytes`에는 마감이 없다(계약 1.3도 받기·join만 정함). 요청은 한 번에 하나이고 자식은 응답 뒤 항상 `recv_bytes`에 있으므로 보내기가 막힐 조건이 없지만, 실제 spawn에서의 확인은 T3 e2e에 맡긴다. `poll` 참 뒤 `recv_bytes`도 같은 이유로 막히지 않는다고 본다.
  - 낮음 — 관찰: 자식의 `rank`가 `RankedSong`이 아닌 값을 돌려 `_Ranked` 검증이 실패하면 자식은 `failed` 대신 조용히 끝나 부모가 `child_lost`로 본다. 결과는 자식 종료·닫힘으로 계약 표의 "자식 사망·규약 위반" 줄과 같다.
  - 테스트 파일에는 계획 10개 외에 `test_close_before_or_during_start`·`test_closed_while_acquiring`·`test_request_failure`가 더 있다(경쟁·보내기 실패 분기 보강, 같은 파일 안).
- [x] COMMIT — c7193f7 (`agent_scope.py --range 204668c..c7193f7` rc=0, Task: 100-T1·Codex 트레일러 있음, 수정 파일 2개 모두 T1 `테스트:`/`수정 파일:` 목록 안)

### T2 런타임이 자식 시간 초과로 트립하고 자식을 한 번 놓아 준다

- 담당: Codex
- 상태: 완료(e1cff4a, Claude 독립 검토 통과, 2026-12-23)
- AC: AC-1(관문 뒤에서만 시작), AC-6
- 의존: T1(테스트에서 `IsolatedSongRanker`와 가짜 `start_child`를 쓴다)
- 테스트: unit — tests/test_recognition_runtime.py
  - `test_isolated_start_only_after_gates` — parametrize: 기본 설정, 사용권 하나 False, 번들 없음, 검증 예외. `RecognitionRuntime(..., load=isolated.start, release=isolated.close)`에서 `prepare()` 뒤 가짜 `start_child` 호출 0, 정책 OFF.
  - `test_inner_timeout_trips_and_releases_once` — 감싼 순위기가 `RecognitionTimeout`을 던지면 호출자는 `RecognitionTimeout`, 상태 `timed_out`, `on_timeout`·경고 `Song recognition disabled: timed_out`·`release`가 각 1회. 그 뒤 `rank()`는 감싼 순위기를 부르지 않는다. 다른 예외(`RuntimeError`)는 트립하지 않고 그대로다.
  - `test_caller_timeout_releases_isolated_child` — T1의 스레드 가짜 자식과 막힌 순위기, 런타임 대기 상한 0.05초·자식 추론 상한 5초. 호출자 트립 뒤 `release`로 가짜 프로세스가 종료되고 `isolated.alive`가 False다.
  - `test_close_releases_once_and_turns_off` — `close()`를 두 번·여러 스레드에서 불러도 `release` 1회. 그 뒤 `prepare()`는 `(None, OFF)`, `report().status`는 그대로. 트립 뒤 `close()`도 `release`를 다시 부르지 않는다. `release=None`이면 `close()`는 정책만 OFF로 바꾼다.
  - `test_release_failure_is_logged_by_class_name` — `release`가 `OSError("C:/secret")`를 던지면 경고 `Song recognition release failed: OSError` 1회, `secret` 없음, 예외가 올라오지 않는다.
  - 기존 `tests/test_recognition_runtime.py` 27건은 고치지 않고 통과한다.
- 수정 파일: src/setlister/recognition/runtime.py
- 커밋: `feat(recognition): trip and release on isolated worker timeouts`
- 메모:
  - contract.md 2절만 바꾼다. `RuntimeConfig`·`RuntimeReport`·`RuntimeStatus`·로그 문구·095 2절 순서는 그대로다.
  - 감싼 순위기의 `RecognitionTimeout`은 결과 칸에서 꺼낸 뒤 `_raise_timeout()`으로 보낸다(트립 1회 보장 재사용).
  - `release`는 런타임 잠금 밖에서, 한 번짜리 표시(별도 `Lock`)로 보호해 부른다. runtime.py는 isolation.py를 import하지 않는다.
- [x] RED — Codex 기록(`.agent-reports/100-T2.md`): `release` 인자 미지원으로 9 failed, 27 deselected. RED 원문 출력은 이 검토에서 보지 못했다.
- [x] GREEN — Codex 기록 36 passed. Claude 재실행: `PYTHONUTF8=1 UV_OFFLINE=1 UV_NO_SYNC=1 uv run pytest tests/test_recognition_runtime.py -q --no-cov` 36 passed(1.7초). 실제 자식 없이 T1 스레드 가짜와 `Mock`만 쓴다.
- [x] VERIFY — Claude 독립 검토(2026-12-23, 기준 e1fe8d9, HEAD e1cff4a, 구현 무변경). 전체 스위트는 다시 돌리지 않았고 Codex 기록을 근거로 한다: ruff check·format(704개)·mypy(95개) 통과, 1283 passed·8 deselected, 백엔드 라인·브랜치 100%(4845문장, 962분기), runtime.py 100%.
  - 범위: 바뀐 파일은 runtime.py(+22/−2)와 테스트 파일뿐이다. 기존 테스트 27건은 한 줄도 지우거나 고치지 않았다. runtime.py는 isolation.py를 import하지 않는다(테스트만 import). `RuntimeConfig`·`RuntimeReport`·`RuntimeStatus`·로그 문구·기본값은 그대로다.
  - 기본 OFF·관문(AC-1): `release` 기본값 None, 서비스 연결 없음. `test_isolated_start_only_after_gates`가 기본 설정·사용권 False·번들 없음·검증 예외 네 경우 모두 `start_child`(호출 시 `AssertionError`) 0회, `prepare()`가 `(None, OFF)`임을 확인한다. 생성자는 자식을 만들지 않는다(T1).
  - 두 트립 경로(계약 2절 1번): ① 감싼 순위기의 `RecognitionTimeout`은 결과 칸에서 꺼낸 뒤 `_raise_timeout()`으로 보내 095의 한 번짜리 전이를 재사용한다(다른 예외는 그대로 다시 던짐). ② 호출자 대기 초과는 095 그대로. 둘 다 `on_timeout`=`_disable_after_timeout` → 상태 잠금 안에서 OFF·`timed_out` → 경고 → 잠금 밖 `_release_once()`. `test_caller_timeout_releases_isolated_child`가 ②에서 실제 `Pipe`·스레드 가짜 자식이 terminate되고 `alive` False임을 확인한다.
  - 한 번짜리 해제와 경쟁: `_release_once`는 별도 `_release_lock` 안에서 콜백을 꺼내 None으로 바꾸고 잠금 밖에서 부른다. 잠금 순서는 trip_lock → `_lock`(짧게) → `_release_lock`(교환만)이고 `close()`는 trip_lock을 잡지 않아 교착이 없다. Claude 합성 검사(스크래치 스크립트, 저장소 밖): 안쪽 시간 초과 트립 직후 `release` 1회(close 전), 그 뒤 `close()`가 다시 부르지 않음, 트립 4스레드·`close()` 4스레드를 Barrier로 200회 겹쳐도 매번 `release` 정확히 1회·`prepare()` OFF, `ValueError`는 트립하지 않음 — 모두 통과.
  - 닫힌 뒤 정책: `close()`는 `_lock` 안에서 `_closed`와 OFF 준비값을 세우므로 이후 `prepare()`는 PENDING이어도 로드하지 않고 `(None, OFF)`. 보고서 상태는 바꾸지 않는다(PENDING 유지를 테스트가 확인). 로드 중 `close()`는 `_lock`을 기다리며(로드 상한 + 3g로 제한) 그 뒤 해제가 막 만든 자식을 끝낸다.
  - 마스킹: 해제 예외는 `Song recognition release failed: <클래스 이름>` 1회, `exc_info`·메시지 없음. 테스트가 `C:/secret` 부재를 확인한다.
  - 낮음 — 테스트 공백(결함 아님): `test_inner_timeout_trips_and_releases_once`는 `release` 1회를 `close()` 뒤에만 확인해, 트립 시점 해제와 "트립 뒤 close가 다시 안 부름"을 직접 구분하지 않는다. 위 합성 검사로 동작은 확인했고 ②경로 테스트가 트립 시점 해제를 덮는다. 고치지 않는다.
  - 낮음 — 관찰: 트립 해제(격리 `close()`, 최대 3g)는 `TimedRanker` 트립 잠금 안에서 돈다. 계약 2절이 이미 적은 경계와 같다. `close()` 뒤 옛 `TimedRanker`를 쥔 호출자는 격리 쪽 `closed`(`IsolatedRankerError`)를 받고 트립하지 않는다 — 계약 경로표 "규약 위반" 줄과 같은 결과다.
  - 낮음 — Codex 보고: 기본 mypy 대상 밖인 기존 테스트 줄(104·105·260)의 타입 오류 3건은 이 태스크 이전부터 있던 것이고 범위 밖이다.
  - 테스트는 `from test_recognition_isolation import PATH, Fake`로 T1 가짜를 재사용한다. 저장소에 이미 있는 테스트 간 import 방식이다.
- [x] COMMIT — e1cff4a (`agent_scope.py --range e1fe8d9..e1cff4a` rc=0, Task: 100-T2·Codex 트레일러 있음, 수정 파일 2개 모두 T2 `테스트:`/`수정 파일:` 목록 안)

### T3 실제 spawn 자식으로 막힌 추론·로드·사망을 회수한다

- 담당: Codex
- 상태: 완료(4cba5dc, Claude 독립 검토 통과, 2026-12-23)
- AC: AC-7
- 의존: T1, T2
- 유형: 확인 테스트 — T1(c7193f7)·T2(e1cff4a) 이후 처음부터 통과한다. 다섯 테스트 모두 이미 구현된 동작을 실제 spawn 자식으로 확인할 뿐이고 수정 파일이 없으므로, 처음부터 통과하면 보고서 RED 칸에 `N/A — 확인 테스트(T1·T2에서 구현)`라고 적는다.
  - 가드 확인(커밋하지 않음, 테스트 파일 안에서만): ① `test_blocked_inference_is_killed_within_bound`의 로더를 잠깐 `load_echo`로 바꿔 `RecognitionTimeout` 기대가 실패하는 것, ② `test_spawned_child_round_trips`의 기대 모델을 잠깐 `fixture@999`로 바꿔 실패하는 것을 각각 한 번 눈으로 확인하고 되돌린다. 실행 명령과 실패 요약을 보고서에 적는다. 제품 파일(src/)은 임시로도 고치지 않는다.
  - 다섯 테스트 중 하나라도 처음부터 실패하면(가드 확인 밖에서) 테스트나 제품 코드를 고쳐 맞추지 말고 멈추고 보고한다 — T1·T2 결함이거나 테스트 오류이며, 판단은 Claude가 한다.
- 테스트: e2e — tests/test_e2e_recognition_isolation.py
  - 모듈 최상위에 합성 로더를 둔다: `load_echo`(모델 `fixture@100`, `RankedSong` 1개), `load_blocked_rank`(rank가 `threading.Event().wait()`), `load_blocked_load`(load가 막힘), `load_crash_on_rank`(rank가 `os._exit(3)`). 곡은 `Song(song_id="s1", title="t", artist="a")` 하나다.
  - `test_spawned_child_round_trips` — `start(tmp_path)` 뒤 `model`, `rank()` 결과가 맞다. `close()` 뒤 `alive` False, `active_children() == []`.
  - `test_blocked_inference_is_killed_within_bound` — 추론 0.5초·유예 0.5초. `rank()`가 `RecognitionTimeout`이고 경과가 0.5 + 3×0.5 + 여유 2초 안이다. `alive` False, `active_children() == []`.
  - `test_blocked_load_is_killed_within_bound` — 로드 상한 5초. `start()`가 `RecognitionTimeout`이고 경과가 5 + 1.5 + 여유 2초 안이다. 자식이 남지 않는다.
  - `test_crashed_child_is_reported_and_reaped` — `rank()`가 `IsolatedRankerError("child_lost")`, 다음 `rank()`는 `closed`. 자식이 남지 않는다.
  - `test_runtime_times_out_and_reaps_child` — `RecognitionRuntime(SUGGEST, 사용권 True, 빈 번들 디렉터리, verify=아무것도 안 함, load=isolated.start, release=isolated.close, window_timeout_seconds=5)`와 `load_blocked_rank`. `prepare()`의 순위기 `rank()`가 `RecognitionTimeout`, 상태 `timed_out`, 자식이 남지 않고, 그 뒤 `prepare()`는 OFF다.
- 수정 파일: 없음(테스트만)
- 커밋: `test(recognition): reap blocked spawn workers end to end`
- 메모:
  - 로더는 자식이 이름으로 import하므로 테스트 모듈 최상위에 둔다. 람다·지역 함수는 쓰지 않는다.
  - 각 테스트는 `finally`에서 `close()`한다. 여유 2초는 Windows spawn 시작 비용 때문이며 성능 판단 근거가 아니다(실측은 관문 2번).
  - spawn 자식이 테스트 모듈을 import하지 못하면(예: 실행 방식의 `__main__` 문제) 우회하지 말고 Claude에게 보고한다.
  - 커버리지 게이트 밖(e2e)이다. 이 테스트로 커버리지를 채우지 않는다.
- [x] RED — N/A — 확인 테스트(T1·T2에서 구현). Codex 기록(`.agent-reports/100-T3.md`, gitignore로 추적 안 됨) 가드 확인 두 번: ① `test_blocked_inference_is_killed_within_bound` 로더를 `load_echo`로 → `DID NOT RAISE RecognitionTimeout` 1 failed, ② `test_spawned_child_round_trips` 기대 모델 `fixture@999` → 불일치 1 failed. 둘 다 되돌렸고 원본 SHA256 일치(커밋 diff도 테스트 파일 하나뿐). 가드 원문 출력은 이 검토에서 보지 못했다.
- [x] GREEN — Codex 기록 `uv run pytest -m e2e --no-cov -v tests/test_e2e_recognition_isolation.py` 5 passed(11.34초, VERIFY 뒤 재실행 11.08초). Claude는 A 독점 중이라 spawn e2e를 다시 돌리지 않았다 — spec-verify에서 재실행한다.
- [x] VERIFY — Claude 독립 검토(2026-12-23, 기준 9004674, HEAD 4cba5dc, 코드 읽기만). 전체 스위트는 다시 돌리지 않았고 Codex 기록을 근거로 한다: ruff check·format(705개)·mypy(95개) 통과, 1283 passed·13 deselected(e2e 8→13, 새 5건), 백엔드 라인·브랜치 100%(4845/4845, 962/962) — T2와 같은 수치로 제품 코드 무변경과 맞다.
  - 범위: `git diff --name-only 9004674 4cba5dc`는 `tests/test_e2e_recognition_isolation.py`(+146) 하나다. `src/` 변경 없음. `pytestmark = pytest.mark.e2e`라 기본 실행(`-m 'not e2e'`)과 커버리지 게이트 밖이다. `Any`·`# type: ignore`·`pragma` 없음.
  - 합성 로더(계약 3절): `load_echo`·`load_blocked_rank`·`load_blocked_load`·`load_crash_on_rank`와 가짜 순위기 클래스(`Echo`·`BlockedRank`·`CrashOnRank`)가 모두 모듈 최상위라 spawn 자식이 이름으로 import한다. 람다·지역 함수 없음. 곡은 `Song("s1","t","a")` 하나, 번들은 빈 `tmp_path`. 상한은 추론 0.5·유예 0.5·로드 30(막힌 로드만 5)으로 계약 그대로다.
  - AC-7 대응: 왕복(모델 `fixture@100`, `rank` 결과가 시작값을 점수로 돌려줌) / 막힌 추론 `RecognitionTimeout`, 경과 ≤ 0.5+3×0.5+2 / 막힌 로드 `start()` `RecognitionTimeout`, 경과 ≤ 5+1.5+2 / `os._exit(3)` 자식 `child_lost` 뒤 `closed` / 런타임(SUGGEST, 사용권 True, `window_timeout_seconds=5`, `load=isolated.start`, `release=isolated.close`)에서 안쪽 추론 상한 0.5초가 먼저 걸려 계약 2절 ①경로로 `RecognitionTimeout`·`TIMED_OUT`·자식 회수·다음 `prepare()` OFF.
  - 정리 확인: `assert_reaped`가 `alive` False와 `multiprocessing.active_children() == []`를 오류 직후와 `finally`의 `close()` 뒤 두 번 본다. 런타임 테스트는 `runtime.close()`와 `isolated.close()`를 모두 부른다(두 번째는 한 번짜리 종료라 무해).
  - 낮음 — 관찰: 여유 2초는 Windows spawn 비용용이며 성능 근거가 아니다(태스크 메모 그대로). 런타임 테스트는 호출자 대기(②경로)가 아니라 안쪽 상한(①경로)을 실제 spawn으로 확인한다. ②경로는 T2 unit이 스레드 가짜로 덮는다. AC-7 문구("런타임·`TimedRanker`와 함께 쓰면 `timed_out`")는 충족한다.
  - 낮음 — 잔여: T1 검토가 T3에 맡긴 `send_bytes` 무마감 위험은 실제 spawn 왕복·막힌 추론에서 막힘 없이 끝난 기록으로 확인됐다고 본다. 실제 재실행 확인은 spec-verify 몫이다.
- [x] COMMIT — 4cba5dc (`agent_scope.py --range 9004674..4cba5dc` rc=0, Task: 100-T3·Codex 트레일러 있음, 수정 파일 1개가 T3 `테스트:` 목록 안)
