# 127 태스크

공통 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && PYTHONUTF8=1 uv run pytest -q` (커버리지 100%).
Windows는 `PYTHONUTF8=1` 필수. `tests/test_live_tracking_activation.py`·`tests/test_outbox_requeue_open.py`가 전체 실행에서만 실패하면 단독 3번 통과 시 간헐로 본다.
`Any`·`# type: ignore`·`cast` 금지. 문서(`*.md`, `specs/`, `docs/`) 수정 금지. 새 의존성 금지(httpx·numpy·yt-dlp는 이미 있음). 테스트는 네트워크·torch·ffmpeg 없이 돈다.

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3, T8 (T4 전에 한다) |
| AC-4 | T4 |
| AC-5 | T5 |
| AC-6 | T1~T6 |
| AC-7 | T7 |

### T1 공통 글자 규칙과 셋리스트 파서

- 담당: Codex
- AC: AC-1
- 테스트: unit — tests/test_catalog_setlist.py — `test_parses_every_contract_example`(contract 2절 표 전 행), `test_sorts_by_time_and_skips_empty_titles`, `test_core_title_strips_feat_and_tails`, `test_same_artist_needs_containment`(contract 1절)
- 수정 파일: src/setlister/catalog/__init__.py, src/setlister/catalog/text.py, src/setlister/catalog/setlist.py, tests/test_catalog_setlist.py
- 커밋: `feat(catalog): parse timestamped setlists`
- 메모: contract 1·2절. 중첩 괄호는 깊이를 세어 짝을 찾는다(정규식 하나로 하지 말 것).
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T2 지난 방송 셋리스트 수집기

- 담당: Codex
- AC: AC-2
- 테스트: unit — tests/test_catalog_collect.py — `test_video_texts_runs_the_exact_command`, `test_picks_the_text_with_most_entries`, `test_needs_five_entries`, `test_collect_skips_excluded_and_failed_videos`, `test_run_yt_dlp_raises_on_failure_and_timeout`(subprocess monkeypatch)
- 수정 파일: src/setlister/catalog/collect.py, tests/test_catalog_collect.py
- 커밋: `feat(catalog): collect past stream setlists from comments`
- 메모: contract 3절. 영상 목록은 `setlister.ingest.channel.recent_streams`·`ChannelVideo`를 그대로 쓴다(새로 만들지 말 것). JSON은 `json.loads` 뒤 isinstance로 좁힌다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T3 iTunes 곡 확인

- 담당: Codex
- AC: AC-3
- 테스트: unit — tests/test_catalog_resolve.py — `test_matches_title_and_artist`, `test_retries_title_only_when_artist_differs`, `test_returns_none_without_a_match`, `test_skips_malformed_results`, `test_itunes_search_params_and_errors`(httpx.MockTransport, sleep 주입)
- 수정 파일: src/setlister/catalog/resolve.py, tests/test_catalog_resolve.py
- 커밋: `feat(catalog): resolve setlist songs to iTunes previews`
- 메모: contract 4절. 재시도 규칙은 "가수가 있고 첫 검색에서 일치가 없을 때만 제목만으로 한 번".
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T8 셋리스트 형식 보강·곡 확인을 기존 iTunes 클라이언트로 (계약 수정 반영)

- 담당: Codex
- AC: AC-1, AC-2, AC-3
- 배경: 2026-12-27 실제 채널 실측 — 셋리스트 형식이 영상마다 다름(`제목(가수) - 부른 사람`, `가수 - 제목  부른 사람`, `제목 - 부른 사람`), 하이라이트 시각 댓글이 셋리스트로 뽑힘, 채널에 streams 탭이 없음. 또 KR 상점 검색은 빈 결과(019).
- 테스트: unit — tests/test_catalog_setlist.py(`raw`·`is_songlike` 추가 기대), tests/test_catalog_collect.py(`test_picks_the_text_with_most_songlike_entries`, 하이라이트 댓글이 더 길어도 셋리스트를 고름), tests/test_catalog_resolve.py(contract 4절 예시 후보, 받아들임 규칙, `ItunesError` 다음 후보, 가짜 FindTrack), tests/test_channel.py(`tab="videos"` 명령)
- 수정 파일: src/setlister/catalog/setlist.py, src/setlister/catalog/collect.py, src/setlister/catalog/resolve.py, src/setlister/ingest/channel.py, tests/test_catalog_setlist.py, tests/test_catalog_collect.py, tests/test_catalog_resolve.py, tests/test_channel.py
- 커밋: `fix(catalog): handle real setlist formats and reuse the iTunes client`
- 메모: contract 0·2·3·4절. `itunes_search`는 삭제. `recent_streams`의 기존 호출부는 건드리지 않는다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T4 확장 번들 빌더

- 담당: Codex
- AC: AC-4
- 테스트: unit — tests/test_recognition_extend.py — `test_preview_windows_match_069`, `test_adds_new_songs_after_existing_ones`, `test_skips_songs_already_in_the_catalog`, `test_copies_other_files_and_writes_hashes`, `test_stops_when_the_method_does_not_reproduce`, `test_records_failed_songs_and_continues`, `test_refuses_an_existing_output`
- 수정 파일: src/setlister/recognition/extend.py, tests/test_recognition_extend.py
- 커밋: `feat(catalog): build an extended recognition bundle`
- 메모: contract 0·5절(2026-12-28: `catalog/build.py`는 019의 기존 모듈이라 쓰지 않는다 — 첫 시도는 아키텍처 검사로 STOPPED). 테스트는 tmp_path에 작은 가짜 번들(카탈로그 2곡, 4×8 벡터, model/code 더미 파일)을 만들고 가짜 embed·fetch·decode를 넘긴다. `recognition/bundle.py`의 FILE_HASHES는 건드리지 않는다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T5 069 대비 측정기

- 담당: Codex
- AC: AC-5
- 테스트: unit — tests/test_recognition_history_eval.py — `test_maps_tracks_to_setlist_windows`, `test_counts_catalog_title_only_and_hits`, `test_wrong_max_and_threshold_counts`, `test_songs_without_tracks`
- 수정 파일: src/setlister/recognition/history_eval.py, tests/test_recognition_history_eval.py, src/setlister/recognition/history.py, tests/test_recognition_history.py
- 커밋: `feat(catalog): score bundles against a ground-truth setlist`
- 메모: contract 6절. 점수는 `setlister.recognition.clews.song_scores`·`normalized`를 그대로 쓴다(복제 금지). 손으로 계산 가능한 2차원 벡터로 기대값을 만든다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T6 CLI

- 담당: Codex
- AC: AC-6
- 테스트: unit — tests/test_recognition_history.py — 하위 명령 4개 각각 가짜 의존성(monkeypatch `recent_streams`·`run_yt_dlp`·`ItunesClient`·`load_embed`·`run_ffmpeg`), `--title` 필터·`--tab` 전달으로 출력 파일과 표준 출력 확인, `test_query_window_length_rule`(19.5~20.05초 밖은 질의 없음)
- 수정 파일: src/setlister/recognition/history.py, tests/test_recognition_history.py
- 커밋: `feat(catalog): add the channel history catalog CLI`
- 메모: contract 7절. argparse. 실제 ffmpeg 명령은 `recognition/clews.py` `ClewsSongRanker.rank`의 명령과 같은 인자(`-ss start -t 20 -i audio -vn -ac 1 -ar 22050`). 미리듣기 디코딩은 `-i src -vn -ac 1 -ar 22050 out.wav` 후 `wave`로 길이.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T7 실제 채널로 수집·빌드·측정 (Claude, 로컬)

- 담당: Claude
- AC: AC-7
- 작업 3 채널의 지난 다시보기 수집(작업 3 영상 제외) → resolve → `unresolved` 상위 확인 → 확장 번들(이 PC, `E:/TrackSync/runtime/recognition/bundles/`) → 작업 3 VOD를 이 PC에서 받아 Dev 곡 후보 시각(읽기 전용 조회)으로 069 대비 측정 → spec "측정 기록"·노션 갱신.
- 원문 댓글·오디오·번들은 저장소에 넣지 않는다.
