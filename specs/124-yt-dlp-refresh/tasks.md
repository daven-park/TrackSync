# 124 태스크

공통 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` (커버리지 100%), `bash tests/check_youtube_runtime.sh`.

| AC | 태스크 |
|---|---|
| AC-1, AC-2, AC-3 | T1 |
| AC-4 | T2 |

### T1 yt-dlp 2026.12.12·yt-dlp-ejs 0.9.0으로 올린다

- 담당: Claude (루트 파일 `pyproject.toml`·`uv.lock`은 커밋 훅 범위로 Codex에게 줄 수 없다 — 123-T1과 같음)
- AC: AC-1, AC-2, AC-3
- 테스트: `tests/check_youtube_runtime.sh`의 ejs 고정 문자열을 `0.9.0`으로(RED: Dockerfile 변경 전 실패)
- 수정 파일: pyproject.toml, uv.lock, deploy/backend.Dockerfile, tests/check_youtube_runtime.sh
- 커밋: `build(ingest): refresh yt-dlp for the YouTube bot check`
- [x] RED
- [x] GREEN
- [x] VERIFY
- [x] COMMIT

### T2 Dev에서 YouTube 분석이 오디오를 받는지 확인한다 (Dev, Claude)

- 담당: Claude
- AC: AC-4
- 123 T12 수동 릴리스와 같은 방법으로 갱신 후보를 Dev에 올리고 사용자가 YouTube 분석 1건을 요청한다.
