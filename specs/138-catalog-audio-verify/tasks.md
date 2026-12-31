# 138 태스크

공통 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && PYTHONUTF8=1 uv run pytest -q` (커버리지 100%).
Windows는 `PYTHONUTF8=1` 필수. `Any`·`# type: ignore`·`cast` 금지. 문서(`*.md`, `specs/`, `docs/`) 수정 금지. 새 의존성 금지.
테스트는 실제 네트워크·yt-dlp·ffmpeg·모델을 쓰지 않는다(가짜 주입). numpy 배열 비교는 `np.testing` 또는 `pytest.approx`.
`tests/test_architecture.py` 규칙을 지킨다(새 `recognition/verify.py`는 recognition 계층, numpy 사용 가능).

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T2 |
| AC-4 | T2 |
| AC-5 | T2 |
| AC-6 | T3 |
| AC-7 | T4, T6 |
| AC-8 | T1~T4 |
| AC-9 | T5 |

### T1 해석 CLI가 셋리스트 줄과 고른 곡의 연결을 남긴다

- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_recognition_history.py — `test_resolve_writes_lines_with_next_seconds`(셋리스트 2줄: 하나는 곡, 하나는 못 찾음 → lines.json 원문 그대로 contract 1절 형식, 마지막 `next_seconds` null)
- 수정 파일: src/setlister/recognition/history.py
- 커밋: `feat(catalog): record setlist lines with the chosen song in history resolve`
- 메모: contract 1절. 기존 `test_resolve_cli_counts_raw_once_and_deduplicates_songs`·137-T3의 요약 테스트는 lines.json이 새 파일이라 그대로 통과해야 한다(출력 파일 목록을 통째로 비교하는 곳이 있으면 그 테스트에 lines.json을 더한다 — 같은 파일).
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T2 검증 규칙: 구간·창·점수·판정·대체 고르기

- 담당: Codex
- AC: AC-2, AC-3, AC-4, AC-5
- 테스트: unit — tests/test_recognition_verify.py(새 파일, `pytestmark = pytest.mark.unit`) — `test_span_for_starts_15s_early_and_caps_at_300s`(AC-2 세 경우), `test_window_starts_step_10s`(길이 45 → (0,20),(10,30),(20,40); 길이 12 → [(0,12)]), `test_best_score_is_the_max_normalized_cosine`(AC-3, 손 계산 2×2 예시), `test_judge_thresholds`(AC-4 네 경우 + 경계 0.70·0.50), `test_pick_replacement_needs_080`(AC-5 + 동점 먼저 온 것)
- 수정 파일: src/setlister/recognition/verify.py, src/setlister/catalog/resolve.py
- 커밋: `feat(catalog): add the audio verification rules`
- 메모: contract 2절(`alternatives` 제외 — T3). `resolve.py`는 `match`의 Literal에 `"audio"`만 더한다. `normalized`는 `setlister.recognition.clews`에서 가져온다. 수정 파일이 2개인 이유: 판정이 대체 곡(`match="audio"`)을 다루므로 Literal이 함께 필요하다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T3 같은 제목의 다른 판 후보를 찾는다

- 담당: Codex
- AC: AC-6
- 테스트: unit — tests/test_recognition_verify.py — `test_alternatives_keep_same_title_with_previews_up_to_12`(AC-6), `test_alternatives_use_us_names_when_the_korean_lookup_fails`
- 수정 파일: src/setlister/recognition/verify.py
- 커밋: `feat(catalog): find other versions of a wrongly matched song`
- 메모: contract 2절 `alternatives`. 가짜 클라이언트는 137 `tests/test_catalog_resolve.py`의 `TrackSource` 가짜를 본뜬다. `core_title`은 `setlister.catalog.text`.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T4 history verify CLI

- 담당: Codex
- AC: AC-7
- 테스트: unit — tests/test_recognition_history_verify.py(새 파일, `pytestmark = pytest.mark.unit`) — `test_verify_keeps_replaces_and_drops_by_audio`(AC-7: 가짜 다운로드는 파일만 만들고, 가짜 ffmpeg·임베딩은 곡·줄마다 정해 둔 벡터를 돌려줘 점수를 만든다), `test_verify_downloads_each_video_once_and_skips_failed_downloads`(같은 영상 두 줄 → 다운로드 1번, 다운로드 실패 영상만 쓰는 곡 → skipped), `test_verify_all_checks_artist_matches_too`(`--all`)
- 수정 파일: src/setlister/recognition/history.py
- 커밋: `feat(catalog): verify title-only songs against their source streams`
- 메모: contract 3절. 기존 `_download`·`_decode`·`run_ffmpeg`·`load_embed`·`query_windows` 방식을 재사용한다. 실제 기본값(yt-dlp·ffmpeg 서브프로세스, `ItunesClient`)과 주입 지점을 나눠 커버리지 100%를 지킨다(기본값 연결은 기존 `main` 테스트처럼 monkeypatch로 확인). 출력 요약 키 순서는 contract 그대로.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T6 fix: 실제 실행 견고성 — 짧은 구간·받는 중 파일·미리듣기 실패

- 담당: Codex
- AC: AC-7
- 테스트: unit — tests/test_recognition_history_verify.py — `test_verify_uses_the_real_clip_length`(가짜 ffmpeg가 요청보다 짧은 wav를 만들면 그 길이로 창을 만든다, 0.5초면 그 줄은 건너뛰고 경고), `test_verify_ignores_partial_downloads`(`<id>.temp.m4a`·`<id>.m4a.part`·0바이트 파일만 있으면 다시 받는다), `test_verify_skips_a_song_whose_preview_fails`(검증 곡 미리듣기 실패 → 그 곡 skipped·다음 곡 계속, 대체 후보 하나 실패 → 그 후보만 빠짐, `alternatives`의 `ItunesError` → 대체 없음으로 뺌)
- 수정 파일: src/setlister/recognition/history.py
- 커밋: `fix(catalog): keep audio verification running on short spans and failed downloads`
- 메모: contract 3-1절. 기존 `_duration`(wav 길이)·`_decode` 재사용. 기존 verify 테스트(178~420줄)의 가짜 ffmpeg가 길이가 맞는 wav를 만드는지 보고, 아니면 그 가짜가 요청 길이만큼 wav를 쓰도록 고친다(그 파일만, 기대값은 그대로).
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T5 129 데이터로 실제 검증

- 담당: Claude
- AC: AC-9
- 테스트: 수동 — 137-T5 해석 결과(`E:/TrackSync/runtime/catalog137`)로 `history verify`(오디오는 `E:/TrackSync/runtime/verify59/audio` 재사용, 로컬 yt-dlp는 `--yt-dlp-arg=--js-runtimes --yt-dlp-arg=node`) → 13절 결과와 비교
- 수정 파일: specs/138-catalog-audio-verify/spec.md
- 커밋: `docs(spec): record the 138 verification run`
- 메모: 모델·네트워크를 쓰므로 Claude가 로컬에서 돈다. 메모리가 부족하면 다른 무거운 작업과 겹치지 않게 한다.
- [x] 실행 (2026-12-30: 맞음 51·애매 4·바꿈 6·뺌 13)
- [x] 기록
