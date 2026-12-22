# 100 태스크

상태: 계획 — 구현 전. 기준 095 검증 HEAD `4d6d220`. 계약은 [contract.md](contract.md).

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

### T2 런타임이 자식 시간 초과로 트립하고 자식을 한 번 놓아 준다

- 담당: Codex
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

### T3 실제 spawn 자식으로 막힌 추론·로드·사망을 회수한다

- 담당: Codex
- AC: AC-7
- 의존: T1, T2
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
