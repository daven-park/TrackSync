# 136 태스크

공통 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && PYTHONUTF8=1 uv run pytest -q` (커버리지 100%).
Windows는 `PYTHONUTF8=1` 필수. `Any`·`# type: ignore`·`cast` 금지. 문서(`*.md`, `specs/`, `docs/`) 수정 금지. 새 의존성 금지.
테스트에서 실제로 기다리지 않는다: 조회는 `sleep=` 주입, 다운로드는 `time.sleep`을 patch하거나 `pipeline.DOWNLOAD_BACKOFF_SECONDS`를 monkeypatch한다.

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-5 | T1 |
| AC-2 | T2 |
| AC-3 | T2 |
| AC-4 | T2 |
| AC-6 | T3 |
| AC-9 | T1~T3 |
| AC-7 | T1~T3 |
| AC-8 | T4 |

### T1 봇 확인을 판정하고 다운로드에서 재시도 대상으로 만든다

- 담당: Codex
- AC: AC-1, AC-5, AC-9(쿨다운 객체)
- 테스트: unit — tests/test_youtube_failure_category.py — `test_is_bot_check_matches_only_the_sign_in_prompt`(AC-1의 입력·기대값 원문, `failure_category` 값이 그대로인지도); unit — tests/test_youtube_download.py — `test_download_bot_check_is_a_transient_bot_check_error`(가짜 `subprocess.run`이 `returncode=1, stderr="ERROR: Sign in to confirm you’re not a bot"` → `BotCheckError`, `isinstance(…, TransientError)`, 메시지 `"yt-dlp failed to download: access"`), `test_bot_check_cooldown_blocks_retries_for_ten_minutes`(가짜 clock: 처음 True → `exhausted()` 뒤 599초 False → 600초 True)
- 수정 파일: src/setlister/ingest/youtube.py
- 커밋: `feat(ingest): treat the YouTube bot check as a transient download failure`
- 메모: contract 1절. 기존 테스트 `test_safe_youtube_diagnostics`(117~118줄 `("Sign in to confirm", "access")`)가 다운로드 오류 종류를 `RuntimeError`로 기대하면 그 경우만 `BotCheckError`로 바꾼다 — 메시지·로그에 원문이 없다는 검사는 그대로 둔다. `tests/check_youtube_runtime.sh`의 분류 기대(`access`)는 바꾸지 않는다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T2 링크 조회가 봇 확인이면 5초·10초 뒤 다시 시도한다

- 담당: Codex
- AC: AC-2, AC-3, AC-4
- 테스트: unit — tests/test_youtube_download.py(기존 테스트만 조정, 아래) ; unit — tests/test_size_check.py — `test_probe_retries_the_bot_check_then_succeeds`(봇 확인 2번 → 성공 JSON: `subprocess.run` 3번, 기록한 `sleep` 인자 `[5.0, 10.0]`, 경고 `"YouTube lookup: access, retry 2/3 in 5s"`·`"… retry 3/3 in 10s"`, 결과 값), `test_probe_gives_up_after_three_bot_checks`(3번 → `YoutubeProbeError` 메시지 원문, sleep 2번), `test_probe_does_not_retry_other_failures`(parametrize `"HTTP Error 403"`, `"HTTP Error 429"`, `"video unavailable"` → 1번 호출·sleep 없음), `test_probe_skips_retries_during_the_cooldown`(3번 봇 확인으로 쿨다운이 걸린 뒤 다시 조회 → 1번 호출·sleep 없음. 테스트마다 `monkeypatch.setattr(size_check, "BOT_CHECK_COOLDOWN", BotCheckCooldown(clock=…))`처럼 새 객체를 쓴다)
- 수정 파일: src/setlister/ingest/size_check.py
- 기존 테스트 변경: tests/test_youtube_download.py `test_safe_youtube_diagnostics`(139줄 `("Sign in to confirm", "access")` 경우, 156~160줄 `probe_youtube(url)`)는 이제 재시도하므로 `probe_youtube(url, sleep=lambda _: None)`로 부르고, 테스트 시작에 `monkeypatch.setattr(size_check, "BOT_CHECK_COOLDOWN", BotCheckCooldown())`로 쿨다운을 격리한다. 그 테스트의 기대(예외·로그에 원문·URL 없음)는 바꾸지 않는다.
- 커밋: `feat(ingest): retry the YouTube lookup after a bot check`
- 메모: contract 2절. `from setlister.ingest.youtube import BOT_CHECK_COOLDOWN, is_bot_check, report_failure` — 쿨다운은 모듈 전역 하나를 쓰되, 테스트가 바꿔 끼울 수 있게 `size_check` 모듈 이름(`size_check.BOT_CHECK_COOLDOWN`)으로 참조한다. 로거는 지금처럼 `logging.getLogger(__name__)`. 기존 `test_size_check.py` 테스트는 `patch("subprocess.run", …)`로 1번 실패를 주는데, 봇 확인 문구가 아니면 재시도하지 않으므로 그대로 통과해야 한다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T3 다운로드 재시도 사이에 30초 기다리고 재시도마다 경고를 남긴다

- 담당: Codex
- AC: AC-6
- 테스트: unit — tests/test_retry.py — `test_retry_calls_on_retry_before_each_wait`(`on_retry`가 (2, 예외)·(3, 예외)로 불리고, 성공 시 더 불리지 않음); unit — tests/test_youtube_pipeline.py — `test_youtube_download_waits_and_logs_between_bot_check_retries`(가짜 다운로드가 `BotCheckError("yt-dlp failed to download: access")` 2번 뒤 성공, `time.sleep` patch → `[30.0, 30.0]`, 경고 `"YouTube download: access, retry 2/3 in 30s"`·`"… 3/3 in 30s"`, 작업이 다음 단계로 진행), `test_youtube_download_gives_up_and_starts_the_cooldown`(3번 모두 봇 확인 → 실패, 쿨다운 걸림), `test_youtube_download_skips_retries_during_the_cooldown`(쿨다운 중 → 다운로드 1번·대기 없음)
- 수정 파일: src/setlister/ingest/retry.py, src/setlister/ingest/pipeline.py
- 커밋: `feat(ingest): wait between YouTube download retries and log each retry`
- 메모: contract 3절. 쿨다운은 `pipeline.BOT_CHECK_COOLDOWN`(youtube에서 import한 이름)을 monkeypatch해 테스트마다 새 객체로 쓴다. 기존 `tests/test_youtube_pipeline.py` 76줄 근처(`TransientError("connection reset")`) 테스트는 이제 30초씩 기다리므로 그 테스트에서 `time.sleep`을 patch하거나 `pipeline.DOWNLOAD_BACKOFF_SECONDS`를 0으로 monkeypatch한다(기대값은 바꾸지 않는다). 경고의 분류는 메시지 끝 단어이며, 예외 메시지가 그 형식이 아니면(`TransientError("connection reset")`) `unknown`으로 쓴다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T4 Dev에서 확인

- 담당: Claude
- AC: AC-8
- 테스트: 수동 — Dev 릴리스 뒤 분석 시도. 봇 확인이 나면 로그에 재시도 경고와 결과가 남는지 본다(재현 안 되면 "재현 안 됨"으로 기록).
- 수정 파일: specs/136-youtube-bot-retry/spec.md
- 커밋: `docs(spec): record 136 Dev check`
- 메모: 135-T4와 함께 확인한다. 릴리스 전 develop 포함·진행 중 분석 없음 확인.
- [ ] 릴리스
- [ ] 확인·기록
