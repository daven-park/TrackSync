# 139 태스크

공통 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && PYTHONUTF8=1 uv run pytest -q` (커버리지 100%).
Windows는 `PYTHONUTF8=1` 필수. `Any`·`# type: ignore`·`cast` 금지. 문서(`*.md`, `specs/`, `docs/`) 수정 금지. 새 의존성 금지(HTTP는 기존 `httpx`, HTML은 표준 `re`·`html`).
테스트는 실제 네트워크를 쓰지 않는다(가짜 응답·가짜 클라이언트 주입). `tests/test_architecture.py` 규칙을 지킨다(`catalog` 계층에 numpy 없음).

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
| AC-4 | T3 |
| AC-5 | T4, T8 |
| AC-6 | T5 |
| AC-7 | T6 |
| AC-8 | T1~T6 |
| AC-9 | T7 |

### T1 곡 출처값을 번들 항목에 쓴다

- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_recognition_extend.py — `test_build_writes_each_song_origin`(origin `chart`·기본 `channel` 곡 → catalog.json 항목 origin); unit — tests/test_recognition_history.py (기존 resolve CLI 기대값에 origin만 추가), tests/test_catalog_origin.py (수정 없이 통과해야 함)
- 수정 파일: src/setlister/catalog/resolve.py, src/setlister/recognition/extend.py
- 커밋: `feat(catalog): keep each resolved song's origin in the bundle`
- 메모: contract 1절 앞 두 줄. `ResolvedSong`의 `origin`은 `us_artist` 뒤 마지막 필드, 기본값 `"channel"`. resolved.json을 통째로 비교하는 기존 테스트(`tests/test_recognition_history.py` resolve CLI 테스트들)는 `asdict`에 `origin`이 더해지므로 기대값에 `"origin": "channel"`을 더한다 — 그 파일도 이 태스크 테스트 줄에 포함한다(기존 테스트만 조정). 수정 파일 2개 이유: 필드와 그 필드를 쓰는 곳이 한 동작.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T2 history build가 해석 파일 여러 개를 받는다

- 담당: Codex
- AC: AC-2
- 테스트: unit — tests/test_recognition_history.py — `test_build_cli_merges_resolved_files_in_order`(같은 곡이 두 파일에 → 출력 JSON의 `added`·`skipped_existing`/`skipped_same_song`), 기존 `test_build_cli_writes_bundle_and_prints_report`는 `--resolved` 하나로 그대로 통과
- 수정 파일: src/setlister/recognition/history.py
- 커밋: `feat(catalog): build a bundle from several resolved files`
- 메모: contract 1절 셋째 줄. `_BuildArgs.resolved`는 `list[Path]`.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T3 TJ·KY 차트 응답을 곡 목록으로 읽는다

- 담당: Codex
- AC: AC-3, AC-4
- 테스트: unit — tests/test_catalog_charts.py(새 파일, `pytestmark = pytest.mark.unit`) — `test_tj_chart_rows_strip_zero_width_spaces`(99 응답 2곡, 98 응답 → []), `test_ky_chart_rows_pair_title_and_artist`(가짜 HTML 3쌍 + 엔티티 `&amp;`), `test_month_ranges_end_last_month`(2024-01 ~ 2024-04-15 → 1·2·3월, 윤년 2월 29일), `test_chart_setlist_deduplicates_rows`
- 수정 파일: src/setlister/catalog/charts.py, src/setlister/catalog/collect.py
- 커밋: `feat(catalog): read TJ and KY karaoke charts`
- 메모: contract 2절. `collect.py`는 `CollectedSetlist.source` Literal에 `"chart"`만 더한다. 실제 응답 모양: TJ `{"resultCode":"99","resultData":{"itemsTotalCount":100,"items":[{"rank":"1","indexTitle":"​Drowning​","indexSong":"WOODZ(조승연)​", ...}]}}`, KY `<span title="꿈꾸던 어른이 되었나요?" class="tit">꿈꾸던 어른이 되었나요?</span> <span title="머무르" class="tit mo-art">머무르</span>`. 수정 파일 2개 이유: 차트 줄의 출처값이 함께 필요.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T4 history charts CLI와 resolve --origin

- 담당: Codex
- AC: AC-5
- 테스트: unit — tests/test_recognition_history_charts.py(새 파일, unit) — `test_charts_cli_writes_one_chart_setlist`(가짜 TJ·KY·iTunes, 겹치는 곡 → setlists.json 1개·중복 없음·요약 키·`sleep` 호출 간격 1.2), `test_charts_cli_skips_a_failed_request`(HTTP 오류 1번 → 경고·나머지 진행), `test_resolve_origin_marks_chart_songs`(`history resolve --origin chart` → 곡 origin `chart`)
- 수정 파일: src/setlister/recognition/history.py
- 커밋: `feat(catalog): collect karaoke and iTunes charts as a setlist`
- 메모: contract 3절. HTTP 요청 함수·`sleep`·오늘 날짜는 주입 가능하게. 기본 구현은 `httpx.Client(headers={"User-Agent": USER_AGENT})`. 커버리지 100%를 위해 기본값 연결도 monkeypatch로 확인(기존 `main` 테스트 방식).
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T5 history collect가 영상 id를 직접 받는다

- 담당: Codex
- AC: AC-6
- 테스트: unit — tests/test_recognition_history.py — `test_collect_cli_takes_video_ids`(`--video a --video b --exclude b` → `recent_streams`를 부르지 않고 a만), `test_collect_cli_needs_a_channel_or_videos`(둘 다 없음 → SystemExit 2); 기존 collect CLI 테스트(`--channel`)는 그대로 통과
- 수정 파일: src/setlister/recognition/history.py
- 커밋: `feat(catalog): collect setlists from given video ids`
- 메모: contract 4절. `ChannelVideo`는 `setlister.ingest.channel`. `--limit`이 지금 필수면 `--channel`일 때만 필수로 바꾼다(argparse 뒤 검사).
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T6 history artists — 확인된 가수의 인기곡

- 담당: Codex
- AC: AC-7
- 테스트: unit — tests/test_recognition_history_artists.py(새 파일, unit) — `test_artists_cli_takes_confirmed_artists_only`(AC-7), `test_artists_cli_caps_each_artist`(가수 1명 30곡 → 25곡, `--per-artist 3` → 3곡), `test_artists_cli_falls_back_to_korean_names`(미국 조회 없음)
- 수정 파일: src/setlister/recognition/history.py
- 커밋: `feat(catalog): add popular songs of confirmed artists`
- 메모: contract 5절. `ItunesClient.artist_tracks`(itunes.py 182줄)·`lookup_tracks`·`usable` 재사용. 가짜 클라이언트를 `history.ItunesClient` monkeypatch로 넣는다(기존 resolve CLI 테스트 방식).
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T8 fix: 차트 해석에는 곡명 아닌 줄 거르기를 쓰지 않는다

- 담당: Codex
- AC: AC-5
- 테스트: unit — tests/test_recognition_history_charts.py — `test_resolve_chart_origin_keeps_ost_titles`(`--origin chart`로 `"천상연(웹툰 OST)(이창섭)"` 같은 OST 줄이 해석 대상이 되고 요약 `not_song`이 0, 같은 줄을 `--origin channel`로 하면 `not_song` 1)
- 수정 파일: src/setlister/recognition/history.py
- 커밋: `fix(catalog): keep OST chart rows when resolving charts`
- 메모: contract 3절 추가 줄. `_resolve`의 `is_not_song` 세 곳(184·196·201줄 근처) 모두 `args.origin != "chart"`일 때만.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T7 실제 수집과 곡 수 기록

- 담당: Claude
- AC: AC-9
- 테스트: 수동 — 채널 지난 방송(평가 방송 제외)·Dev 분석 방송(작업 3 영상 제외)·차트를 모아 resolve(→ 138 verify) → artists → 출처별 곡 수, 137 중복 제거 수, 합계 기록
- 수정 파일: specs/139-catalog-collectors/spec.md
- 커밋: `docs(spec): record the 139 collection counts`
- 메모: 네트워크를 쓰므로 Claude가 로컬에서 돈다. 평가 방송 id를 `--exclude`로 막고 기록한다. 번들 만들기·평가는 140.
- [x] 수집 (2026-12-31: 입력 6,947곡, spec 표)
- [x] 기록
