# 123 태스크

T2~T8은 Codex가 하나씩, T1(의존성)·T9(문서)·T10(실제 번들 일치)은 Claude, T11·T12는 Claude가 Dev에서 **사용자 승인 뒤** 한다.
T1이 Claude인 이유: 커밋 훅 `scripts/agent_scope.py`의 경로 규칙(`PATH_TOKEN`)이 `/`가 없는 루트 파일(`pyproject.toml`·`uv.lock`)을 범위로 표현하지 못한다.

## 공통

- 기준: `c25e62a` 위 123 설계 커밋. 브랜치 `feature/song-suggestions`. spec 미결 사항 없음.
- 값·이름·문구·분기는 [contract.md](contract.md)를 그대로 복사한다. 범위에 적지 않은 093·095·100·102·109·122 코드는 고치지 않는다.
- **테스트는 합성만**: 가짜 순위기·가짜 Sony 모델 코드(`tmp_path`에 쓴 작은 `models/clews.py`)·`torch.save`로 만든 작은 체크포인트·가짜 ffmpeg 실행기·`tmp_path` SQLite.
  실제 CLEWS 번들(`E:/TrackSync/...`)·GPU·네트워크·Dev·`data/`·`.env`는 쓰지 않는다. 다운로드·설치는 **T1(Claude)의 `uv lock`/`uv sync`만** 허용한다. Codex 태스크는 T1이 만든 환경(`uv run --no-sync`)을 쓴다.
- `Any`·맨 컬렉션·`# type: ignore`·`cast` 금지(TS `any`·`@ts-ignore` 금지). 도메인(`recognition`·`tracklist`·`db`)은 `setlister.api`를 import하지 않는다.
- 백엔드 VERIFY: `uv run --no-sync ruff check . && uv run --no-sync ruff format --check . && uv run --no-sync mypy && uv run --no-sync pytest -q` — 라인·브랜치 100%.
  Windows면 `PYTHONUTF8=1`. 커밋 훅 통과(`--no-verify` 금지).
- 프런트 VERIFY(T6만): `frontend/`에서 `pnpm lint && pnpm typecheck && pnpm test`(라인·브랜치·함수·구문 100%).
- 디스크 여유 500MB 미만이면 AGENTS.md 5절대로 멈춘다.

| 수용 기준 | 태스크 |
| --- | --- |
| AC-1 | T1(Claude) |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T10(실측, Claude) |
| AC-5 | T4 |
| AC-6 | T5 |
| AC-7 | T6 |
| AC-8 | T7 |
| AC-9 | T8, T11 |
| AC-10 | T11, T12 |

## 태스크

### T1 CLEWS 실행 의존성을 ml 그룹에 고정하고 Dev 이미지에서 import를 확인한다

- 담당: Claude
- AC: AC-1
- 테스트: unit — tests/test_recognition_dependencies.py
  - `test_ml_group_pins_research_versions` — `ml` 그룹 마지막 세 항목이 `["nnAudio==0.3.3", "einops==0.8.0", "omegaconf==2.3.0"]`.
  - `test_installed_versions_match_pins` — `importlib.metadata.version`이 세 값과 같다.
  - `test_backend_image_imports_clews_dependencies` — Dockerfile의 `uv sync` 줄은 그대로(`--no-default-groups --group ml --no-install-project` 1번), `import yt_dlp_ejs, nnAudio, einops, omegaconf` 1번.
- 수정 파일: pyproject.toml, uv.lock, deploy/backend.Dockerfile
- 커밋: `build(recognition): pin the CLEWS runtime dependencies`
- 메모:
  - 처음 설계(별도 `recognition` 그룹)는 `test_ml_libraries_live_in_the_ml_dependency_group`(기본 그룹 고정)과 충돌해 `ml` 그룹으로 바꿨다(contract 1절).
  - `uv lock --upgrade` 금지. 로컬 Docker 데몬이 없으면 이미지 import 확인은 Dev 릴리스 빌드(T12)에서 한다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T2 번들 검증 규칙을 패키지로 옮긴다

- 담당: Codex
- AC: AC-2
- 테스트: unit — tests/test_recognition_bundle_rules.py
  - `test_constants_match_research_values` — `THRESHOLD`·`MODEL_COMMIT`·`MODEL_ID == "clews_raw@045"`·`FILE_HASHES` 8개 키 순서·`CATALOG_SHA256 == FILE_HASHES["catalog.json"]`. 값은 contract 2절(=연구 파일 기존 값).
  - `test_verify_accepts_matching_bundle` — `tmp_path`에 8개 파일을 쓰고 `monkeypatch.setattr(bundle, "FILE_HASHES", MappingProxyType({...실제 해시}))` 뒤 통과.
  - `test_verify_rejects_mismatch_missing_and_extra_code` — 한 파일 내용 변경 → `ValueError("SHA-256 mismatch for <이름>")`, 한 파일 삭제 → `FileNotFoundError`, `code/lib/__pycache__/x.pyc` 추가 → `ValueError`(메시지에 `Unexpected files in the model code`와 그 경로).
  - `test_verify_uses_given_hashes` — `verify_bundle(root, {"a.bin": <해시>})`는 그 목록만 검사한다(`FILE_HASHES`의 다른 파일이 없어도 통과). `hashes=None`이면 호출 시점의 `bundle.FILE_HASHES`를 쓴다(monkeypatch로 확인).
  - `test_research_script_reexports_package_objects` — `from scripts import recognition_bundle as research`(기존 테스트와 같은 import)의 `FILE_HASHES is bundle.FILE_HASHES`, `THRESHOLD`·`MODEL_COMMIT` 같음. `monkeypatch.setattr(research, "FILE_HASHES", {"ref.npz": <해시>})` 뒤 `research.verify_bundle(root)`가 그 목록으로 검사한다(contract 2절 래퍼).
- 수정 파일: src/setlister/recognition/bundle.py, scripts/recognition_bundle.py
- 커밋: `refactor(recognition): move bundle verification into the package`
- 메모:
  - 기존 `tests/test_recognition_bundle.py`·`tests/test_local_recognition_*.py`는 고치지 않고 통과해야 한다. 깨지면 멈추고 보고한다.
  - `FILE_HASHES`는 `Mapping[str, str]` 표기 + `MappingProxyType`. `scripts/recognition_bundle.py`의 `publish_bundle`·`main`은 그대로.
  - `scripts/`는 mypy 대상이 아닐 수 있다. ruff는 통과해야 한다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T3 CLEWS 순위기를 패키지로 옮기고 서비스가 scripts 없이 쓰게 한다

- 담당: Codex
- AC: AC-3
- 테스트: unit — tests/test_recognition_clews.py, tests/test_recognition_service.py
  - `tests/test_recognition_clews.py` (`pytestmark = pytest.mark.unit`)
    - 픽스처 `fake_bundle(tmp_path)`: `model/configuration.yaml`(`data: {samplerate: 16000}`, `model: {dim: 1024}`), `code/models/clews.py`(작은 `torch.nn.Module` `Model(conf, sr)`: 학습 가능한 스칼라 하나, `forward(x, shingle_len, shingle_hop)`가 `(1, 1024)` 텐서를 돌려줌), `code/models/__init__.py` 없이도 import되는지는 연구 코드와 같게(필요하면 빈 파일),
      `torch.save({"model": model.state_dict()}, model/checkpoint_best.ckpt)`, `references.npz`(`raw` (4,1024) float32, `ids` 4개: 곡 3개, 한 곡은 2번), `catalog.json`(`entries` 3곡, `CatalogEntry` 필드 그대로).
      **모듈 이름 충돌 방지**: 테스트마다 `monkeypatch.setattr(sys, "path", list(sys.path))`와 `monkeypatch.delitem(sys.modules, "models.clews", raising=False)`, `"models"`도 같이.
    - `test_normalized_scales_rows_and_rejects_bad_input` — 행 노름 1, 0 행은 0 유지, 1차원·빈 배열·NaN은 `ValueError`(contract 3절 문구).
    - `test_load_embed_returns_one_vector_per_window_on_cpu` — 1초 사인 wav(soundfile, 16 kHz)에서 `(1, 1024)` float32, 두 창이면 `(2, 1024)`. 호출 뒤 `sys.dont_write_bytecode`가 원래 값이고 `str(bundle/"code")`가 `sys.path`에 한 번만 있다(두 번 불러도). `code/` 아래 `.pyc`가 생기지 않는다.
    - `test_load_embed_rejects_bad_checkpoint_and_output` — `state["model"]`이 dict 아님 → `TypeError("CLEWS checkpoint has no model weights")`, 모델이 텐서 아닌 값 → `TypeError("official CLEWS did not return a tensor")`, 모양 `(1, 8)` → `ValueError("CLEWS returned an unexpected embedding")`, 빈 창 → `ValueError("empty CLEWS window")`.
    - `test_rank_returns_top3_scores_descending` — 가짜 `run`(명령의 마지막 인자 경로에 20.0초 22050 Hz 무음 wav를 씀, 받은 명령을 기록)과 가짜 `embed`(레퍼런스 한 행과 같은 벡터)로 `rank`가 곡 3개를 점수 내림차순으로, 1등 점수 `pytest.approx(1.0)`. 기록된 ffmpeg 명령이 contract 3절 목록과 같다(`-ss str(start)`, `-t "20.0"`).
    - `test_rank_returns_empty_for_bad_window_or_vector` — 길이 19.0초 wav → `[]`(embed 호출 0), embed가 모양 `(1, 8)`·NaN·전부 0 → `[]`.
    - `test_model_id_and_load_suggest_ranker` — `ClewsSongRanker(...).model == MODEL_ID`. `monkeypatch.setattr(clews, "load_embed", fake)` 뒤 `load_suggest_ranker(bundle)`이 `ClewsSongRanker`이고 fake가 그 경로로 한 번 불림.
    - `test_run_ffmpeg_raises_on_failure` — `run_ffmpeg([sys.executable, "-c", "import sys; sys.exit(3)"])`가 `subprocess.CalledProcessError`.
  - `tests/test_recognition_service.py`: `test_scripts_loaders_delegate_and_extend_path_once`·`test_real_verify_rejects_empty_bundle`를 지우고
    `test_service_uses_package_loaders` — `service.verify_bundle is bundle.verify_bundle`, `monkeypatch.setattr(clews, "load_suggest_ranker", fake)` 뒤 `service.load_bundle_ranker(path)`가 fake 결과를 그대로 돌려주고 같은 경로로 한 번 부름, `not hasattr(service, "SCRIPTS_DIR")`로 바꾼다. 나머지 122 테스트는 그대로 통과해야 한다.
  - `tests/test_recognition_clews.py`에 `test_song_scores_takes_best_reference_per_song` — 한 곡에 레퍼런스 2개일 때 큰 값, 동점이면 `song_id` 오름차순.
- 수정 파일: src/setlister/recognition/clews.py, src/setlister/recognition/service.py
- 커밋: `feat(recognition): run CLEWS suggestions from the package`
- 메모:
  - 옮길 원본: `scripts/local_recognition.py:47-120`(`_make_ranker`·`BundleSongRanker`), `scripts/raw_045_adapter.py:25-70`(`raw_adapter` CPU 경로만), `scripts/spike_033.py:325-331`(`normalized`).
    `resolve_device`·CUDA·`Adapter`·`SonyConfig`·`model-plan.json`·`read_json`은 옮기지 않는다. 설정은 `OmegaConf.to_container` 결과에서 `data.samplerate`·`model`만 꺼내되, 모양 확인은 작은 pydantic 모델(예: `_SonyData(samplerate: int)`, `_SonyConfig(data, model: dict[str, JsonValue])`)로 한다.
  - torch·librosa·omegaconf·soundfile import는 `load_embed` 안에서만. `numpy`는 clews.py 최상위 가능하지만 service.py는 clews를 함수 안에서만 import한다(contract 4절).
  - recognition은 `setlister.pipeline`을 import하지 않는다. `song_scores`는 clews.py 안에 둔다(contract 3절 5번).
  - `scripts/`는 고치지 않는다(연구 경로 보존, contract 3절 마지막 항목). 실제 번들 대조는 T10에서 Claude가 한다.
  - mypy: torch 타입이 있다. `module.Model`은 `importlib.import_module` 결과라 `object` 취급 — `getattr` 결과를 `Callable[..., torch.nn.Module]`로 좁히는 `isinstance`/`callable` 검사로 처리하고 `cast`·`Any`를 쓰지 않는다. 막히면 멈추고 보고한다.
  - 테스트용 가짜 Sony 코드는 `tmp_path`에 문자열로 쓴다(저장소에 파일을 추가하지 않는다).
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T4 기존 DB를 지우지 않고 추천 점수 칸을 더한다

- 담당: Codex
- AC: AC-5
- 테스트: integration — tests/test_db_upgrade.py
  - `test_adds_missing_score_column_and_keeps_rows` — `tmp_path` 파일 SQLite에 옛 모양 `track_song_suggestions`(id, track_id, song_id, title, artist, rank; `score` 없음)를 원시 SQL로 만들고 한 행 삽입. `add_missing_columns(engine)`이 `["track_song_suggestions.score"]`, 칸 타입 REAL·NULL 허용, 기존 행 score NULL·다른 값 보존.
  - `test_second_run_and_missing_table_change_nothing` — 다시 부르면 `[]`. 표가 없는 빈 DB에서도 `[]`이고 표를 만들지 않는다.
  - `test_lifespan_upgrades_before_serving` — `tests/test_tracking_lifespan.py`의 `calls` 픽스처 방식으로 `main.add_missing_columns`를 감싸 `create_all` 뒤·`recover_on_startup` 앞에 한 번 불리는지, 추가가 있으면 `Added columns: track_song_suggestions.score` info 로그.
  - `test_orm_reads_and_writes_score` — 새 모델로 `TrackSuggestionRecord(score=0.5)` 저장·조회.
- 수정 파일: src/setlister/db/upgrade.py, src/setlister/db/models.py, src/setlister/api/main.py
- 커밋: `feat(db): add the suggestion score column on startup`
- 메모:
  - contract 5.1 그대로. `inspect(engine).has_table`·`get_columns` 사용. SQL은 `text(f"ALTER TABLE {table} ADD COLUMN {column} {sql_type}")`(상수만).
  - `main.py`의 logger가 없으면 `logging.getLogger(__name__)`을 쓴다. 기존 lifespan 순서(122 설치·복구·추적)는 그대로.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T5 추천 점수를 저장하고 타임라인 API로 내보낸다

- 담당: Codex
- AC: AC-6
- 테스트: unit — tests/test_recognition_candidates.py / integration — tests/test_api_track_suggestions.py
  - unit `test_suggestions_store_ranker_scores` (test_recognition_candidates.py에 추가) — 가짜 순위기가 `[A 0.9, A 0.8, B 0.7, C 0.5, D 0.4]`이면 rank 1..3 = A 0.9, B 0.7, C 0.5(중복 곡은 첫 점수).
  - unit `test_save_rejects_mismatched_scores` — `save_track_suggestions(..., songs 2개, scores 1개)`가 `ValueError("scores must match songs")`. `scores=None`이면 score NULL.
  - integration `test_timeline_suggestions_carry_score_and_low_confidence` (test_api_track_suggestions.py에 추가) — 점수 0.9·0.7·0.5로 저장한 후보의 `GET /timeline/{job_id}` `suggestions[]`가 `score` 그대로, `lowConfidence`는 0.5만 `true`. score NULL 행은 `"score": null, "lowConfidence": false`(키 존재).
- 수정 파일: src/setlister/recognition/candidates.py, src/setlister/tracklist/service.py, src/setlister/api/schemas.py
- 커밋: `feat(recognition): keep suggestion scores and flag low confidence`
- 메모:
  - contract 5.2·5.3. `THRESHOLD`는 `setlister.recognition.bundle`에서 import(api → recognition은 허용).
  - 기존 테스트의 응답 비교가 `{"id","title","artist"}` 정확 일치라 깨지면, 그 기대값에 `"score": None, "lowConfidence": False`를 더하는 것만 허용한다(다른 변경 금지). 그런 파일은 보고서에 적는다. 그 파일 경로가 훅 범위 밖이면 멈추고 보고한다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T6 결과 화면 추천에 점수와 확신 낮음을 보인다

- 담당: Codex
- AC: AC-7
- 테스트: unit — frontend/src/lib/tracks.test.ts, frontend/src/components/track-list.test.tsx
  - tracks.test.ts `accepts suggestion score and lowConfidence` — `score` 없음·`null`·0.72와 `lowConfidence` 없음·true는 받고, `score: "0.7"`·`Infinity`·`lowConfidence: "yes"`는 트랙 전체가 거절된다(기존 `isTrack` 규칙대로).
  - track-list.test.tsx `shows suggestion score and low confidence` — 점수 0.7234 → 텍스트 `점수 0.72`, `lowConfidence: true`·0.41 → `점수 0.41 · 확신 낮음`과 그 항목 제목 span에 `opacity-60`. 점수 없는 항목은 `점수` 텍스트 없음.
  - 기존 추천 테스트(`추천 곡 N개`, 라디오, `선택한 곡 확정`, 오류 문구)는 그대로 통과.
- 수정 파일: frontend/src/lib/tracks.ts, frontend/src/components/track-list.tsx
- 커밋: `feat(results): show suggestion scores and low confidence`
- 메모: contract 6절 그대로. 색 토큰은 기존 `text-on-surface-variant`만 쓴다. 정렬 변경 없음.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T7 분석마다 추천 모드와 런타임 상태를 실시간 MLflow 사실에 싣는다

- 담당: Codex
- AC: AC-8
- 테스트: unit — tests/test_recognition_candidates.py, tests/test_recognition_service.py, tests/test_live_facts.py
  - test_recognition_candidates.py `test_combine_stats_sums_suggest_and_falls_back_to_off` — 빈 목록 → OFF(candidates=인자, top_k=인자, ranked 0, skipped `{}`, window None). SUGGEST 2개(+OFF 1개 섞임) → 합·세 키 skipped·window 이어 붙임·model 첫 값.
  - test_recognition_service.py `test_finalize_records_recognition_for_timer` — `AnalysisTimer()`를 넘겨 finalize: (a) 런타임 None → `timing().recognition_stats.mode is OFF`, candidates=후보 수, runtime None; (b) `rights_unconfirmed` 런타임 → OFF + report status `rights_unconfirmed`; (c) `ready` 가짜 순위기(후보 2개) → SUGGEST, ranked 2, suggestions_saved 6, report `ready`; (d) `load` 예외 → OFF + `load_failed`. 모두 작업 `done`·오디오 삭제. `LOCAL_RECOGNIZER` 설치 시 `recognition_stats is None`.
  - test_recognition_service.py `test_recording_failure_does_not_block_finalize` — `AnalysisTimer._recognition`을 예외 던지게 바꿔도(측정기 내부 보호 확인용으로 `_lock`을 깨진 객체로) 작업 `done`. 측정기 규칙상 예외가 밖으로 나오지 않음을 확인.
  - test_live_facts.py `test_live_facts_carry_recognition` — `AnalysisTiming(recognition_stats=SUGGEST 통계, recognition_runtime=ready 보고)`이면 `facts.recognition.mode == "suggest"`, `model == "clews_raw@045"`, `catalog_sha256 == CATALOG_SHA256`, `runtime.status == "ready"`. OFF 통계 + `load_failed` 보고 → `mode == "off"`, `catalog_sha256 is None`, `runtime.status == "load_failed"`. 통계 None → `recognition is None`.
- 수정 파일: src/setlister/ingest/pipeline.py, src/setlister/pipeline/live_facts.py, src/setlister/recognition/candidates.py
- 커밋: `feat(tracking): record song suggestion mode and runtime per analysis`
- 메모:
  - contract 7절 표 그대로. `AnalysisTiming`은 frozen·extra forbid라 두 필드를 선언에 더한다. `RuntimeReport`·`RecognitionStats`는 이미 recognition에서 import 가능.
  - `_recognition`은 기존 `_record_time`처럼 `try/except Exception`으로 자기 실패를 삼키고 `logger.warning`(클래스 이름만).
  - 기존 `test_analysis_timing*.py`·`test_live_facts.py`·`test_tracking_*`는 그대로 통과해야 한다. `AnalysisTiming()` 기본값 비교가 깨지면 멈추고 보고한다.
  - 예외 하나: `tests/test_live_facts.py::test_module_imports_and_dependency_direction`의 정확 일치 import 집합에 `setlister.pipeline.recognition_facts`·`setlister.recognition.bundle`·`setlister.recognition.candidates` 세 개를 **더하는 것만** 허용한다(pipeline→recognition·pipeline→pipeline은 허용된 방향, 2026-12-26 T7 STOPPED). 다른 기대값은 바꾸지 않는다.
  - `ingest`는 `setlister.pipeline`·`setlister.tracking`을 import하지 않는다(사실 변환은 `live_facts`에서).
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T8 Dev 추천 오버레이와 번들 설치 스크립트를 만든다

- 담당: Codex
- AC: AC-9
- 테스트: tests/check_recognition_release.sh
  - contract 8절 (a)~(d). `tests/check_sqlite_release.sh`의 환경 변수·`render()`·`systemd-creds` 가짜 함수를 그대로 따라 한다. Docker CLI(`docker compose config`)만 쓰고 컨테이너는 띄우지 않는다.
  - (d)는 `INSTALL_OWNER=` 빈 값으로 실행, 해시가 틀린 스테이징 → 종료 코드 1이고 `recognition/clews-069`·`.clews-069.new`가 남지 않음.
  - 추가로 (e) 올바른 해시의 가짜 스테이징은 만들 수 없으므로(실제 2.3GB 파일 필요) 성공 경로는 테스트하지 않는다 — 대신 `bash -n`과 `shellcheck`(있으면)로 문법을 확인한다.
- 수정 파일: deploy/compose.recognition.yaml, deploy/gcp/release-compose.sh, deploy/gcp/install-recognition-bundle.sh, tests/check_recognition_release.sh
- 커밋: `feat(deploy): add the Dev song suggestion overlay and bundle installer`
- 메모:
  - `tests/check_sqlite_release.sh`가 계속 통과해야 한다(`test` 렌더에 번들 디렉터리가 없으므로 오버레이가 붙지 않는다).
  - 설치 스크립트 해시 목록은 contract 2절과 같은 8줄(`sha256sum` 형식 `<hash>  <path>`). `set -euo pipefail`. 인자가 없거나 디렉터리가 아니면 종료 2.
  - Windows에서 Docker가 없으면 테스트 실행 결과를 보고서에 "미실행(Docker 없음)"으로 적고 `bash -n`만 돌린다. Claude가 검토 때 실행한다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T9 배포 문서를 고친다

- 담당: Claude
- AC: AC-9
- 수정 파일: deploy/README.md, specs/123-dev-song-suggestions/spec.md
- 커밋: `docs(deploy): document Dev song suggestions`
- 내용: "Dev 곡명 추천" 절(번들 업로드·설치·켜기·롤백·실측 기준), 운영은 OFF 유지.

### T10 패키지 경로와 연구 경로의 실제 번들 일치를 확인한다 (로컬, Claude)

- 담당: Claude
- AC: AC-4
- 방법: `.agent-reports/123-equivalence/`의 일회용 스크립트(커밋하지 않음). 로컬 번들을 `__pycache__` 없이 스크래치에 복사해 `verify_bundle` 통과 확인 →
  같은 합성 20초 wav(사인·백색소음 각 1)와 069 복구 클립 2개(`E:/TrackSync/experiments/lyrics-comparison-inputs/`)에서 패키지 `ClewsSongRanker`와 연구 `local_recognition.BundleSongRanker(load_embed(cpu))`의 Top 3 ID·점수 비교.
- 결과는 spec 검증 기록에 옮긴다.

### T11 번들을 GCS 경유로 Dev에 설치한다 (Dev, Claude, 사용자 승인 뒤)

- 담당: Claude
- AC: AC-9, AC-10
- contract 9절. 버킷 생성·업로드·VM 반입·`install-recognition-bundle.sh`. 각 외부 작업 직전에 승인.

### T12 Dev 실측 후 켜고 스모크한다 (Dev, Claude, 사용자 승인 뒤)

- 담당: Claude
- AC: AC-10
- contract 9절 실측 기준. 기준 통과 시 릴리스 적용 → YouTube 분석 1건 → 추천·점수·확정·MLflow Run 확인 → 롤백 리허설 → spec-verify.
