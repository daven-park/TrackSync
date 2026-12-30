# 122 태스크

태스크는 T1 하나다. 설정 → 앱 lifespan → `finalize_source` → 기존 API까지 한 커밋으로 잇는다.

## 공통

- 기준: `c7948fc` 위 122 설계 커밋. 브랜치 `feature/song-suggestions`. spec 미결 사항 없음.
- 값·이름·문구·분기는 [contract.md](contract.md)를 그대로 복사한다. 093·095·100의 `recognition/candidates.py`·`runtime.py`·`isolation.py`는 고치지 않는다.
- **테스트는 합성만**: 가짜 순위기(테스트 파일 안의 작은 클래스, `model` 프로퍼티와 `rank`), `tmp_path`의 빈 오디오 파일·빈 번들 디렉터리, 가짜 `start_child`.
  실제 모델·번들·카탈로그·체크포인트·자식 프로세스 spawn·GPU·네트워크·`data/`·`.env`는 쓰지 않는다. 다운로드·설치·`uv sync` 금지.
- **새 의존성 없음**. `pyproject.toml`·`uv.lock`·`scripts/`·`frontend/`·`deploy/`·`db/models.py`·API 라우터·스키마는 고치지 않는다.
- `Any`·맨 컬렉션·`# type: ignore`·`cast` 금지. 도메인(`recognition`)은 `setlister.api`·`setlister.ingest`를 import하지 않는다.
- VERIFY: `uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q` — 백엔드 라인·브랜치 100%.
  Windows면 `PYTHONUTF8=1`. 커밋 훅 통과(`--no-verify` 금지). 프론트엔드·e2e는 돌리지 않는다(화면 무변경).
- 디스크 여유 500MB 미만이면 AGENTS.md 5절대로 멈춘다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1, AC-2, AC-3, AC-4, AC-5 | T1 |

## 태스크

### T1 앱 설정으로 켠 곡명 추천을 finalize에 연결한다

- 담당: Codex
- AC: AC-1, AC-2, AC-3, AC-4, AC-5
- 테스트: unit — tests/test_recognition_service.py / integration — tests/test_recognition_service_api.py
  - unit `tests/test_recognition_service.py` (`pytestmark = pytest.mark.unit`)
    - `test_open_returns_none_by_default_and_rejects_unknown_mode` — `{}`·`{MODE_ENV: "off"}`이면 None. `"autofill"`·`"SUGGEST"`는 `ValueError`(메시지에 `MODE_ENV`).
    - `test_open_suggest_gates_without_touching_child` — `suggest`에서 사용권 값이 없음·`"1"`·`"True"`이면 `rights_unconfirmed`, 사용권 `true` 둘에 번들 없음·없는 경로면 `bundle_missing`, 둘 다 맞고 `tmp_path` 디렉터리면 `pending`. 모든 경우 가짜 `start_child` 호출 0, `prepare()` 전.
    - `test_scripts_loaders_delegate_and_extend_path_once` — `monkeypatch.setitem(sys.modules, ...)`로 가짜 `recognition_bundle`·`local_recognition` 모듈을 넣고 `verify_bundle`·`load_bundle_ranker`가 같은 경로로 위임하는지, 두 번 불러도 `sys.path`에 `str(SCRIPTS_DIR)`가 한 번만 있는지(`monkeypatch.setattr(sys, "path", [...])`로 격리). `(SCRIPTS_DIR / "recognition_bundle.py").is_file()`.
    - `test_real_verify_rejects_empty_bundle` — 실제 `scripts/recognition_bundle.py`로 `verify_bundle(tmp_path)`가 `FileNotFoundError`를 던진다(번들 내용 없음, 다운로드 없음). `sys.path`는 `monkeypatch.setattr(sys, "path", list(sys.path))`로 격리한다.
    - `test_finalize_unchanged_when_runtime_absent_or_gated` — 런타임 None, `rights_unconfirmed` 런타임 각각에서 finalize의 `after_commit` 횟수 1, 추천 0, 순위기 호출 0, 작업 `done`, 오디오 디렉터리 삭제.
    - `test_finalize_saves_top3_per_candidate_without_naming` — `ready`가 될 런타임(`RecognitionRuntime(RuntimeConfig(mode=SUGGEST, bundle=tmp_path, 사용권 True), verify=lambda p: None, load=lambda p: FakeRanker())`)을 `pipeline.SONG_RECOGNITION`에 설치. 후보 2개에 가짜 순위기가 `[A, A, B, C, D]`를 돌려주면 후보마다 rank 1..3 = A, B, C. 제목·아티스트 None, method SEGMENT, confidence 그대로, 작업 `done`, 오디오 디렉터리 없음.
    - `test_ranker_runs_without_pending_writes` — 파일 SQLite(`tmp_path`)에서, 가짜 순위기의 `rank` 안에서 `session.new`·`dirty`·`deleted`가 비어 있고, 같은 파일에 `?timeout=0.1` 다른 엔진으로 쓰기 커밋이 성공한다.
    - `test_failures_do_not_block_finalization` — (a) 순위기 예외, (b) 첫 호출에서 `RecognitionTimeout`(→ 런타임 `timed_out`, 이후 후보는 순위기 호출 없음), (c) `load`가 예외(→ `load_failed`), (d) `pipeline.recognize_candidates`를 예외 던지는 함수로 바꾼 경우. 모두 작업 `done`·오디오 삭제. (d)는 경고 1건 `Song suggestions stopped for source <id>: RuntimeError`이고 로그에 `tmp_path` 문자열·예외 메시지가 없다.
    - `test_refinalize_keeps_three_and_preserves_confirmed` — 첫 finalize 뒤(`remove_source_dir`를 no-op으로 바꿈) 후보 하나를 `confirm_track_suggestion`으로 확정, `source.status = SEGMENTING`으로 되돌려 다시 finalize. 남은 제목 없는 후보마다 추천 3개(중복 없음), 확정 트랙의 제목과 `TrackCorrectionRecord`는 그대로.
    - `test_local_recognizer_takes_precedence` — `LOCAL_RECOGNIZER`와 서비스 런타임을 함께 설치하면 `LOCAL_RECOGNIZER`만 불리고 서비스 순위기는 0회.
  - integration `tests/test_recognition_service_api.py` (`pytestmark = pytest.mark.integration`)
    - `test_suggestions_from_finalize_are_listed_and_confirmable` — `tests/test_api_track_suggestions.py`처럼 in-memory DB·`get_db` override·세션 쿠키. 위 `ready` 런타임으로 finalize한 작업을 `GET /timeline/{job_id}`로 읽으면 그 후보의 `suggestions` 3개(rank 순), `POST /jobs/{id}/tracks/{track_id}/confirm-suggestion`(rank 2 id) 200이고 트랙 제목이 B.
    - `test_lifespan_installs_and_closes_runtime` — `tests/test_tracking_lifespan.py` `calls` 픽스처 방식(stub 분류기, 메모리 엔진, `DATA_ROOT`=tmp, 복구 함수 기록). 기본 환경이면 `pipeline.SONG_RECOGNITION is None`. `MODE_ENV=suggest`(사용권 없음)이면 `TestClient` 안에서 `status is rights_unconfirmed`, 설치가 `recover_on_startup`보다 먼저이고, 나간 뒤 `close()` 1회(`main.open_song_recognition`을 감싸 확인)와 `pipeline.SONG_RECOGNITION is None`.
- 수정 파일: src/setlister/recognition/service.py, src/setlister/ingest/pipeline.py, src/setlister/api/main.py
- 커밋: `feat(recognition): wire opt-in song suggestions into finalize`
- 메모:
  - RED: 새 테스트 파일이 `setlister.recognition.service` 없음(ModuleNotFoundError)으로 실패하는 것을 확인·보관한다. 그 뒤 GREEN 순서: service.py → pipeline.py → main.py.
  - pipeline.py: `from setlister.recognition.candidates import recognize_candidates`, `from setlister.recognition.runtime import RecognitionRuntime, RuntimeStatus`. `_suggest_songs`는 모듈 함수 하나로 두고 contract 3절 코드 그대로. 런타임이 없을 때 기존 코드 경로·순서(음량·알림·커밋·삭제)는 한 줄도 옮기지 않는다.
  - 기존 테스트(`test_local_recognition_pipeline.py`·`test_upload_pipeline.py`·`test_notifications.py`·`test_analysis_timing_resource.py`·`test_tracking_lifespan.py` 등)는 고치지 않고 그대로 통과해야 한다. 깨지면 멈추고 보고한다.
  - 테스트마다 `monkeypatch.setattr(pipeline, "SONG_RECOGNITION", ...)`로 설치해 전역이 새지 않게 한다. `ready` 런타임의 `TimedRanker` 대기 상한은 기본(30초)으로 두되 가짜 순위기는 즉시 돌아온다. 시간 초과 경우는 가짜 순위기가 `RecognitionTimeout`을 직접 던져 만든다(실제 대기 없음).
  - 추천 조회는 `list_track_suggestions`, 확정은 `confirm_track_suggestion`(unit)·기존 API(integration)를 쓴다. 이 함수들과 071 라우터는 바꾸지 않는다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT
