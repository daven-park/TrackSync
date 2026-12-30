# 137 태스크

공통 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && PYTHONUTF8=1 uv run pytest -q` (커버리지 100%).
Windows는 `PYTHONUTF8=1` 필수. `Any`·`# type: ignore`·`cast` 금지. 문서(`*.md`, `specs/`, `docs/`) 수정 금지. 새 의존성 금지.
테스트는 실제 네트워크를 쓰지 않는다: iTunes는 `search_tracks`·`lookup_tracks`를 가진 가짜 클라이언트(`TrackSource` 프로토콜)로 바꾼다. `ItunesTrack`은 `tests/test_catalog_resolve.py`의 기존 생성 도우미를 따른다.

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T2 |
| AC-5 | T2 |
| AC-6 | T4 |
| AC-7 | T4 |
| AC-8 | T3 |
| AC-9 | T1~T4 |
| AC-10 | T5, T6 |

### T1 셋리스트 이름을 별칭으로 나누고 곡명 아닌 줄을 가린다

- 담당: Codex
- AC: AC-1, AC-2
- 테스트: unit — tests/test_catalog_setlist.py — `test_song_names_split_aliases_and_drop_featuring`(contract 1절 표 4개 + `"[Live] 사랑"` → `["사랑"]`, `"A (feat B) (C)"` → `["A", "C"]`), `test_is_not_song_marks_anime_theme_lines`(AC-2 입력)
- 수정 파일: src/setlister/catalog/setlist.py
- 커밋: `feat(catalog): split setlist names into aliases and flag non-song lines`
- 메모: contract 1절. 기존 `parse_setlist`·`_parts`·`is_songlike`는 바꾸지 않는다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T2 해석기가 가수를 미국·한국 상점 이름으로 확인하고 한국 이름으로 저장한다

- 담당: Codex
- AC: AC-3, AC-4, AC-5
- 테스트: unit — tests/test_recognition_history.py(기존 테스트만 조정, 아래); unit — tests/test_catalog_resolve.py — 파일의 기존 테스트(`candidates` 순서·`find_track` 기반)를 contract 2절 규칙의 테스트로 바꾼다: `test_attempts_follow_the_contract_order`(parametrize: 가수 있는 줄, `"A - B  C"`, `"A - B"`, 하이픈 없는 줄), `test_rejects_a_title_match_by_another_artist`(AC-3), `test_checks_the_artist_with_korean_store_names`(AC-4: 미국 "Lee Moon Sae" / 한국 "이문세"), `test_falls_back_to_a_title_match`(AC-5 두 경우), `test_skips_search_errors_and_missing_korean_names`(한 검색어 `ItunesError` → 다음 검색어, `lookup_tracks` `ItunesError` → 미국 이름 저장), `test_returns_none_when_nothing_matches`
- 수정 파일: src/setlister/catalog/resolve.py
- 기존 테스트 변경: tests/test_recognition_history.py `test_resolve_cli_counts_raw_once_and_deduplicates_songs` — 115~130줄 `FakeItunesClient`에 `search_tracks(term, country="US")`·`lookup_tracks(ids, country="KR")`를 더해(같은 가짜 곡을 돌려주게) 새 해석기로 같은 결과가 나오게 하고, 152~163줄 `resolved.json` 기대 항목에 `"us_title"`·`"us_artist"`를 더한다. 그 테스트의 의도(같은 원문 줄은 한 번 세고 곡은 중복 없이)는 바꾸지 않는다. `find_track`은 더 쓰지 않으면 지운다.
- 커밋: `feat(catalog): resolve setlist songs with artist checks on both stores`
- 메모: contract 2절. `ResolvedSong`의 새 필드는 기본값 `""`로 끝에 둔다 — `tests/test_catalog_origin.py`·`tests/test_recognition_extend.py`·`tests/test_recognition_history.py`의 기존 7개 인자 생성자가 그대로 통과해야 한다. `history.py`는 T3에서 바꾸므로, 이 태스크에서 `history.py`가 지운 `candidates`/`FindTrack`을 import하면 그 import만 고치지 말고 STOPPED로 알린다(지금은 `resolve`만 import한다). `ItunesClient`는 이미 `search_tracks`·`lookup_tracks`를 가진다(`catalog/itunes.py` 155·187줄).
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T3 해석 CLI가 곡명 아닌 줄을 세고 새 필드를 남긴다

- 담당: Codex
- AC: AC-8
- 테스트: unit — tests/test_recognition_history.py — 기존 resolve CLI 테스트(가짜 클라이언트 monkeypatch 방식)를 따라 `test_resolve_counts_not_song_lines_and_writes_store_names`(입력 셋리스트에 OP 줄 1·가수 확인 1·제목만 1·못 찾음 1 → 요약 `{"artist": 1, "title": 1, "not_song": 1, "unresolved": 1, "resolved": 2}`, resolved.json 항목에 `us_title`·`us_artist`·`match`)
- 수정 파일: src/setlister/recognition/history.py
- 커밋: `feat(catalog): count non-song lines and keep store names in history resolve`
- 메모: contract 3절. 기존 resolve CLI 테스트가 요약 JSON을 통째로 비교하면 새 키를 더해 고친다(그 파일만). 클라이언트는 지금처럼 `ItunesClient(http)`.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T4 번들 빌더가 같은 곡을 다시 넣지 않는다

- 담당: Codex
- AC: AC-6, AC-7
- 테스트: unit — tests/test_catalog_origin.py, tests/test_recognition_history.py(기존 테스트만 조정, 아래); unit — tests/test_recognition_extend.py — 기존 가짜 embed/fetch/decode 방식으로 `test_build_skips_the_same_song_by_id_key_or_title_and_artist`(AC-6), `test_build_keeps_one_copy_of_a_song_from_two_sources`(AC-7, catalog.json의 `song_key(artist, title)`가 모두 다름), `test_build_keeps_a_remake_by_another_artist`
- 수정 파일: src/setlister/recognition/extend.py
- 기존 테스트 변경(미리 찾음): tests/test_catalog_origin.py·tests/test_recognition_history.py가 `build_bundle`·`BuildReport`를 쓴다. `BuildReport`를 위치 인자로 만들거나 `history build` 출력 JSON(`asdict`)을 통째로 비교하는 곳은 새 필드 `skipped_same_song`(빈 목록 또는 해당 값)을 더해 고친다. 두 파일의 테스트 의도는 바꾸지 않는다. 기존 테스트의 catalog.json 항목에 `title`·`artist`가 없으면 그 픽스처에 더한다.
- 커밋: `feat(catalog): skip songs already in the bundle by key or title and artist`
- 메모: contract 4절. `from setlister.catalog.itunes import song_key`, `from setlister.catalog.text import core_title, same_artist`. 기존 항목은 `_ReferenceSong`에 `title`·`artist`를 더해 읽는다(기존 069 catalog.json 항목에 둘 다 있다). `BuildReport` 새 필드는 마지막에. 기존 테스트가 `BuildReport(...)`를 위치 인자로 만들면 그 테스트에 새 인자를 더한다(그 파일만).
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T6 fix: 하이픈 우선·붙은 이름·셋리스트 형식으로 제목만 찾기

- 담당: Codex
- AC: AC-3, AC-5, AC-8, AC-10
- 테스트: unit — tests/test_catalog_resolve.py — `test_attempts_follow_the_contract_order`를 contract 2-1절로 바꾼다(parametrize: `"TWICE (트와이스) - CHEER UP(치얼업) 탬탬"`은 하이픈 규칙, `"악뮤 - Love Lee 채현찌"`는 제목 후보 `["Love Lee 채현찌", "Love Lee"]`, `title_side=None`이면 제목만 시도 없음, `"left"`·`"right"`면 마지막에 그쪽 제목만 시도), `test_resolve_with_side_reports_which_attempt_matched`(가수가 왼쪽·오른쪽·괄호·제목만 4경우), 기존 `test_falls_back_to_a_title_match`는 `title_side`를 주도록 고친다; unit — tests/test_recognition_history.py — `test_resolve_cli_decides_title_side_per_setlist`(셋리스트 A: "가수 - 제목" 2줄 가수 확인 + 1줄 실패 → 실패 줄은 오른쪽을 제목으로 다시 찾음, 셋리스트 B: "제목 - 부른사람" 형식(가수 확인 0) → 실패 줄은 왼쪽을 제목으로). 기존 resolve CLI 테스트 결과가 새 규칙에서 달라지면 기대를 새 규칙에 맞추고 보고서에 적는다
- 수정 파일: src/setlister/catalog/resolve.py, src/setlister/recognition/history.py
- 커밋: `fix(catalog): prefer the dash split and resolve title-only lines by setlist format`
- 메모: contract 2-1절·3-1절. `resolve_with_side`의 쪽 값: 하이픈 줄에서 가수가 왼쪽이면 `"left"`, 오른쪽이면 `"right"`, 괄호 가수면 `"paren"`, 제목만이면 `"title"`. CLI 요약 출력 키는 그대로. 수정 파일 2개 이유: 해석 규칙과 그것을 두 단계로 부르는 CLI가 한 동작이고, 따로 커밋하면 중간에 CLI가 제목만 곡을 잃는다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T5 129 셋리스트로 저장소 도구 결과 비교

- 담당: Claude
- AC: AC-10
- 테스트: 수동 — `python -m setlister.recognition.history resolve --setlists E:/TrackSync/runtime/catalog127/setlists.json --out E:/TrackSync/runtime/catalog137/`(인자는 CLI에 맞춤) → 129 임시 스크립트 결과(`E:/TrackSync/runtime/recheck/resolved-recheck.json`, 가수 확인 63줄)와 가수 확인 수·엉뚱한 곡 비교
- 수정 파일: specs/137-catalog-resolver-dedup/spec.md
- 커밋: `docs(spec): record the 137 resolver comparison`
- 메모: 네트워크(iTunes)를 쓰므로 Claude가 로컬에서 돈다. 개인정보 없는 일반 User-Agent(기존 `USER_AGENT`).
- [x] 비교 (2026-12-30: 가수 확인 61줄·엉뚱한 곡 0, 위 spec 표)
- [x] 기록
