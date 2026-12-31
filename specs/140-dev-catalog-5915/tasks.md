# 140 태스크

공통 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && PYTHONUTF8=1 uv run pytest -q` (커버리지 100%).
Windows는 `PYTHONUTF8=1` 필수. `Any`·`# type: ignore`·`cast` 금지. 문서(`*.md`, `specs/`, `docs/`) 수정 금지. 새 의존성 금지.

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T4 |
| AC-6 | T1~T4 |
| AC-7 | T5 |
| AC-8 | T6 |

### T1 곡별 최고 점수를 numpy로 모은다

- 담당: Codex
- AC: AC-1, AC-2
- 테스트: unit — tests/test_recognition_clews.py — `test_indexed_song_scores_matches_song_scores`(시드 고정 무작위 질의 3×8·참조 40×8·id 7종(곡당 여러 줄, 일부러 같은 점수가 나오게 같은 벡터 두 곡 포함) → `indexed_song_scores(q, song_index(r, ids)) == song_scores(q, r, ids)`), `test_song_index_sorts_once_by_song_id`(id 순서·starts 값); 기존 `test_rank_*`·`test_song_scores_takes_best_reference_per_song`은 그대로 통과
- 수정 파일: src/setlister/recognition/clews.py
- 커밋: `perf(recognition): gather per-song best scores with numpy`
- 메모: contract 1절. 기존 `song_scores`는 지우지 않는다. 정렬 키 `(-score, song_id)`가 지금과 똑같아야 한다(같은 점수면 곡 id 오름차순).
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T2 clews-140 번들 해시를 고정한다

- 담당: Codex
- AC: AC-3
- 테스트: unit — tests/test_recognition_bundle_rules.py — `test_bundle_tables_pin_069_127_and_129`를 `test_bundle_tables_pin_069_127_129_and_140`으로(목록 네 개, 140 표는 069와 두 값만 다름, contract 2절 값), `test_verify_named_bundle_picks_the_table_by_name` parametrize에 `"clews-140"`, `test_bundle_catalog_sha256`에 `.../clews-140` → `5d0f45ea3cd987d9560ca1b1ac029ccb71303e261275ca435966cbdefef4f095`
- 수정 파일: src/setlister/recognition/bundle.py
- 커밋: `feat(recognition): pin the clews-140 bundle`
- 메모: contract 2절. `SUGGESTION_CONFIDENCE`는 T3에서 바꾼다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T3 "확신 낮음" 기준을 0.80으로 올린다

- 담당: Codex
- AC: AC-4
- 테스트: unit — tests/test_recognition_bundle_rules.py — `test_suggestion_confidence_is_075`를 `test_suggestion_confidence_is_080`으로(`== 0.80`, `THRESHOLD` 그대로); unit — tests/test_api_track_suggestions.py — 138줄 parametrize의 `(0.74, True)`를 `(0.79, True)`로
- 수정 파일: src/setlister/recognition/bundle.py
- 커밋: `feat(api): flag suggestions under 0.80 as low confidence`
- 메모: 같은 파일 128줄(점수 0.9·0.7·0.5 → `[False, True, True]`)은 0.80에서도 그대로다. `tests/test_e2e_recognition_isolation.py`·`tests/test_recognition_eval.py`의 0.75는 다른 값이라 건드리지 않는다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T4 배포: clews-140 우선 선택과 설치 이름

- 담당: Codex
- AC: AC-5
- 테스트: integration — tests/check_recognition_release.sh — contract 3절(`bash tests/check_recognition_release.sh`가 `recognition release checks passed`)
- 수정 파일: deploy/compose.recognition.yaml, deploy/gcp/release-compose.sh, deploy/gcp/install-recognition-bundle.sh, tests/check_recognition_release.sh
- 커밋: `feat(deploy): prefer the clews-140 recognition bundle`
- 메모: 129-T5와 같은 방식. 129 검사(그 스크립트의 clews-129 9곳)를 본떠 140을 더하고, 넷 다 있을 때 140, 140이 없을 때 129(기존 검사 유지). `production` 가지는 그대로. 수정 파일 4개 이유는 129-T5와 같다.
- [ ] RED
- [ ] GREEN
- [ ] VERIFY
- [ ] COMMIT

### T5 로컬 속도 확인

- 담당: Claude
- AC: AC-7
- 테스트: 수동 — 실제 로더로 clews-129·clews-140을 각각 읽어 같은 창 5개 추론 시간 비교(T1 전: 129 약 1.1초, 140 1.4~3.3초)
- 수정 파일: specs/140-dev-catalog-5915/spec.md
- 커밋: `docs(spec): record the 140 local speed check`
- 메모: 메모리가 부족하지 않게 다른 무거운 작업과 겹치지 않게 돈다.
- [x] 측정 (2026-12-31: 140 창당 0.80~0.85초)
- [x] 기록

### T6 Dev 설치·릴리스·확인

- 담당: Claude
- AC: AC-8
- 테스트: 수동 — contract 4절. 새 분석 1건(사용자)
- 수정 파일: specs/140-dev-catalog-5915/spec.md, deploy/README.md
- 커밋: `docs(spec): record 140 Dev rollout`
- 메모: 운영 VM은 건드리지 않는다. PR #17(135·136)과 develop 반영 순서를 확인하고, 릴리스 브랜치가 develop을 포함하는지 확인한다.
- [x] 설치·릴리스 (2026-12-31: `67fc329`, clews-140 5,915곡·0.8·창 6개, health 200)
- [ ] 확인·기록
