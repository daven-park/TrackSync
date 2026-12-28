# 128 태스크

공통 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && PYTHONUTF8=1 uv run pytest -q` (커버리지 100%).
Windows는 `PYTHONUTF8=1` 필수. `tests/test_live_tracking_activation.py`·`tests/test_outbox_requeue_open.py`가 전체 실행에서만 실패하면 단독 3번 통과 시 간헐로 본다.
`Any`·`# type: ignore`·`cast` 금지. 문서(`*.md`, `specs/`, `docs/`) 수정 금지. 새 의존성 금지.

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T4 |
| AC-5 | T5 |
| AC-6 | T1~T5 |
| AC-7 | T6 |

### T1 출처값 channel

- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_catalog_origin.py — `test_catalog_entry_accepts_channel_origin`, `test_extend_writes_a_known_origin`(build_bundle 결과 catalog.json의 새 항목이 `CatalogEntry`로 검증됨, 기존 `tests/test_recognition_extend.py`의 가짜 embed/fetch/decode 방식을 따른다); tests/test_catalog_build.py 285줄 기대값에 `"channel": 0`
- 수정 파일: src/setlister/catalog/models.py, tests/test_catalog_origin.py, tests/test_catalog_build.py
- 커밋: `feat(catalog): accept the channel origin`
- 메모: contract 1절. 멤버는 마지막에 더한다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T2 이름별 번들 해시 표

- 담당: Codex
- AC: AC-2
- 테스트: unit — tests/test_recognition_bundle_rules.py — `test_bundle_tables_pin_069_and_127`(값·순서·MappingProxyType, 127은 두 키만 다름), `test_verify_named_bundle_picks_the_table_by_name`(tmp에 `clews-127` 디렉터리, `BUNDLE_HASHES` monkeypatch), `test_unknown_bundle_name_is_rejected`(메시지 원문), `test_bundle_catalog_sha256`(None·""·모르는 이름 → None, `/opt/tracksync/recognition/clews-127` → 127 해시); tests/test_recognition_service.py 160줄을 `verify_named_bundle`로
- 수정 파일: src/setlister/recognition/bundle.py, src/setlister/recognition/service.py, tests/test_recognition_bundle_rules.py, tests/test_recognition_service.py
- 커밋: `feat(recognition): pin bundles by directory name`
- 메모: contract 2절 값 그대로. `SUGGESTION_CONFIDENCE`는 T4에서 더한다(이 태스크에서 넣지 말 것). 기존 `FILE_HASHES`·`verify_bundle`·`CATALOG_SHA256`은 바꾸지 않는다(연구 스크립트가 쓴다).
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T3 MLflow에 실제 번들의 catalog 해시

- 담당: Codex
- AC: AC-3
- 테스트: unit — tests/test_tracking_config.py — `test_catalog_sha256_defaults_to_none`(`load_tracking_config` 결과); tests/test_live_tracking_open.py — `test_install_fills_the_catalog_sha256_from_the_bundle`(환경값 없음 → None, `.../clews-127` → 127 해시, 모르는 이름 → None; 설치된 hooks의 config로 확인); tests/test_live_facts.py — 348줄 근처 기존 SUGGEST 테스트가 `catalog_sha256=` 키워드로 넘긴 값을 기록하는지, 키워드 없으면 None; tests/test_live_tracking_finished.py — `test_finished_passes_the_config_catalog_sha256`
- 수정 파일: src/setlister/tracking/config.py, src/setlister/pipeline/live_facts.py, src/setlister/pipeline/live_tracking.py, tests/test_tracking_config.py, tests/test_live_tracking_open.py, tests/live_tracking_fixtures.py, tests/test_live_facts.py, tests/test_live_tracking_finished.py
- 커밋: `feat(tracking): record the catalog hash of the bundle in use`
- 메모: contract 3절. `install_live_tracking`의 `LiveTracking(config, runtime=runtime).hooks()` 줄은 그대로 둔다. `live_facts.py`는 더 이상 `CATALOG_SHA256`을 import하지 않는다. **tracking 패키지는 recognition을 import하지 않는다**(`tests/test_recognition_facts.py` 규칙) — 채우는 곳은 pipeline/live_tracking.py다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T4 "확신 낮음" 기준 0.70

- 담당: Codex
- AC: AC-4
- 테스트: unit — tests/test_api_track_suggestions.py 136줄 parametrize를 `(None, False), (0.5, True), (0.69, True), (SUGGESTION_CONFIDENCE, False), (0.9, False)`로; tests/test_recognition_bundle_rules.py — `test_suggestion_confidence_is_070`(`== 0.70`, `THRESHOLD`는 그대로 0.5815728306770325)
- 수정 파일: src/setlister/recognition/bundle.py, src/setlister/api/schemas.py, tests/test_api_track_suggestions.py, tests/test_recognition_bundle_rules.py
- 커밋: `feat(api): flag suggestions under 0.70 as low confidence`
- 메모: contract 4절. 프론트엔드는 `lowConfidence`만 읽으므로 바꾸지 않는다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T5 배포: 최신 번들 선택과 이름 받는 설치

- 담당: Codex
- AC: AC-5
- 테스트: integration — tests/check_recognition_release.sh — contract 5절 "검사" 항목 전부(`bash tests/check_recognition_release.sh`가 `recognition release checks passed`)
- 수정 파일: deploy/compose.recognition.yaml, deploy/gcp/release-compose.sh, deploy/gcp/install-recognition-bundle.sh, tests/check_recognition_release.sh
- 커밋: `feat(deploy): select the newest installed recognition bundle`
- 메모: contract 5절. VERIFY는 공통 명령 + `bash tests/check_recognition_release.sh`(Git Bash, docker compose 필요). `tests/check_sqlite_release.sh`는 Windows Git Bash에서 `mkdir -m 0700` 때문에 원래 실패하므로 돌리지 않는다(Linux에서 Claude가 확인). `production` 가지·다른 오버레이는 건드리지 않는다.
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T6 Dev 설치·릴리스·확인

- 담당: Claude
- AC: AC-7
- 테스트: 수동 — 로컬에서 `clews-127`을 실제 로더로 읽기(`load_suggest_ranker`), Dev 백엔드 `ready`·환경값, 새 분석 1건, MLflow `recognition.catalog_sha256`
- 수정 파일: specs/128-dev-channel-bundle/spec.md, deploy/README.md
- 커밋: `docs(spec): record 128 Dev rollout`
- 메모: contract 6절. 운영 VM은 건드리지 않는다.
- [x] 로컬 로드 (2026-12-29: `load_suggest_ranker` 14.7초, OHAYO MY NIGHT 0.91·깊은 밤을 날아서 0.88 재현)
- [x] 설치·릴리스 (2026-12-29: 414dbc9 Dev 릴리스, 컨테이너 5개 healthy, health 200, 백엔드 `SETLISTER_RECOGNITION_BUNDLE=/opt/tracksync/recognition/clews-127`, 컨테이너 안 `verify_named_bundle` 통과·478곡)
- [ ] 확인·기록
