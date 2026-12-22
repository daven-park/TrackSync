# 095 태스크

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
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T2 창별 시간 상한을 넘기면 이후 추천을 끈다

- 담당: Codex
- AC: AC-4
- 테스트: unit — tests/test_recognition_runtime.py
  - `test_timed_ranker_passes_results_and_errors_through` — 상한 안에 끝나면 결과 리스트가 그대로다. 감싼 순위기의 `RuntimeError`도 그대로 전달된다. `model`은 감싼 값이다.
  - `test_timeout_trips_and_disables_runtime` — `threading.Event`로 막힌 가짜 순위기, `window_timeout_seconds=0.05`. 첫 `rank()`는 `RecognitionTimeout`, `on_timeout` 1회, 런타임 상태 `timed_out`, 경고 `Song recognition disabled: timed_out` 1회. 두 번째 `rank()`는 감싼 순위기를 부르지 않고 바로 `RecognitionTimeout`이다. 그 뒤 `prepare()`는 `(None, OFF 정책)`, 보고서 `model`은 그대로 남는다. 테스트 끝에 Event를 set해 스레드를 풀어 준다.
  - `test_timeout_counts_as_failed_in_recognize_candidates` — 093 `recognize_candidates`에 트립된 `TimedRanker`를 넘기면 해당 후보가 `SkipReason.FAILED`로 세어진다(메모리 SQLite, tests/test_recognition_candidates.py의 픽스처 방식을 복사).
- 수정 파일: src/setlister/recognition/runtime.py
- 커밋: `feat(recognition): bound each recognition window with a timeout`
- 메모: contract.md 2절. 실행자는 `concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="song-recognition")`를 `TimedRanker`가 가진다. 타임아웃 뒤 실행 중인 계산은 멈추지 않는다(취소하지 않는다). `ready` 상태에서 `prepare()`는 `TimedRanker(ranker, config.window_timeout_seconds, on_timeout)`를 돌려준다. 같은 런타임에서는 같은 `TimedRanker` 인스턴스를 재사용한다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T3 연구 순위 계산을 SongRanker로 감싸고 CPU 장치를 고를 수 있게 한다

- 담당: Codex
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
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT
