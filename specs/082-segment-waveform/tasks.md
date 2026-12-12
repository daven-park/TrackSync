# 082 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나
(CONTRIBUTING.md 5.1). 모든 수용 기준은 아래 표에서 태스크 하나 이상에 연결돼야 한다.

공통
- **구현은 Codex**(codex-relay). 문서(PRD FR-26, ERD `source_loudness`, 계약 색인, 구간 도메인 계약, DESIGN.md)는 스펙 정의 커밋 `6b9de62`에서 갱신했다.
- 백엔드 VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest`(커버리지 100%).
  프런트 VERIFY: `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test`(Node 22 `PATH=$HOME/.nvm/versions/node/v22.21.1/bin:$PATH`).
- `ingest`는 `numpy`·`soundfile` 등을 import하지 않는다(아키텍처 가드). 음량은 ffmpeg 출력으로 잰다. 백엔드 테스트는 `tests/test_ffmpeg.py`처럼 `subprocess.run`을 흉내 내 ffmpeg 출력을 주고, 실제 `data/`를 건드리지 않는다.
- 값·문구·클래스는 [contract.md](contract.md)에서 **그대로 복사**. 프런트 응답 가드는 `as` 없이.
- 새 props(`loudness`·`tracks`)는 **선택 prop**이라 기존 렌더는 그대로 컴파일된다(계약).

## 기존 테스트 변경
- T3: `tests/test_timeline.py:178`의 응답 전체 비교에 `"loudness": None`을 더한다(행이 없는 작업).
- T6: `frontend/src/components/segment-timeline.test.tsx`
  - `:63` `expect(cursor.parentElement).toBe(screen.getByTestId("segment-bar"))` → 커서의 부모는 막대 안 "잘리는 내용" 감싸개, 그 감싸개의 부모가 `segment-bar`.
  - `:105-107` 막대가 `aria-hidden="true"`이고 `h-10`·`overflow-hidden`·`rounded-lg`·`bg-surface-container`를 갖는다는 기대 → 막대는 `relative w-full h-14`(음량 없음), `aria-hidden` 없음, 감싸개가 `absolute inset-0 overflow-hidden rounded-lg bg-surface-container`.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T4 |
| AC-6 | T6 |
| AC-7 | T7 |
| AC-8 | T7 |
| AC-9 | T8 |
| AC-10 | T9 |
| AC-11 | T6 |
| AC-12 | T10 |
| AC-13 | T3, T10 (VERIFY와 spec-verify) |
| AC-14 | (문서 — 스펙 정의 커밋에서 갱신, spec-verify에서 확인) |
| AC-15 | T11, (설계 대조 점검·spec-verify 스크린샷) |

## 태스크

### T1 ffmpeg 출력으로 1초 단위 음량을 만들고 청크를 이어 붙인다
- 담당: Codex
- AC: AC-1, AC-2
- 테스트: unit — tests/test_loudness.py (새 파일. `test_loudness_per_second_reads_ffmpeg_rms`: AC-1 — `patch("subprocess.run", return_value=…)`로 계약 형식의 stdout(`frame:… pts_time:…` 줄과 `lavfi.astats.Overall.RMS_level=-inf` / `=-9.03` 줄)을 주고 결과, 호출 인자에 `-af`와 `RMS_FILTER`, 실패(returncode 1) → `RuntimeError`;
  `test_stitch_loudness_gives_the_overlap_to_the_next_chunk`: AC-2 — `loudness_per_second`를 흉내 내(청크 경로별로 다른 값 목록) 두 청크 0~615·600~1215 → 길이 1215, 600~614번째가 둘째 청크 값)
- 수정 파일: src/setlister/ingest/loudness.py
- 메모: 계약 "음량 계산". `numpy` 금지(아키텍처 가드). `TARGET_SAMPLE_RATE`는 `setlister.ingest.ffmpeg`에서 가져온다. 함수 둘, 클래스·Protocol 없음.
- 커밋: feat(ingest): compute per-second loudness from chunk audio
- [x] RED (loudness 모듈 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (d0c95b5)

### T2 처리를 마칠 때 오디오를 지우기 전에 음량을 저장한다
- 담당: Codex
- AC: AC-3
- 테스트: integration — tests/test_upload_pipeline.py (`test_finalize_saves_loudness_before_removing_audio`: 청크 파일 두 개를 `touch`로 만든 작업에서 `pipeline.stitch_loudness`를 흉내 내(`monkeypatch`, 예: `[1, 2, 3]`) `finalize_source` → `source_loudness` 행의 값이 그 목록, 흉내에 넘어간 (경로, start, end) 목록 확인; `test_finalize_skips_loudness_when_chunk_audio_is_missing`: 파일 없는 청크 → 행 없음, 상태는 기존과 같은 끝 상태)
- 수정 파일: src/setlister/db/models.py, src/setlister/ingest/pipeline.py
- 메모: 계약 "데이터"·"저장". `SourceLoudnessRecord`는 `ShareLinkRecord` 근처. `session.merge`로 다시 처리 시 덮어씀. 실패는 `logger.warning` 후 계속(작업을 실패로 만들지 않는다). 기존 파이프라인 테스트(없는 청크 경로)는 그대로 통과해야 한다.
- 커밋: feat(ingest): save loudness before deleting a job's audio
- [x] RED (음량 저장 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (b29ed7d)

### T3 타임라인 응답이 음량을 준다
- 담당: Codex
- AC: AC-4, AC-13
- 테스트: integration — tests/test_timeline.py (`test_timeline_includes_loudness_when_saved`: 행이 있는 작업 → `loudness` 정수 배열, 없는 작업 → `None`)
- 수정 파일: src/setlister/api/routers/timeline.py, src/setlister/api/schemas.py
- 메모: 계약 "API". "기존 테스트 변경" T3 항목.
- 커밋: feat(api): include loudness in the timeline
- [x] RED (loudness 필드 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (5420c5f)

### T4 프런트가 음량을 검사하고 줄이고 시각의 라벨을 찾는다
- 담당: Codex
- AC: AC-5
- 테스트: unit — frontend/src/lib/segments.test.ts (`it("checks, downsamples and labels", …)`: `isLoudness`([0,100] 참, [101]·[1.5]·["a"] 거짓), `downsampleMax` AC-5, `labelAt` 경계(start 포함·end 제외)·없음 null, `SEGMENT_FILL`·`UNCLASSIFIED_FILL`이 계약과 같다)
- 수정 파일: frontend/src/lib/segments.ts
- 메모: 계약 "프런트 `lib/segments.ts` 추가".
- 커밋: feat(ui): check, downsample and label loudness
- [x] RED (함수 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (d1386be)

### T5 결과 화면이 음량과 트랙을 감지 구간 카드에 넘긴다
- 담당: Codex
- AC: AC-6
- 테스트: unit — frontend/src/components/job-view.test.tsx (`it("passes the timeline loudness through", …)`: timeline 응답에 `loudness: [10, 20]`이면 결과 영역이 그려지고, `loudness: [500]`이면 "작업 상태를 불러오지 못했어요", 필드가 없어도 그려진다), frontend/src/components/result-area.test.tsx (`it("hands loudness and tracks to the segment timeline", …)`: 이 테스트에서만 `./segment-timeline`을 흉내 내 받은 `loudness`·`tracks` props를 확인)
- 수정 파일: frontend/src/components/job-view.tsx, frontend/src/components/result-area.tsx, frontend/src/components/segment-timeline.tsx
- 메모: 계약 "작업 화면·결과 영역". `segment-timeline.tsx`는 **Props에 선택 prop 두 개(`loudness?`·`tracks?`)를 선언만** 한다(그리기는 T6~T9). 흉내는 `vi.mock`을 파일 맨 위에 두면 다른 테스트에도 걸리므로, 이 테스트만 `vi.doMock`+동적 import를 쓰거나 별도 describe에서 `vi.spyOn`으로 모듈 함수를 감싼다(기존 테스트 기대는 바꾸지 않는다).
- 커밋: feat(ui): pass loudness and tracks to the segment timeline
- [x] RED (prop 전달 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (454731c)

### T6 감지 구간 카드가 음량이 있으면 구간 색 파형을, 없으면 다듬은 칸 막대를 그린다
- 담당: Codex
- AC: AC-6, AC-11
- 테스트: unit — frontend/src/components/segment-timeline.test.tsx (`it("draws a loudness waveform coloured by segment", …)`: AC-6 — `getByRole("img", { name: "음량 파형" })`, `rect` 240개, 0~600초 막대 `fill-secondary`, 구간 밖 `fill-outline-variant`, 막대 `h-20`;
  `it("polishes the block bar without loudness", …)`: AC-11)
- 수정 파일: frontend/src/components/segment-timeline.tsx
- 메모: 계약 "`SegmentTimeline` 변경"의 막대 구조(감싸개·svg·칸 span·커서). 확대/축소·마커·말풍선은 T7~T9. "기존 테스트 변경" T6 항목.
- 커밋: feat(ui): draw a loudness waveform in the segment timeline
- [x] RED (파형·다듬은 막대 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (a31c52c)

### T7 감지 구간 카드를 확대·축소하고 보기 위치를 옮긴다
- 담당: Codex
- AC: AC-7, AC-8
- 테스트: unit — frontend/src/components/segment-timeline.test.tsx (`it("zooms and pans the visible window", …)`: AC-7 — 버튼 "확대"·"축소", "4×" 표시, 눈금, `getByRole("slider", { name: "보기 위치" })` `fireEvent.change`; `it("seeks within the zoomed window", …)`: AC-8 — 기존 `getBoundingClientRect` 흉내)
- 수정 파일: frontend/src/components/segment-timeline.tsx
- 메모: 계약의 `zoom`·`viewStart`·`span`·`pct`·머리 줄 버튼·슬라이더. 아이콘 `ZoomIn`·`ZoomOut`.
  커서: 계약 갱신(2026-12-05 T7 STOPPED 뒤) — 먼저 0~end로 자르고(079), 보이는 구간(양 끝 포함) 안일 때만 그린다. 그래서 기존 "marks the current position"(1×에서 -50→0%, 1500→100%)은 그대로 통과해야 하고, 새 테스트에 "4×·보기 시작 600에서 currentTime 300이면 커서 없음, 600이면 0%"를 더한다.
- 커밋: feat(ui): zoom and pan the segment timeline
- [x] RED (확대/축소 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (19ba1cb)

### T8 감지 구간 막대에 곡 시작 마커가 있고 누르면 이동한다
- 담당: Codex
- AC: AC-9
- 테스트: unit — frontend/src/components/segment-timeline.test.tsx (`it("marks titled tracks and seeks from a marker", …)`: AC-9 — 마커 버튼 이름·`style.left`·클릭 시 `onSeek`·막대 클릭 핸들러는 불리지 않음(`stopPropagation`)·확대 시 구간 밖 마커 없음·`onSeek` 없으면 비활성)
- 수정 파일: frontend/src/components/segment-timeline.tsx
- 메모: 계약의 트랙 마커. 트랙 픽스처는 track-list.test.tsx 모양.
- 커밋: feat(ui): mark track starts on the segment timeline
- [x] RED (마커 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (5782ea5)

### T9 감지 구간 막대에 마우스를 올리면 시각과 라벨 말풍선이 뜬다
- 담당: Codex
- AC: AC-10
- 테스트: unit — frontend/src/components/segment-timeline.test.tsx (`it("shows a time and label tooltip on hover", …)`: AC-10 — `fireEvent.mouseMove(bar, { clientX: 100 })` → "05:00 · 완곡 가창", 구간 밖 → "· 분류 안 됨", `mouseLeave` → 없음, 말풍선 `style.left`가 5%~95%로 잘림)
- 수정 파일: frontend/src/components/segment-timeline.tsx
- 메모: 계약의 말풍선.
- 커밋: feat(ui): show a hover tooltip on the segment timeline
- [x] RED (말풍선 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (8dce606)

### T10 실제 서버로 파형·확대·마커 이동이 된다
- 담당: Codex
- AC: AC-12, AC-13
- 테스트: e2e — frontend/e2e/segment-waveform.spec.ts (새 파일. `e2e/segment-timeline.spec.ts`의 YouTube 흉내와 `/timeline` 가로채기를 따라, 응답에 구간·`loudness`(1200개, 예: `Array.from({length:1200},(_,i)=> (i*7)%100)`)·트랙(곡명 있는 트랙 하나 `startTime: 300`)·유튜브 플랫폼·`durationSeconds: 1200`을 넣는다.
  "음량 파형" svg 보임 → "확대" 클릭 뒤 눈금 끝 "10:00" → "축소" → 마커 버튼 클릭 시 `__ytCalls`에 `seekTo` 300)
- 수정 파일: frontend/e2e/segment-waveform.spec.ts
  - 유형: 확인 테스트 — T1~T9 뒤 처음부터 통과한다. 가드 확인: 마커 기대 시각을 301로 바꿔 실패를 확인하고 되돌린다(보고서에 적기).
- 메모: VERIFY에 이 스펙과 전체 `pnpm --dir frontend test:e2e`, 백엔드 `uv run pytest`(AC-13). 포트 8000·3000이 쓰이고 있으면 STOPPED(끄지 않는다).
- 커밋: test(e2e): explore the loudness waveform
- [x] RED N/A (확인 테스트, 가드: 마커 기대 301 → 1 failed)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (80ef3d5)

### T11 fix: 확대/축소 아이콘과 트랙 마커가 파형 위에서 가볍게 보인다
- 담당: Codex
- AC: AC-15
- 테스트: unit — frontend/src/components/segment-timeline.test.tsx (`it("keeps the zoom icons small and the markers light", …)`: 두 버튼 안 `svg`가 `size-4`·`shrink-0`(`ICON`), 마커가 `top-1`·`size-2.5`·`rounded-full`·`ring-2`·`ring-surface-container-lowest`이고 `rounded-b-sm`·`h-3`·`w-3`이 없다)
- 수정 파일: frontend/src/components/segment-timeline.tsx
- 메모: 계약 "`SegmentTimeline` 변경"의 확대/축소 버튼·트랙 마커 줄(2026-12-05 설계 대조 점검). 기존 테스트 변경: 같은 파일 `:69`의 마커 클래스 기대(`"top-0", "h-3", "w-3", "rounded-b-sm"`)를 새 클래스(`"top-1", "size-2.5", "rounded-full", "ring-2", "ring-surface-container-lowest"`)로 바꾼다(T8이 고정한 기대). `:106-107`의 아이콘 이름 기대는 그대로 통과.
- 커밋: fix(ui): lighten the segment timeline markers and zoom icons
- [x] RED (마커 네모·아이콘 크기 없음)  - [x] GREEN  - [x] VERIFY  - [x] COMMIT (222d866)
