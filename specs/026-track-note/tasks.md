# 026 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나 (CONTRIBUTING.md 5.1).
T1만 레이어 4개(모델·요청 스키마·서비스·응답 스키마)를 같이 바꾼다 — `note`가 끝에서 끝까지 왕복해야
AC-1이 의미 있는 RED/GREEN이 되기 때문(012의 T2와 같은 이유).

공통 — 백엔드(T1~T3): `authed_client` 픽스처(`tests/test_tracks_api.py`)와 in-memory SQLite `session` 픽스처
(`tests/test_tracklist_service.py`)를 그대로 쓴다. VERIFY = `uv run ruff check . && uv run ruff format --check . &&
uv run mypy && uv run pytest -m unit --no-cov -v && uv run pytest -m integration --no-cov -v && uv run pytest -q`
(CONTRIBUTING.md 5.2 순서, e2e는 각 태스크 마지막에만).

공통 — 프론트엔드(T4~T7): `fetch`는 `vi.stubGlobal("fetch", vi.fn(...))`로 목 처리하고 `afterEach`에서
`vi.unstubAllGlobals()`. 사용자 조작은 `fireEvent`. 요청 본문은 `JSON.parse(fetchMock.mock.calls[0][1].body)`로
확인한다(기존 `body()` 헬퍼). VERIFY = `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir
frontend test` (100% 게이트).

공통 — e2e(T8): 백엔드·프론트엔드 둘 다 돈 뒤, 지시받은 잠금 스크립트로 `uv run pytest -m e2e`와
`pnpm --dir frontend test:e2e`(또는 바뀐 스펙 파일만)를 감싸서 실행한다. 포트 8099(백엔드 e2e)·3000/8000은
비어 있어야 한다.

기존 테스트 변경: T1에서 `TrackOut`에 `note`가 생기면 `tests/test_tracks_api.py::test_add_track_creates_a_manual_track`,
`::test_update_track_changes_only_sent_fields`, `tests/test_timeline.py::test_get_timeline_includes_tracks_in_order`의
리터럴 딕셔너리 비교(`response.json() == {...}`)가 `note` 키가 없어 깨진다 — 같은 커밋에서 `"note": None`(또는
해당 값)을 넣어 고친다. T4에서 `Track`에 `note`가 필수 필드로 생기면 `frontend/src/lib/tracks.test.ts`,
`frontend/src/components/track-list.test.tsx`의 `track()` 픽스처 팩토리에 `note: null` 한 줄을 추가해야
타입체크가 통과한다(동작은 안 바뀐다).

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T2 |
| AC-4 | T2 |
| AC-5 | T3 |
| AC-6 | T1 |
| AC-7 | T6 |
| AC-8 | T6 |
| AC-9 | T6 |
| AC-10 | T5 |
| AC-11 | T7 |
| AC-12 | T8 |

## 태스크

### T1 트랙에 메모를 추가하고 저장·조회한다
- AC: AC-1, AC-6
- 테스트: integration — tests/test_tracks_api.py::test_add_track_accepts_and_trims_a_note (새로 추가: `POST`
  `{startTime, title, note: " 감동 레전드 구간 😭 "}` → 201, 저장된 `note`는 trim된 값), 그리고 깨지는 기존
  테스트 둘을 고친다: ::test_add_track_creates_a_manual_track(`"note": None` 추가), tests/test_timeline.py::
  test_get_timeline_includes_tracks_in_order(두 번째 트랙에 `note="메모"`를 줘서 응답에 포함되는지 직접 확인)
- 수정 파일: src/setlister/db/models.py (`TrackRecord.note`), src/setlister/tracklist/schemas.py
  (`TrackCreate.note`), src/setlister/tracklist/service.py (`add_track`이 `note` 전달), src/setlister/api/schemas.py
  (`TrackOut.note`)
- 커밋:
  ```
  feat(tracklist): add a note field to tracks

  Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
  ```
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T2 메모를 비우면 null로 저장하고, 200자를 넘으면 거절하고, PATCH로 바꾸거나 지운다
- AC: AC-2, AC-3, AC-4
- 테스트: integration — tests/test_tracks_api.py에
  1. `test_add_track_rejects_invalid_values`에 `pytest.param({"startTime": 1, "title": "x", "note": "x" * 201},
     None, id="note too long")` 추가
  2. `test_update_track_clears_optional_fields_and_rejects_invalid_results`에
     `pytest.param({"note": "x" * 201}, None, id="note too long")` 추가
  3. 새 테스트 `test_add_and_update_track_normalize_a_blank_note_to_null` (POST `note: "   "` → 저장값 `null`,
     PATCH `note: "   "` → 저장값 `null`, 둘 다 422가 아니다)
  4. 새 테스트 `test_update_track_sets_and_clears_a_note` (`PATCH {note: "x"}` → 200·저장됨, 그 다음
     `PATCH {note: null}` → 지워짐, `note`를 안 보낸 `PATCH {}`는 그대로)
- 수정 파일: src/setlister/tracklist/schemas.py (`NoteText` 타입, `TrackUpdate.note`, 두 모델이 공유하는
  빈 문자열→`None` 정규화 헬퍼)
- 커밋:
  ```
  feat(tracklist): normalize blank notes to null and cap note length

  Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
  ```
- [x] RED (5건 중 3건 N/A — `note too long` 두 케이스는 T1의 `Text`/`extra="forbid"`로 이미 422)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T3 기계 트랙의 메모가 바뀌면 정정 기록에 남는다
- AC: AC-5
- 테스트: integration — 새 테스트 `test_updating_a_machine_tracks_note_records_a_correction` (`method=segment`
  트랙을 만들고 `PATCH {note: "메모"}`만 보냄 → `TrackCorrectionRecord` 하나, `before.note is None`,
  `after.note == "메모"`, `TrackSnapshot.model_validate`로 읽음 — 016의 `test_updating_a_machine_track_records_a_correction`과 같은 패턴)
- 수정 파일: src/setlister/tracklist/schemas.py (`TrackSnapshot.note`) — `update_track`·`_snapshot`은 이미
  `model_fields_set`/`model_validate`로 동작하므로 `service.py`는 바뀌지 않는다
- 커밋:
  ```
  feat(tracklist): include note in correction snapshots

  Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
  ```
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T4 프론트엔드 트랙 타입·가드·요청 바디에 메모를 추가한다
- AC: — (선행: T5~T8이 필요로 하는 타입·가드. 자체 화면 동작은 없다)
- 테스트: frontend/src/lib/tracks.test.ts — `track()` 팩토리에 `note: null` 추가(기존 케이스 유지),
  `isTrack`의 "narrows track bodies"에 `isTrack(track({ note: "메모" }))`가 `true`, `{ ...track(), note: 5 }`가
  `false`인 케이스 추가
- 수정 파일: frontend/src/lib/tracks.ts (`Track.note`, `isTrack`의 `isStringOrNull(value.note)`,
  `TrackCreateBody.note?`, `TrackUpdateBody.note?`)
- 커밋:
  ```
  feat(web): add a note field to the track type and guard

  Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
  ```
- [x] RED  - [x] GREEN  - [x] VERIFY (`isTrackList`가 `note`를 요구하게 되면서 `job-view.test.tsx`의 트랙
  픽스처들도 `note: null`을 같이 추가했다 — tasks.md에 적지 않은 범위지만 타입 변경의 직접 결과라 같은
  커밋에 포함)  - [x] COMMIT

### T5 메모가 있는 트랙은 보기 모드에서도 메모가 보인다
- AC: AC-10
- 테스트: frontend/src/components/track-list.test.tsx — 새 `it`: 메모가 있는 트랙을 렌더하면 그 메모 텍스트가
  보인다 / 메모가 없는 트랙(기존 `SONGS` 픽스처)에는 메모 텍스트가 없다
- 수정 파일: frontend/src/components/track-list.tsx (보기 모드, `artist` 단락 아래에 `track.note`가 있을 때만
  렌더)
- 커밋:
  ```
  feat(web): show a track's note in the list

  Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
  ```
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T6 편집 폼에서 메모를 불러오고, 바뀐 메모만 저장하고, 지우면 null을 보낸다
- AC: AC-7, AC-8, AC-9
- 테스트: frontend/src/components/track-list.test.tsx — 새 `it` 3개: "수정"을 누르면 메모 입력의 초기값이
  `track.note`(없으면 빈 칸)다 / 메모만 바꿔 저장하면 `PATCH` 본문에 `note` 키만 있다(기존 "saves only edited
  fields"와 같은 패턴) / 메모를 지우고 저장하면 `body.note === null`이다(기존 "sends null when clearing
  optional fields"와 같은 패턴)
- 수정 파일: frontend/src/components/track-list.tsx (`Draft.note`, `draftOf`, 편집 폼의 `input("note", "메모")`,
  `changesOf`의 `note` 비교)
- 커밋:
  ```
  feat(web): edit a track's note

  Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
  ```
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT

### T7 댓글 내보내기 줄에 메모를 괄호로 덧붙인다
- AC: AC-11
- 테스트: frontend/src/lib/export.test.ts — `export.test.ts`의 `track()` 팩토리에 `note: null` 추가(기존
  케이스 유지), 새 `it`: 메모가 있는 트랙과 없는 트랙이 섞인 목록에서 `formatComment`는 메모 있는 줄에만
  ` (메모)`를 붙인다(아티스트 있음/없음 둘 다 확인)
- 수정 파일: frontend/src/lib/export.ts (`ExportTrack.note`, `formatComment`가 `text`에 메모를 덧붙임)
- 커밋:
  ```
  feat(web): append a track's note to the exported comment line

  Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
  ```
- [x] RED  - [x] GREEN  - [x] VERIFY (`ExportTrack`에 `note`가 생기면서 `export-buttons.test.tsx`의 트랙
  픽스처들도 `note: null`을 같이 추가했다)  - [x] COMMIT

### T8 실제 서버로 메모를 적은 트랙을 복사하면 댓글에 메모가 붙는다 (e2e)
- 유형: 확인 테스트 — T1~T7에서 이미 구현. 이전 에이전트의 미커밋 diff가 이 테스트와 일치함.
- AC: AC-12
- 테스트: e2e — frontend/e2e/manual-tracklist.spec.ts에 새 `test`: `finishedJob` → `addTrack` → "{title} 수정"
  클릭 → 메모 입력에 채움 → "저장" → "전체 복사" → 클립보드 텍스트에 `(메모)`가 붙은 그 줄이 있는지 확인
  (`addTrack`·`finishedJob` 헬퍼 재사용, 같은 파일의 기존 테스트와 같은 패턴)
- 수정 파일: frontend/e2e/manual-tracklist.spec.ts
- 커밋:
  ```
  test(e2e): copy a track's note in the exported comment

  Co-Authored-By: Claude Fable 5.1 <noreply@anthropic.com>
  ```
- [x] RED N/A (T1~T7에서 구현; 첫 실행 2 passed)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT
