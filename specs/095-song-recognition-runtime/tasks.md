# 095 태스크

상태: 완료 — 2026-12-23 spec-verify 통과(`206ec10..d4e91fe`, 백엔드 1~7단계, 1240 passed·100%, e2e 7 passed·1 skipped). 기록은 [spec.md](spec.md) "검증 기록". 실제 활성화 관문 1~4는 미충족이며 기본 OFF를 유지한다.

## 공통

- VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` — 백엔드 라인·브랜치 100%.
- 테스트 파일 맨 위에 `pytestmark = pytest.mark.unit`을 둔다. 번들은 `tmp_path` 아래 임시 디렉터리로 만들고, 순위기·검증·로드·clock은 테스트 안의 가짜를 쓴다.
  실제 번들, 모델, GPU, 네트워크, `data/`는 쓰지 않는다.
- `Any`·맨 컬렉션·`# type: ignore` 금지. 새 의존성 금지.
  `pipeline.py`, `db/`, `api/`, `pyproject.toml`, `uv.lock`, `tests/test_architecture.py`, 093 모듈(`candidates.py`)은 고치지 않는다.
- 세 태스크는 순서대로 한다. T1과 T2는 같은 파일을 고치므로 동시에 인계하지 않는다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1, AC-2, AC-3 | T1 |
| AC-4 | T2 |
| AC-5 | T3 |

### T1 권한·번들·로드 관문으로 순위기를 한 번만 준비한다

- 담당: Codex
- AC: AC-1, AC-2, AC-3
- 테스트: unit — tests/test_recognition_runtime.py
  - `test_default_config_is_off_and_never_touches_bundle` — `RuntimeConfig()`에서 상태 `off`, `prepare()`는 `(None, RecognitionPolicy())`이고 정책 `mode is OFF`, `top_k == 3`이다. 검증·로드 호출 0, 경고 로그 0, 보고서는 모든 측정값 None.
  - `test_missing_rights_or_bundle_stays_off` — parametrize: 체크포인트 사용권만 False, 카탈로그 사용권만 False → `rights_unconfirmed`. bundle None, 없는 경로, 파일 경로 → `bundle_missing`. 모두 검증·로드 호출 0, 경고 1회(메시지 `Song recognition disabled: <status>`).
  - `test_verify_or_load_failure_disables_only_suggestions` — 검증이 `ValueError("SHA-256 mismatch for C:/secret/path")`를 던지면 `bundle_invalid`, 로드 호출 0. 로드가 `ImportError("No module named nnAudio")`를 던지면 `load_failed`. 두 경우 순위기 None, 정책 OFF, `report().failure`는 `"ValueError"`/`"ImportError"`. caplog 전체 텍스트와 `report()` JSON에 `secret`·`nnAudio`·경로가 없다. 경고는 1회.
  - `test_ready_runtime_returns_suggest_policy_and_report` — 성공하면 상태 `ready`, 정책 SUGGEST·`top_k` 설정값, 순위기의 `model`이 가짜 값이다. clock `[1.0, 4.5]` → `load_seconds == 3.5`. `memory_bytes`를 주면 그 값, 주지 않으면 None. 경고 0.
  - `test_prepare_runs_once_across_threads_and_caches_failure` — `threading.Barrier`로 스레드 8개가 동시에 `prepare()`를 불러도 검증·로드가 각각 1회다. 로드 실패 런타임에서 `prepare()`를 두 번 불러도 로드는 1회다.
- 수정 파일: src/setlister/recognition/runtime.py
- 커밋: `feat(recognition): gate the suggestion runtime on rights and bundle`
- 메모:
  - contract.md 1절의 클래스·필드·상태 표·로그 문구를 그대로 복사한다. 2절 `TimedRanker`는 아직 만들지 않는다. T1에서는 `ready`일 때 감싸지 않은 순위기를 그대로 돌려준다(T2에서 감싼다).
  - `RecognitionMode`, `RecognitionPolicy`, `SongRanker`는 `setlister.recognition.candidates`에서 import한다. 새 패키지가 아니므로 `tests/test_architecture.py`는 바꾸지 않는다.
  - `PreparedRecognition`은 `typing.NamedTuple`. `RuntimeReport`는 `model_dump_json()`으로 직렬화해 검사한다.
  - 가짜 순위기는 `model` 프로퍼티와 `rank` 메서드를 가진 작은 클래스로 만든다.
- [x] RED — Codex: 5개 테스트 모두 `ModuleNotFoundError: setlister.recognition.runtime`으로 수집 실패
- [x] GREEN — Codex: 15 passed
- [x] VERIFY — Codex(구현자): ruff·format·mypy 통과, 전체 1222 passed·8 deselected·100.00%. Claude 독립 검토(2026-12-22, HEAD 47b6f8c, 구현 무변경): `uv run --no-sync`·`PYTHONUTF8=1`로 runtime·candidates 24 passed, runtime.py 라인 100·브랜치 14/14, ruff·format·mypy 통과. 전체 1222·100%는 Codex 기록을 근거로 받았다.
  - 계약 1절 대조: 클래스·필드·기본값(OFF, `top_k` 3, 30초), 상태 표 1~6, 로그 문구, `exc_info`·경로·메시지 미노출, 실패 캐시, `Lock` 안 1회 준비가 일치한다.
  - 계약보다 넓힌 처리(모두 "호출자에게 예외를 던지지 않는다" 안쪽): 번들 `is_dir()`의 `OSError` → `bundle_missing`, 순위기 `model` 조회 실패 → `load_failed`, clock·메모리 측정기 예외 → 해당 값 None. 각 분기는 테스트가 있다.
  - 남는 가장자리: `Exception`이 아닌 `BaseException`(KeyboardInterrupt 등)은 그대로 올라가고 상태는 `pending`으로 남아 다음 `prepare()`가 다시 시도한다. 계약이 `Exception`으로 정했으므로 결함은 아니다.
- [x] COMMIT — 47b6f8c (Claude 범위·계약 검토 통과, `agent_scope.py --range 206ec10..47b6f8c` rc=0, Task·Codex 트레일러 있음, 수정 파일 2개 모두 T1 목록 안)

### T2 호출자 대기 상한과 직렬 실행으로 막힌 추론을 격리한다

- 담당: Codex
- AC: AC-4
- 테스트: unit — tests/test_recognition_runtime.py
  - `test_timed_ranker_passes_results_and_errors_through` — 상한 안에 끝나면 결과 리스트가 그대로다. 감싼 순위기의 `RuntimeError`도 그대로 다시 던져진다. `model`은 감싼 값이고 `tripped`는 False, 끝난 뒤 `inference_running`은 False다.
  - `test_calls_run_one_at_a_time` — 가짜 순위기가 진입할 때 현재 동시 실행 수를 기록하고 짧게(0.02초) 멈춘다. 스레드 4개가 동시에 `rank()`를 불러도(`wait_seconds=5`) 최대 동시 실행 수는 1이고 네 결과가 모두 돌아온다.
  - `test_timeout_trips_once_across_concurrent_callers` — `threading.Event`로 막힌 가짜 순위기, `wait_seconds=0.05`. `threading.Barrier`로 스레드 4개가 동시에 `rank()`를 부른다.
    - 감싼 순위기 호출은 1회다.
    - 네 호출 모두 `RecognitionTimeout`을 받는다.
    - `on_timeout`은 1회, `tripped`는 True다.
    - 런타임과 함께 쓰면 상태가 `timed_out`이고, 경고 `Song recognition disabled: timed_out`이 1회 남는다. 경로·예외 메시지는 남지 않는다.
  - `test_tripped_ranker_starts_no_new_inference` — 트립 뒤 `rank()`는 감싼 순위기를 부르지 않고 바로 `RecognitionTimeout`이다. 막힌 추론이 남은 동안 `inference_running`은 True다. Event를 set하고 추론 스레드가 끝나면 False가 되지만 `tripped`는 True로 남고 호출 수는 계속 1이다. 그 뒤 `prepare()`는 `(None, OFF 정책)`이고 보고서 `model`은 그대로다.
  - `test_inference_thread_is_daemon_without_executor` — 막힌 추론 중에 이름이 `song-recognition`인 스레드를 `threading.enumerate()`에서 찾으면 `daemon`이 True다. `runtime.py` 소스에 `ThreadPoolExecutor`가 없다(`inspect.getsource`).
  - `test_timeout_counts_as_failed_in_recognize_candidates` — 093 `recognize_candidates`에 트립된 `TimedRanker`를 넘기면 해당 후보가 `SkipReason.FAILED`로 세어진다(메모리 SQLite, tests/test_recognition_candidates.py의 픽스처 방식을 복사).
- 수정 파일: src/setlister/recognition/runtime.py
- 커밋: `feat(recognition): bound caller waits and serialize recognition`
- 메모:
  - contract.md 2절 순서(1~4)를 그대로 구현한다. `concurrent.futures`는 쓰지 않는다. 실행 슬롯 `threading.Lock`, 트립 `threading.Lock`, 호출마다 `threading.Event`와 결과 칸 하나, `threading.Thread(daemon=True, name="song-recognition")`를 쓴다.
  - 마감은 `time.monotonic()` 하나로 잰다. 슬롯 대기와 결과 대기가 같은 마감을 나눠 쓴다.
  - 실행 중인 추론을 멈추거나 취소하려 하지 않는다. 슬롯은 추론 스레드의 `finally`에서만 놓는다.
  - `ready` 상태에서 `prepare()`는 `TimedRanker(ranker, config.window_timeout_seconds, on_timeout)`를 돌려준다. 같은 런타임에서는 같은 인스턴스를 재사용한다. T1의 `RuntimeConfig`·`RuntimeReport` 필드와 기본 OFF, 로그 비노출 규칙은 바꾸지 않는다.
  - 모든 테스트는 끝에서 Event를 set하고 추론 스레드를 `join(timeout=1)`해 남은 스레드가 없게 한다. 실제 시간은 0.05초 단위로 짧게 둔다.
- [x] RED — 부모 a177888의 runtime.py에는 `TimedRanker`·`RecognitionTimeout`이 없어(grep 0건) 새 테스트는 import에서 실패한다. Codex의 RED 로그 원문은 이 검토에서 보지 못했다.
- [x] GREEN — Claude 재실행: runtime 27 passed(계획 6개 + 단일 마감·마감 뒤 완료·트립 뒤 슬롯 획득·스레드 시작 실패 보강 테스트), runtime+candidates 36 passed.
- [x] VERIFY — Claude 독립 검토(2026-12-22, HEAD bdd0032, 구현 무변경). `uv run --no-sync`, `PYTHONUTF8=1`.
  - runtime·candidates 36 passed. runtime.py 라인 169/169, 브랜치 28/28. candidates.py 100%. ruff·format·mypy(94개 파일) 통과. runtime 테스트를 10번 반복해 모두 27 passed라 흔들림이 없었다. 전체 스위트 100%는 Codex 기록을 근거로 받았다.
  - 계약 2절 1~4 대조: 트립 확인 → 슬롯 `acquire(timeout=남은 시간)` → 트립 잠금 안에서 트립·마감을 다시 확인한 뒤 daemon `song-recognition` 스레드 시작 → 한 번만 트립과 `on_timeout`. 마감은 `time.monotonic()` 하나로 슬롯 대기와 결과 대기가 나눠 쓴다. 마감 뒤에 끝난 결과도 트립으로 처리한다. `concurrent.futures`는 쓰지 않는다. T1 필드, 기본 OFF, 로그 비노출 규칙은 바뀌지 않았다. `ready`에서 같은 `TimedRanker` 인스턴스를 돌려준다.
  - 이벤트로 조율한 합성 점검(scratchpad, 저장소 밖, 실제 모델·GPU·네트워크·포트 미사용):
    - 결과 대기가 시간을 넘긴 뒤에도 막힌 추론이 끝날 때까지 슬롯은 잡혀 있다. 감싼 순위기가 예외로 끝나면 `finally`에서 풀린다.
    - 트립되지 않은 상태에서 예외가 연속 2회 나도 슬롯은 풀린다.
    - 런타임과 호출자 6개가 동시에 시간을 넘겨도 6개 모두 `RecognitionTimeout`을 받는다. 감싼 순위기 호출 1회, 경고 1회, 보고서는 `timed_out`이고 `model`은 그대로다. 그 뒤 `prepare()`는 순위기 None을 준다. 추론이 끝난 뒤 다음 호출도 즉시 `RecognitionTimeout`이고 호출 수·경고 수는 그대로다.
  - 낮음 — 경합 관찰(결함 아님): A가 시작한 추론이 도는 동안 슬롯을 기다리던 B가 자기 마감을 넘겨 트립시키면, A의 추론이 A의 마감 안에 끝날 때 A는 결과를 받는다(합성 점검 P4: A `['ok']`, B `RecognitionTimeout`, 호출 1회). 계약은 트립 뒤 *새* 추론 금지와 마감을 넘긴 호출자의 timeout만 정하므로 맞는 동작이다. 4절 연결 때 이 결과를 저장할지는 A 쪽 정책으로 정하면 된다.
  - 낮음 — 이론상 가장자리: `Thread.start()`가 스레드를 띄운 뒤 시작 대기 중에 `KeyboardInterrupt` 같은 비동기 예외를 받으면 호출자의 `except`와 추론 스레드의 `finally`가 슬롯을 두 번 놓을 수 있다. 일반 `Exception` 경로(시작 실패)는 테스트로 막혀 있다. 고친다면 "스레드가 실제로 시작됐는지"를 시작 전에 둔 플래그로 확인해 해제를 한쪽에서만 하게 하는 정도다. T2를 막지 않는다.
  - 트립 상태는 대기 중인 호출자를 즉시 깨우지 않는다. 각자 자기 마감까지 슬롯을 기다린 뒤 빠져나간다. 계약 2절 "마감 뒤에는 모두 빠져나간다"와 일치한다.
- [x] COMMIT — bdd0032 (Claude 범위·계약 검토 통과, `agent_scope.py --range a177888..bdd0032` rc=0, Task: 095-T2·Codex 트레일러 있음, 수정 파일 2개 모두 T2 범위 안: runtime.py와 그 테스트)

### T3 연구 순위 계산을 SongRanker로 감싸고 CPU 장치를 고를 수 있게 한다

- 담당: Codex
- 상태: 완료(a3cfd82, Claude 독립 검토 통과, 2026-12-22)
- AC: AC-5
- 테스트: unit — tests/test_local_recognition_launcher.py, tests/test_raw_045_device.py
  - `test_bundle_song_ranker_returns_ranked_songs` — 기존 `test_frozen_recommender`의 임시 번들(`references.npz`, `catalog.json`)·가짜 ffmpeg·가짜 embed 구성을 재사용한다. `model == "clews_raw@045"`, 결과가 `RankedSong` 점수 내림차순 3개 이하, 무효한 길이면 `[]`.
  - `test_load_suggest_ranker_requests_cpu_embed` — `load_embed`를 monkeypatch해 받은 `device == "cpu"`를 확인하고, 반환값이 `BundleSongRanker`다.
  - 기존 `test_frozen_recognizer`, `test_frozen_recommender`, `test_experiment_directory`는 바꾸지 않고 통과해야 한다.
  - `tests/test_raw_045_device.py::test_cpu_device_skips_cuda_requirement` — `monkeypatch.syspath_prepend`로 scripts를 넣고 `raw_045_adapter.inference_device`를 가짜로 바꾼다. `resolve_device("cpu") == ("cpu", None)`이고 가짜가 불리지 않는다.
  - `tests/test_raw_045_device.py::test_cuda_device_still_required_by_default` — 가짜가 `("cpu", None)`을 돌려주면 `resolve_device("cuda")`가 `AssertionError`, `("cuda:0", "GTX 1080")`이면 그 값을 돌려준다.
- 수정 파일: scripts/local_recognition.py, scripts/raw_045_adapter.py
- 커밋: `feat(recognition): wrap the CLEWS ranker for CPU suggestions`
- 메모:
  - contract.md 3절. `_make_ranker`의 계산(ffmpeg 인자, 길이 가드 19.5~20.05, `song_scores(...)[:3]`, `normalized`)은 바꾸지 않는다. `RankedSong`·`SongRanker`는 `setlister.recognition.candidates`에서 import한다.
  - `raw_adapter`의 기본 `device="cuda"`를 지켜 연구 스크립트 `embed_045/056/062/066/069.py`의 동작을 그대로 둔다. 실제 모델 로드 경로(torch·omegaconf)는 테스트에서 부르지 않는다.
  - `scripts/`는 커버리지 대상이 아니지만 위 테스트가 새 분기를 모두 지나야 한다.
- [x] RED — Codex 기록: 새 테스트 5개(그중 `test_load_embed_forwards_device_to_raw_adapter`는 parametrize 2건)가 `6 failed`. 부모 ee16577에는 `BundleSongRanker`·`load_suggest_ranker`·`resolve_device`가 없다. RED 원문 출력은 이 검토에서 보지 못했다.
- [x] GREEN — Claude 재실행: launcher·device 9 passed(계획 5개 + 기존 3개 + `load_embed` 장치 전달 보강 1개의 parametrize 2건), runtime·candidates 포함 45 passed.
- [x] VERIFY — Claude 독립 검토(2026-12-22, HEAD a3cfd82, 구현 무변경). `uv run --no-sync`, `PYTHONUTF8=1`, 가짜 ffmpeg·embed·`inference_device`·`raw_adapter`만 사용.
  - 전체 기본 스위트 재실행: 1240 passed·8 deselected, 백엔드 라인·브랜치 100.00%(4615/4615, 910/910). Codex 기록(1240·100%)과 같다. 실행 시간은 Codex 74초, 이 검토 129초로 기계 부하 차이다. ruff check·format(변경 4개 파일)·mypy(94개 파일) 통과.
  - 계약 3절 대조: `_make_ranker` 본문(ffmpeg 인자, 길이 가드 19.5~20.05, `inference_lock`, `song_scores(...)[:3]`, `normalized`)은 diff 0행이다. `BundleSongRanker`는 그 결과를 `RankedSong`으로만 바꾸고 `model == "clews_raw@045"`다. `load_suggest_ranker`만 `device="cpu"`를 넘기고 번들 검증은 하지 않는다. `load_embed`·`raw_adapter` 기본값은 `"cuda"`이고 `main()`(`load_embed(bundle)`)과 `embed_045/056/062/066/069.py`(`raw_adapter(root)`)는 바뀌지 않아 CUDA 단언 경로 그대로다. `resolve_device("cuda")`는 기존 단언 문구를 유지한다. `src/`·연구 스크립트 diff 0.
  - 기존 고정 회귀 `test_frozen_recognizer`·`test_frozen_recommender`·`test_experiment_directory`는 바뀌지 않고 통과한다. 새 테스트는 19초·21초 창이 임베딩 전에 `[]`가 되는지(`embed` 1회)와 점수를 합성 벡터에서 직접 계산해 비교한다.
  - 새 분기 커버리지(scratchpad의 별도 coverage 설정, 저장소 설정 무변경): `local_recognition.py` 새 줄 모두 실행, 미실행은 기존 `main()`뿐. `raw_045_adapter.py`의 `resolve_device` 두 분기는 실행, `raw_adapter` 본문(torch 로드, `resolve_device` 호출, `.to(model_device)`)은 계획대로 테스트하지 않는다 — 실제 로드는 활성화 관문 2번 실측에서 확인한다.
  - 정적 확인(참고): `scripts/`는 mypy 대상이 아니다. 두 파일을 strict로 따로 검사하면 `local_recognition.py`는 오류 0이라 `BundleSongRanker`가 `SongRanker`를 만족한다. `raw_045_adapter.py`의 JsonValue 오류 5건은 ee16577에서도 같은 5건이라 T3과 무관하다.
  - 낮음 — 관찰(결함 아님): `resolve_device`의 CUDA 확인은 기존처럼 `assert`라 `python -O`에서는 빠진다. 기존 동작 유지가 계약이므로 그대로 둔다.
- [x] COMMIT — a3cfd82 (Claude 범위·계약 검토 통과, `agent_scope.py --range ee16577..a3cfd82` rc=0, Task: 095-T3·Codex 트레일러 있음, 수정 파일 4개 모두 T3 `테스트:`/`수정 파일:` 목록 안)
