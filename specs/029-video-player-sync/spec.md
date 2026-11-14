---
id: "029"
title: 영상 플레이어 재생 동기화
status: Done
milestone: Post-MVP
domains: [UI]
prd: [FR-20]
depends_on: ["005", "011", "013"]
---

# 029 영상 플레이어 재생 동기화

## 배경
결과 화면(011·013)은 트랙 목록만 보여주고 원본 영상은 보여주지 않는다. 와이어프레임 W-56은 유튜브 영상을
결과 화면에 띄우고, 트랙을 클릭하면 그 시점으로 이동하며, 재생 중인 트랙을 목록과 오버레이에서 표시한다
(W-59의 "클릭으로 해당 곡 시점 이동"과 W-73의 "재생 중" 하이라이트가 이 기능에 필요한 부분). `GET
/timeline/{id}`는 005부터 유튜브 작업의 원본 URL을 `sourceUrl`로 이미 돌려주지만(`src/setlister/api/routers/timeline.py:25`),
프론트엔드(`frontend/src/components/job-view.tsx`)는 이 필드를 읽지 않는다 — 영상 id를 뽑아낼 재료가 이미
있다는 뜻이다. 업로드 파일은 처리 후 원본을 지우므로(FR-08) 플레이어를 보일 방법이 없다.

## 사용자 스토리
- 사용자로서 결과 화면에서 영상을 보며 트랙을 확인하고, 트랙 하나를 클릭하면 그 장면으로 바로 넘어가
  듣고 싶다.

## 결정 사항
1. **영상 id는 백엔드를 고치지 않고 프론트엔드에서 뽑아낸다.** `GET /timeline/{id}`가 이미 돌려주는
   `sourceUrl`(005 계약)에 유튜브 영상 id가 들어 있다(`watch?v=`, `youtu.be/`, `/embed/`, `/shorts/` 형태 모두
   유튜브가 허용하는 링크다). 새 API 필드(`video_id`)를 추가하는 대신 순수 함수
   `videoIdFromUrl(url: string | null): string | null`로 파싱한다 — 계약을 늘리지 않고 이미 있는 데이터로
   충분하기 때문.
2. **플레이어는 유튜브 공식 IFrame Player API를 `<script src="https://www.youtube.com/iframe_api">`로 직접
   불러온다.** npm 패키지를 추가하지 않는다 — 공식 스크립트 하나로 충분하고, 이 프로젝트는 새 의존성을
   들이지 않는다는 원칙(CLAUDE.md 3.1 "구현이 하나뿐인 추상화는 만들지 않는다"와 같은 결)을 따른다.
3. **플레이어는 `platform === "youtube"`이고 영상 id를 얻었을 때만 보인다.** 업로드 작업·005 이전 작업(둘 다
   `platform`이나 `sourceUrl`이 없거나 파싱이 안 됨)은 플레이어도, 플레이어가 차지했을 빈 공간도 없다 —
   없는 기능의 자리를 빈 틀로 남기지 않는다.
4. **트랙 행을 클릭(수정·삭제 버튼 제외)하면 그 트랙의 시작 시각으로 이동해 재생한다.** 와이어프레임의
   "재생 버튼"(W-73)은 범위에서 뺀다 — 행 클릭으로 같은 동작을 하므로 버튼을 더 만들 필요가 없다(YAGNI).
   줌(W-59)도 범위 밖이다 — 이 스펙은 재생 동기화만 다룬다.
5. **재생 중 트랙 판정**: 플레이어가 `PLAYING` 상태인 동안 500ms마다 `getCurrentTime()`을 읽는다. 그 시각이
   `[시작 시각, 끝 시각)`에 속하는 트랙이 "재생 중"이다. 끝 시각이 없는 트랙은 다음 트랙의 시작 시각까지
   (마지막 트랙이면 영상 길이까지, 길이도 모르면 끝까지) 재생 중으로 본다 — 끝 시각 없는 트랙은 아직
   안 끝난 곡이라는 012·013의 기존 규칙과 같다.
6. **한 번도 재생을 시작하지 않았으면 어떤 트랙도 재생 중으로 표시하지 않는다.** 재생 시작 전의 재생
   위치(0초)를 트랙 하나에 잘못 끼워 맞추지 않기 위함.
7. **일시정지 등으로 `PLAYING`이 아니게 되면 폴링(해당 interval)만 멈추고, 마지막으로 계산된 재생 중
   표시는 그대로 둔다.** 일시정지했다고 하이라이트가 사라지면 사용자가 "어디까지 봤더라" 맥락을 잃는다.
8. **레이아웃**: 플레이어는 결과 영역("분석 결과" 섹션) 안, 트랙 목록 위에 16:9 반응형 박스(최대 너비 제한)로
   둔다 — DESIGN.md 11장의 반응형 우선 원칙(NFR-09)을 따른다.
9. **e2e에서 유튜브 작업은 실제로 만들지 않는다.** 이 저장소의 e2e는 업로드(파일) 작업만 실제로 돌리고
   (`finished-job.ts`), 재현하기 어려운 상태는 `page.route`로 `GET` 응답을 바꿔 만든다(`job-progress.spec.ts`의
   분석 중 진행률이 같은 방식). 029의 e2e도 같은 방식 — 완료된 업로드 작업의 `GET /timeline/{jobId}` 응답만
   `platform: "youtube"`·`sourceUrl`로 바꿔 플레이어 조건을 켠다. 실제 yt-dlp 다운로드를 e2e에서 돌리지
   않는다(네트워크·속도·ToS 리스크, CONTRIBUTING.md 5.4의 외부 의존성 전략과 같은 결).

10. **플레이어 준비 전 클릭은 마지막 요청을 보관하고 `onReady`에서 실행한다.** 공식 API는 스크립트 준비와
    개별 iframe 준비를 구분한다. 초기 로딩 중 누른 행의 재생 요청이 사라지거나 아직 없는 메서드를 호출하지 않도록 한다.
    언마운트 때 `destroy()`로 인스턴스를 정리하고 늦게 도착한 이벤트는 무시한다(R3·R7).
11. **iframe의 width·height를 `100%`로 지정한다.** 공식 API가 대상 div를 iframe으로 교체하므로, div의 클래스에
    기대지 않고 16:9 부모 크기를 따라가게 한다(R2). 375px에서도 동일한 비율을 유지한다.

## 요구사항
- R1. `GET /timeline/{id}`의 `sourceUrl`에서 유튜브 영상 id를 프론트엔드 순수 함수로 뽑아낸다. 백엔드·계약은
  바꾸지 않는다.
- R2. `platform === "youtube"`이고 영상 id가 있을 때만 결과 화면에 유튜브 IFrame 플레이어(공식 스크립트,
  npm 의존성 없음)가 트랙 목록 위에 16:9 반응형 박스로 보인다. 그 밖엔 플레이어도 빈 공간도 없다.
- R3. 트랙 행을 클릭(수정·삭제 버튼 제외)하면 플레이어가 그 트랙의 시작 시각으로 이동해 재생을 시작한다.
  플레이어가 없으면(R2 조건 불충족) 아무 일도 하지 않는다.
- R4. 재생 중(`PLAYING`) 500ms마다 현재 시각을 읽어, 그 시각이 속한 트랙(없으면 없음)을 계산한다. 끝
  시각이 없는 트랙은 다음 트랙의 시작 시각까지(마지막이면 영상 길이까지, 길이도 모르면 끝까지) 재생
  중으로 본다.
- R5. 재생 중인 트랙은 트랙 목록에서 "재생 중" 표시로 구분되고, 플레이어 위에는 "NOW PLAYING — <곡명 또는
  미정>" 오버레이가 보인다. 재생을 한 번도 시작하지 않았거나 현재 시각이 어느 트랙에도 속하지 않으면
  아무것도 표시하지 않는다.
- R6. 재생이 `PLAYING`에서 벗어나면 폴링을 멈추고 마지막 표시를 유지한다.
- R7. 화면을 벗어나면(언마운트) 폴링 타이머를 정리한다.
- R8. 트랙 행 재생은 키보드(Enter·Space)로도 실행할 수 있다(NFR-08).

## 수용 기준
| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | `videoIdFromUrl`: `"https://www.youtube.com/watch?v=abc123"` → `"abc123"`, `"https://youtu.be/abc123"` → `"abc123"`, `"https://www.youtube.com/embed/abc123"`·`"/shorts/abc123"` → `"abc123"`, `"https://m.youtube.com/watch?v=abc123"` → `"abc123"`, `null`·빈 문자열 `v`·호스트가 유튜브가 아님·파싱 안 되는 문자열·`/channel/xyz`(embed·shorts 아님) → `null` | R1 | unit |
| AC-2 | `trackAtTime`: 시작 전 시각 → `null`; 끝 시각 있는 트랙 구간 안 → 그 트랙, 끝 시각(경계) → 다음 트랙 또는 `null`; 끝 시각 없는 트랙 + 다음 트랙 있음 → 다음 시작 전까지 그 트랙; 끝 시각 없는 마지막 트랙 + 영상 길이 있음 → 길이 전까지 그 트랙, 길이 넘으면 `null`; 끝 시각 없는 마지막 트랙 + 길이 모름 → 항상 그 트랙; 트랙 0개 → `null` | R4 | unit |
| AC-3 | Given 작업 `platform="youtube"`이고 `sourceUrl`에서 영상 id를 얻음, Then 결과 화면에 유튜브 플레이어 컨테이너가 보인다 | R2 | unit |
| AC-4 | Given `platform="upload"` 또는 영상 id를 못 얻음(005 이전 작업 포함), Then 플레이어도 빈 공간도 없다 | R2 | unit |
| AC-5 | Given 플레이어가 있는 화면에서 트랙 행(본문)을 클릭, Then 플레이어의 `seekTo`가 그 트랙의 시작 시각으로, `playVideo`가 호출된다. "수정"·"삭제" 버튼 클릭은 이 동작을 일으키지 않는다 | R3 | unit |
| AC-6 | Given 플레이어가 없는 화면, When 트랙 행을 클릭, Then 아무 요청·호출도 일어나지 않는다 | R3 | unit |
| AC-7 | Given 재생 중이고 현재 시각이 트랙 A 구간, Then 트랙 A에 "재생 중" 표시가 보이고 오버레이가 "NOW PLAYING — A.title"(곡명 없으면 "미정")이다 | R5 | unit |
| AC-8 | Given 아직 재생을 시작하지 않음, Then 어떤 트랙에도 "재생 중" 표시가 없고 오버레이도 없다 | R5, R6 | unit |
| AC-9 | Given 재생 중 트랙 A가 표시된 상태에서 재생이 멈춤(`PLAYING`이 아니게 됨), Then 더 이상 시각을 읽지 않지만(폴링 정지) 트랙 A 표시는 그대로다 | R6 | unit |
| AC-10 | Given 화면이 언마운트됨, Then 폴링 타이머가 더 이상 동작하지 않는다(정리됨) | R7 | unit |
| AC-11 | Given 트랙 행에 포커스가 있는 상태, When Enter 또는 Space, Then 클릭과 같은 동작(`seekTo`+`playVideo`)이 일어난다 | R8 | unit |
| AC-12 | Given 실제로 띄운 유튜브 작업 결과 화면, Then 플레이어 컨테이너가 보인다. Given 업로드 작업 결과 화면, Then 플레이어 컨테이너가 없다 | R2 | e2e |
| AC-13 | Given `page.addInitScript`로 주입한 `window.YT` 스텁, When 트랙 행을 클릭, Then 스텁 플레이어의 `seekTo`가 호출된다 | R3 | e2e |

## 계약
[contract.md](contract.md). 도메인 계약 변경 없음 — 이 스펙은 UI 전용(화면·프론트엔드 내부 인터페이스)이고
`tracklist.md`·`ingestion.md`의 불변식을 건드리지 않는다.

## 데이터 변경
없음. [docs/erd.md](../../docs/erd.md) 변경 없음 — `GET /timeline/{id}`의 기존 `sourceUrl` 필드만 프론트엔드가
처음으로 읽는다.

## 범위 밖
- 업로드 작업의 플레이어(원본 삭제로 불가능, FR-08).
- 영상 줌, 파형 시각화(W-58), 검색·필터(W-67) — 다른 Post-MVP 후보.
- 트랙 행의 별도 "재생" 버튼(W-73 일부) — 행 클릭으로 대체.
- 유튜브 플레이어 품질·광고·자동재생 정책 등 유튜브 쪽 동작.

## 미결 사항
없음.

## 검증 기록
- 날짜: 2026-11-14 (Asia/Seoul).
- 구현 검증 범위: `843ee6b..5d7a9ca` (첫 구현 커밋의 부모부터 최종 e2e 태스크까지).
- 전제: T1~T10 및 선행 보완 T9a·T9b·T9c 체크 완료, 구현 변경 커밋 완료, 검증 시작 시 작업 트리 clean.
- 고정 백엔드 순서: ruff check → ruff format --check (184 files) → mypy (45 source files) → unit → integration → 전체 coverage → e2e. 전부 통과.
- 고정 프론트 순서: lint → typecheck → Vitest → production build → 전체 Playwright. 전부 통과.
- Vitest의 에이전트용 기본 출력이 100% 파일을 숨기므로, `/tmp/setlister-029/vitest-verify.config.mts`에서 기존 설정·100% 기준을 상속하고 reporter의 `skipFull: false`만 지정했다. verbose 출력에서 아래 AC 테스트 이름을 확인했다.

```text
pytest unit: 187 passed, 139 deselected, 8 warnings
pytest integration: 135 passed, 191 deselected, 2 warnings
pytest 전체: 322 passed, 4 deselected, 8 warnings
pytest e2e 재검증: 4 passed, 322 deselected, 2 warnings
Vitest Test Files 30 passed (30)
Vitest Tests 187 passed (187)
Playwright 대상 파일 2 passed (19.6s)
Playwright 전체 21 passed (39.2s)
```

백엔드 파일별 커버리지 원문:

```text
Name                                           Stmts   Miss Branch BrPart  Cover   Missing
------------------------------------------------------------------------------------------
src/setlister/__init__.py                          0      0      0      0   100%
src/setlister/api/__init__.py                      0      0      0      0   100%
src/setlister/api/auth.py                         50      0      8      0   100%
src/setlister/api/e2e_session.py                  32      0      6      0   100%
src/setlister/api/main.py                         29      0      0      0   100%
src/setlister/api/ownership.py                    16      0      2      0   100%
src/setlister/api/routers/__init__.py              0      0      0      0   100%
src/setlister/api/routers/auth.py                 38      0      2      0   100%
src/setlister/api/routers/jobs.py                 92      0     16      0   100%
src/setlister/api/routers/songs.py                17      0      2      0   100%
src/setlister/api/routers/timeline.py             13      0      0      0   100%
src/setlister/api/routers/tracks.py               34      0      2      0   100%
src/setlister/api/schemas.py                      76      0      0      0   100%
src/setlister/api/seed.py                         17      0      2      0   100%
src/setlister/catalog/__init__.py                  0      0      0      0   100%
src/setlister/catalog/models.py                   13      0      0      0   100%
src/setlister/catalog/seed_catalog.py              9      0      0      0   100%
src/setlister/db/__init__.py                       0      0      0      0   100%
src/setlister/db/database.py                      22      0      4      0   100%
src/setlister/db/models.py                       102      0      0      0   100%
src/setlister/features/__init__.py                 0      0      0      0   100%
src/setlister/features/base.py                     6      0      0      0   100%
src/setlister/features/chroma.py                  17      0      2      0   100%
src/setlister/features/datacos_loader.py          16      0      6      0   100%
src/setlister/features/synthetic.py               25      0      2      0   100%
src/setlister/index/__init__.py                    0      0      0      0   100%
src/setlister/index/vector_store.py               56      0     18      0   100%
src/setlister/ingest/__init__.py                   0      0      0      0   100%
src/setlister/ingest/ffmpeg.py                    31      0      6      0   100%
src/setlister/ingest/orchestrator.py              23      0      2      0   100%
src/setlister/ingest/pipeline.py                  82      0      8      0   100%
src/setlister/ingest/resume.py                    40      0     10      0   100%
src/setlister/ingest/retry.py                     13      0      4      0   100%
src/setlister/ingest/size_check.py                29      0      8      0   100%
src/setlister/ingest/youtube.py                   19      0      6      0   100%
src/setlister/pipeline/__init__.py                 0      0      0      0   100%
src/setlister/pipeline/build_reference_db.py      28      0      2      0   100%
src/setlister/pipeline/compare_audio.py           18      0      0      0   100%
src/setlister/pipeline/evaluate.py                42      0     12      0   100%
src/setlister/segmentation/__init__.py             0      0      0      0   100%
src/setlister/segmentation/spans.py               40      0      8      0   100%
src/setlister/segmentation/store.py               21      0      0      0   100%
src/setlister/tracklist/__init__.py                0      0      0      0   100%
src/setlister/tracklist/schemas.py                33      0      4      0   100%
src/setlister/tracklist/service.py                57      0     16      0   100%
------------------------------------------------------------------------------------------
TOTAL                                           1156      0    158      0   100%
```

프론트 파일별 커버리지 원문:

```text
----------------------|---------|----------|---------|---------|-------------------
File                  | % Stmts | % Branch | % Funcs | % Lines | Uncovered Line #s
----------------------|---------|----------|---------|---------|-------------------
All files             |     100 |      100 |     100 |     100 |
 app                  |     100 |      100 |     100 |     100 |
  fonts.ts            |     100 |      100 |     100 |     100 |
  layout.tsx          |     100 |      100 |     100 |     100 |
  page.tsx            |     100 |      100 |     100 |     100 |
 app/jobs/[jobId]     |       0 |        0 |       0 |       0 |
  page.tsx            |       0 |        0 |       0 |       0 |
 app/login            |     100 |      100 |     100 |     100 |
  page.tsx            |     100 |      100 |     100 |     100 |
 components           |     100 |      100 |     100 |     100 |
  app-shell.tsx       |     100 |      100 |     100 |     100 |
  comment-preview.tsx |     100 |      100 |     100 |     100 |
  copy-button.tsx     |     100 |      100 |     100 |     100 |
  export-buttons.tsx  |     100 |      100 |     100 |     100 |
  job-list.tsx        |     100 |      100 |     100 |     100 |
  job-progress.tsx    |     100 |      100 |     100 |     100 |
  job-view.tsx        |     100 |      100 |     100 |     100 |
  logo.tsx            |     100 |      100 |     100 |     100 |
  platform-badge.tsx  |     100 |      100 |     100 |     100 |
  result-area.tsx     |     100 |      100 |     100 |     100 |
  result-header.tsx   |     100 |      100 |     100 |     100 |
  sidebar.tsx         |     100 |      100 |     100 |     100 |
  submit-panel.tsx    |     100 |      100 |     100 |     100 |
  topbar.tsx          |     100 |      100 |     100 |     100 |
  track-form.tsx      |     100 |      100 |     100 |     100 |
  track-list.tsx      |     100 |      100 |     100 |     100 |
  video-player.tsx    |     100 |      100 |     100 |     100 |
 lib                  |     100 |      100 |     100 |     100 |
  auth.ts             |     100 |      100 |     100 |     100 |
  clipboard.ts        |     100 |      100 |     100 |     100 |
  export.ts           |     100 |      100 |     100 |     100 |
  format.ts           |     100 |      100 |     100 |     100 |
  guards.ts           |     100 |      100 |     100 |     100 |
  job-status.ts       |     100 |      100 |     100 |     100 |
  segments.ts         |     100 |      100 |     100 |     100 |
  timecode.ts         |     100 |      100 |     100 |     100 |
  tracks.ts           |     100 |      100 |     100 |     100 |
  youtube.ts          |     100 |      100 |     100 |     100 |
----------------------|---------|----------|---------|---------|-------------------

=============================== Coverage summary ===============================
Statements   : 100% ( 547/547 )
Branches     : 100% ( 483/483 )
Functions    : 100% ( 154/154 )
Lines        : 100% ( 474/474 )
================================================================================
```

`app/jobs/[jobId]/page.tsx`의 0 표시는 기존 `v8 ignore`로 실행 라인이 없는 얇은 async 래퍼다(CONTRIBUTING.md 5.6). 이번 스펙에서 제외 규칙을 추가하지 않았다. 실제 `/jobs/<id>` 및 잘못된 id 경로는 Playwright가 통과했다.

| AC | 실행된 테스트 | 결과 |
|---|---|---|
| AC-1 | youtube.test.ts — extracts a YouTube video id from a URL | 통과 |
| AC-2 | tracks.test.ts — finds the track playing at a given time | 통과 |
| AC-3 | result-area.test.tsx — shows the player when a video id is given; job-view.test.tsx — shows the video player for a youtube job with a parseable source url | 통과 |
| AC-4 | result-area.test.tsx — shows nothing in its place when there is no video id; job-view.test.tsx — shows no player for an upload job / shows no player when the source url cannot be parsed | 통과 |
| AC-5 | track-list.test.tsx — plays a track when its row is clicked, but not through the edit/delete buttons; result-area.test.tsx — seeks the stubbed player on a track click, highlights it while playing, and keeps the highlight when paused; video-player.test.tsx — keeps only the latest seek until the player is ready and ignores a repeated nonce | 통과 |
| AC-6 | track-list.test.tsx — does nothing when there is no player | 통과 |
| AC-7 | track-list.test.tsx — marks the now-playing track; video-player.test.tsx — shows the now-playing overlay only when given a label; result-area.test.tsx — shows the untitled fallback and clears the indicator outside any track | 통과 |
| AC-8 | result-area.test.tsx — marks no track as playing before playback starts | 통과 |
| AC-9 | result-area.test.tsx — seeks the stubbed player on a track click, highlights it while playing, and keeps the highlight when paused; video-player.test.tsx — polls the current time only while playing, and stops on unmount | 통과 |
| AC-10 | video-player.test.tsx — polls the current time only while playing, and stops on unmount / destroys an unmounted player and ignores late ready and state events | 통과 |
| AC-11 | track-list.test.tsx — plays a track row with the keyboard | 통과 |
| AC-12 | video-player.spec.ts — shows a youtube player and seeks it when a track row is clicked / shows no video player for an upload job | 통과 |
| AC-13 | video-player.spec.ts — shows a youtube player and seeks it when a track row is clicked | 통과 |

- 계약 대조: `videoIdFromUrl`의 정확한 호스트·경로 규칙, `trackAtTime`의 반열린 구간·null 끝 시각 처리, `window.YT` 최소 타입, API 1회 로드, onReady·최신 seek·nonce 중복 방지, PLAYING 동안 500ms 폴링, 언마운트 destroy·늦은 이벤트 무시가 계약과 일치한다.
- 화면 대조: youtube + 영상 id일 때만 플레이어, 업로드·null/파싱 불가 URL에서는 빈 공간 없이 생략. "재생 중"·"NOW PLAYING — <곡명 또는 미정>" 및 Enter·Space 조작 일치. 편집·삭제 버튼은 재생 텍스트 블록의 형제이므로 재생 호출과 분리된다.
- API·ERD·도메인: 기존 GET /timeline/{id}의 sourceUrl 사용. 백엔드·DB 스키마·도메인 불변식·의존성 변경 없음. 변경 소스에 any·@ts-ignore·type: ignore 및 단일 구현용 추상화 추가 없음. 화면 색은 기존 토큰 사용(오프라인 e2e iframe의 테스트용 색 제외).
- 데이터: 백엔드 e2e 전 `sqlite3 -readonly data/setlister.db "select id,status from sources;"` 결과 0행. 수동 DB 변경 없음. 프론트 e2e는 data/e2e.db·data/e2e-sources, 업로드/ffmpeg와 테스트 세션 CLI 사용. yt-dlp 실네트워크 경로를 실행하지 않았다.
- 락: 모든 e2e를 mkdir 락으로 실행했다. 첫 백엔드 e2e는 4 passed 후 zsh의 예약 변수 status 때문에 정리가 실패했다. 대기 중 락 해제를 관찰한 뒤 재획득했고, 이후 Bash 래퍼로 백엔드 e2e·대상 Playwright·전체 Playwright의 성공 및 rmdir까지 확인했다. 직접 stale 락을 제거한 횟수는 0회.
- UI 확인: Playwright가 실제 FastAPI + Next production 서버를 시작했다(launch.json의 동일 포트, 전용 e2e 환경). 완료된 업로드 작업의 타임라인 GET 응답만 youtube/sourceUrl로 변경하고 YT를 오프라인 iframe 스텁으로 주입했다. 스크린샷을 직접 열어 라이트·다크 1280px와 두 테마 375px의 문구·배치·오버레이·강조를 확인했다. 16:9, iframe과 부모 치수 일치, 가로 넘침 없음, pageerror/console error 0을 e2e에서도 단언했다.
- 스크린샷(미커밋): `/tmp/setlister-029/light.png`, `dark.png`, `mobile-light.png`, `mobile-dark.png`, `upload-mobile-light.png`. 마지막 것은 업로드에서 플레이어 빈 공간 없이 제목 바로 아래 추가 폼이 오는 상태다.
- 확인 못 함: 실제 YouTube 영상의 외부 네트워크 재생·광고·자동재생 정책. 합의한 스텁 전략과 범위 밖 결정에 따라 실제 서비스는 호출하지 않았다.
- 미완료: 없음. 추가 제품 결정은 결정 10·11에 이유와 함께 기록했고, 기존 결정 1~9를 유지했다.
