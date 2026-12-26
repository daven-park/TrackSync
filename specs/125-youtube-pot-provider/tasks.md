# 125 태스크

공통 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && PYTHONUTF8=1 uv run pytest -q` (커버리지 100%),
`bash tests/check_youtube_runtime.sh`, `bash tests/check_recognition_release.sh`.
주의: Windows에서는 `PYTHONUTF8=1`이 있어야 `tests/conftest.py`가 테스트 파일을 읽는다. `tests/test_live_tracking_activation.py`·`tests/test_outbox_requeue_open.py`가 전체 실행에서만 실패하면 단독으로 3번 돌려 통과하면 간헐로 본다.
`any`·`# type: ignore`·`cast` 금지. 문서(`*.md`, `specs/`, `docs/`)는 고치지 않는다.

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2, AC-3 | T2 |
| AC-4 | T1, T2 |
| AC-5 | T4 |

### T1 백엔드 이미지에 PO 토큰 플러그인을 해시 고정으로 설치한다

- 담당: Codex
- AC: AC-1, AC-4
- 테스트: tests/check_youtube_runtime.sh — contract 5절 첫 줄의 `grep -Fq` 추가(RED: Dockerfile 변경 전 실패)
- 수정 파일: deploy/backend.Dockerfile, tests/check_youtube_runtime.sh
- 커밋: `build(ingest): install the bgutil PO token plugin in the backend image`
- 메모: contract 1절. `tests/test_recognition_dependencies.py`가 Dockerfile의 `import yt_dlp_ejs, nnAudio, einops, omegaconf`를 정확히 1번 센다 — 문자열을 바꾸지 말 것. 로컬 Docker 데몬이 없어 이미지 빌드는 T4(Dev)에서 확인한다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T2 Dev 오버레이로 제공기를 붙인다

- 담당: Codex
- AC: AC-2, AC-3, AC-4
- 테스트: unit — tests/test_deploy_youtube_pot_overlay.py (contract 5절), tests/check_recognition_release.sh (contract 5절 마지막 항목)
  - `test_overlay_adds_only_the_provider_and_the_backend_config`, `test_provider_is_pinned_and_hardened`, `test_provider_healthcheck_pings_the_local_port`, `test_backend_waits_for_the_provider_and_mounts_the_config_read_only`, `test_config_points_yt_dlp_at_the_provider`, `test_overlay_has_no_substitutions`
- 수정 파일: deploy/compose.youtube-pot.yaml, deploy/yt-dlp-pot.conf, deploy/gcp/release-compose.sh, tests/test_deploy_youtube_pot_overlay.py, tests/check_recognition_release.sh
- 커밋: `feat(deploy): add the Dev PO token provider overlay`
- 메모: contract 2~4절 값을 그대로. 따라 할 테스트: tests/test_deploy_mlflow_overlay.py(단 `cast` 없이 TypedDict·isinstance로 좁힌다). `check_recognition_release.sh`는 Git Bash에서 돈다(기존 `cygpath` 처리 유지).
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T3 문서에 Dev 제공기 운영을 적는다

- 담당: Claude
- 수정 파일: deploy/README.md, specs/125-youtube-pot-provider/spec.md, specs/README.md

### T4 Dev에 배포하고 YouTube 분석으로 확인한다 (Dev, Claude)

- 담당: Claude
- AC: AC-5
- 123 T12와 같은 수동 릴리스. `pot` healthy·로그의 토큰 생성·사용자 YouTube 분석 1건. 실패하면 D1 검토 보고.
