# 078 계약 — 결과 화면 2단

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 색·모양은 [075 계약](../075-service-theme/contract.md)과 `frontend/src/components/ui.ts` 상수,
아이콘은 [077 계약 "아이콘"](../077-home-extras/contract.md#아이콘-lucide-react) 규칙(`aria-hidden="true"`, `ICON`)을 쓴다. hex·임의 색 금지. API 변경 없음.
시안: `~/Downloads/tracksync_UI/_1/screen.png`(구조 기준, 색·문구는 기준 아님).

**배치 규칙(077 교훈)**: 아이콘을 글자 앞에 둘 때 감싸는 요소는 `inline-flex items-center gap-*`(또는 `flex`)이고, flex 안 글자가 여러 조각(글자 + `<code>` 등)이면 `<span>` 하나로 감싼다.

## 화면 구조

```
main (job-view.tsx)  mx-auto flex w-full max-w-6xl flex-col gap-6 p-4 break-keep md:p-8      ← max-w-3xl에서 바뀜
├─ 문제/실패/부분/진행 안내 (그대로)
├─ <ResultHeader/>  (아래 "헤더 카드")
└─ <ResultArea/>    (아래 "결과 영역")
```

## 헤더 카드 (`frontend/src/components/result-header.tsx`)

props는 그대로다.

```
section aria-label="작업 요약"  CARD flex flex-col gap-4 p-4 md:flex-row md:items-center md:p-6 break-keep
├─ (isHttpsUrl(thumbnailUrl)) div relative shrink-0 self-start   (self-start: 좁은 화면의 세로 배치에서 감싸개가 칸 폭으로 늘어나 배지가 썸네일 밖 오른쪽 끝에 붙지 않게 — 2026-12-04 설계 대조 점검)
│     <Thumbnail url alt="영상 썸네일" width={160} height={90} />
│     + (durationSeconds !== null) span  absolute right-1 bottom-1 rounded px-1 font-mono text-xs tabular-nums bg-surface-container-lowest/90 text-on-surface
│         글자 = formatTimestamp(durationSeconds, durationSeconds >= 3600)
├─ div flex min-w-0 flex-1 flex-col gap-2
│   ├─ div flex flex-wrap items-center gap-x-3 gap-y-1 text-sm     PlatformBadge · 채널 · 상태 라벨(JOB_STATUS) · "분석 완료 {formatDateTime}"   (각 조건 그대로)
│   ├─ h1  line-clamp-2 text-xl font-bold tracking-tight break-words text-on-surface md:text-2xl   {title ?? "제목 없음"}
│   └─ div flex flex-wrap items-center gap-x-4 gap-y-1 text-sm tabular-nums text-on-surface-variant
│        ├─ span inline-flex items-center gap-1.5  <ListMusic/> "총 {trackCount}곡"
│        ├─ (untitledCount > 0) span  "곡명 미정 {untitledCount}개"
│        ├─ (singingSeconds > 0) span inline-flex items-center gap-1.5  <Mic/> "총 가창시간 {formatDuration}"
│        └─ (durationSeconds !== null) span inline-flex items-center gap-1.5  <Clock/> "영상 길이 {formatDuration}"
└─ div shrink-0   <CopyButton text={commentText} label="타임스탬프 복사" className={BUTTON_OUTLINE_SM} icon={Copy} />
```
- 지금 위 줄에 있던 길이 span(`formatDuration`)은 통계 줄의 "영상 길이"로 옮긴다(글자가 "영상 길이 4시간 12분"이 된다).

## 복사 버튼 (`frontend/src/components/copy-button.tsx`)

```tsx
type Props = { text: string; label: string; className: string; icon?: LucideIcon };
```
- `icon`이 있으면 버튼 안 글자 앞에 `<Icon aria-hidden="true" className={ICON} />`.
- 성공 알림(토스트): `span role="status"`, 클래스
  `fixed bottom-6 left-1/2 z-50 inline-flex -translate-x-1/2 items-center gap-2 rounded-full border border-outline-variant bg-surface-container-highest px-4 py-2 text-sm font-semibold text-on-surface shadow-lg`,
  안에 `<CircleCheck aria-hidden="true" className="size-4 shrink-0 text-tertiary" />` + "클립보드에 복사했어요". 2초(`NOTICE_MS`) 뒤 사라지는 규칙 그대로.
- 실패 알림은 지금 그대로(버튼 옆 `span role="alert" text-error`).

## 결과 영역 (`frontend/src/components/result-area.tsx`)

props는 그대로다. `nowPlaying` 계산·`seekRequest`·`onChange` 연결도 그대로.

```
section aria-label="분석 결과"
   videoId !== null → className="grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] lg:items-start"
   videoId === null → className="flex flex-col gap-6"
├─ (videoId !== null) div flex flex-col gap-4 lg:sticky lg:top-6
│     ├─ <VideoPlayer videoId seekRequest onTimeUpdate />          (nowPlayingLabel prop 없음)
│     └─ <NowPlayingCard track={nowPlaying} index={nowPlaying ? tracks.indexOf(nowPlaying) + 1 : null} />
└─ div flex min-w-0 flex-col gap-6
      ├─ <CopyCard text={formatComment(input)} input={input} onAddTrack={focusAddTrack} />
      ├─ div CARD flex flex-col gap-4 p-4 md:p-6
      │     ├─ h2 flex items-center gap-2 text-lg font-semibold text-on-surface   <ListMusic className="size-5 shrink-0 text-secondary"/> "트랙" <span class="text-sm font-normal text-on-surface-variant">{tracks.length}개</span>
      │     ├─ <TrackList … />   (props 그대로)
      │     └─ <TrackForm … />   (props 그대로)
      └─ <CommentPreview text={formatComment(input)} />
```
- `focusAddTrack`: `document.getElementById(ADD_TRACK_START_ID)`를 `scrollIntoView({ block: "center" })`하고 `focus()`한다(없으면 아무것도 안 함).
- 지금의 바깥 `CARD` 감싸기와 맨 위 h2 "트랙"은 없어진다(h2 "트랙"은 트랙 카드 안으로).

## 지금 재생 중 카드 (`frontend/src/components/now-playing-card.tsx`, 새)

```tsx
export function NowPlayingCard({ track, index }: { track: Track | null; index: number | null }): JSX.Element
```
```
section aria-label="지금 재생 중"  CARD flex items-center gap-4 p-4
├─ span aria-hidden="true"  grid size-12 shrink-0 place-items-center rounded-xl
│     track 있음: bg-primary-container text-on-primary-container  <AudioLines className="size-6"/>
│     track 없음: bg-surface-container text-on-surface-variant     <Play className="size-6"/>
└─ div flex min-w-0 flex-col gap-0.5
      track 있음:
        p  font-mono text-xs font-semibold tracking-wide text-secondary   "#{index} NOW PLAYING"
        p  truncate text-lg font-semibold text-on-surface                  {track.title ?? "곡명 미정"}
        (track.artist) p truncate text-sm text-on-surface-variant          {track.artist}
      track 없음:
        p  text-sm text-on-surface-variant   "트랙을 누르면 그 시각부터 재생돼요"
```
- 이 카드에는 정확히 "재생 중"이라는 글자만 있는 요소를 두지 않는다(e2e가 트랙의 "재생 중" 배지를 `exact`로 센다).

## 영상 플레이어 (`frontend/src/components/video-player.tsx`)

- prop `nowPlayingLabel`과 겹침 `p`("NOW PLAYING — …")를 지운다.
- 바깥 div 클래스에서 `max-w-2xl`을 지운다(`relative aspect-video w-full overflow-hidden rounded-2xl bg-surface-container`).
- 나머지(로드·seek·폴링)는 그대로.

## 복사 카드 (`frontend/src/components/copy-card.tsx`, 새)

```tsx
export function CopyCard({ text, input, onAddTrack }: { text: string; input: ExportInput; onAddTrack: () => void }): JSX.Element
```
```
section aria-label="유튜브 댓글용 타임스탬프"  CARD flex flex-col gap-4 p-4 md:p-6
├─ h2 flex items-center gap-2 text-lg font-semibold text-on-surface   <span aria-hidden class="size-2 shrink-0 rounded-full bg-secondary"/> "유튜브 댓글용 타임스탬프"
├─ <CopyButton text={text} label="전체 복사" className={BUTTON_PRIMARY_LG} icon={Copy} />
└─ div flex flex-wrap gap-2
      ├─ <ExportButtons input={input} />
      └─ button type="button" BUTTON_OUTLINE_SM  <Plus/> "직접 곡 추가"   onClick={onAddTrack}
```

## 내려받기 버튼 (`frontend/src/components/export-buttons.tsx`)

- 바깥 div 클래스 `flex flex-wrap gap-3` → `contents`(복사 카드의 줄에 그대로 끼도록).
- 두 버튼 글자 앞에 `<Download aria-hidden="true" className={ICON} />`. 이름("TXT 받기"·"CSV 받기")·비활성 조건·내려받기 동작 그대로.

## 댓글 미리보기 카드 (`frontend/src/components/comment-preview.tsx`)

props `{ text: string }` 그대로.
```
section aria-label="유튜브 댓글 미리보기"  CARD flex flex-col gap-3 p-4 md:p-6
├─ h3 flex items-center gap-2 text-lg font-semibold text-on-surface   <MessageSquareText className="size-5 shrink-0 text-secondary"/> "유튜브 댓글 미리보기"
├─ text === "" → p (빈 안내, 클래스·문구 그대로)
│  그 밖      → pre aria-label="댓글 미리보기" (클래스 그대로)
└─ p flex items-start gap-2 text-sm text-on-surface-variant   <Lightbulb className="mt-0.5 size-4 shrink-0"/> <span>유튜브 댓글에 붙여넣으면 시각이 재생 링크로 바뀌어요</span>
```
- "전체 복사" `CopyButton`과 위쪽 설명 `p`는 지운다(복사 카드로 옮김).

## 트랙 추가 폼 (`frontend/src/components/track-form.tsx`)

```ts
export const ADD_TRACK_START_ID = "add-track-start";
```
- "시작 시각" 입력칸에 `id={ADD_TRACK_START_ID}`. 그 밖 그대로(라벨로 감싼 구조라 `htmlFor` 불필요).

## 트랙 목록 (`frontend/src/components/track-list.tsx`)

상태·편집·삭제 확인·추천 곡·포커스 규칙은 그대로다. 바뀌는 모양:

- 목록: `ul className="flex flex-col gap-3"`(지금의 `divide-y … CARD` 대신). 항목 `li` 클래스:
  재생 중 아님 → `${CARD} p-4 hover:bg-surface-container-low`,
  재생 중 → `${CARD.replace("border-outline-variant", "border-secondary").replace("bg-surface-container-lowest", "bg-primary-container/25")} p-4`
  (테두리·바탕 색이 한 요소에 두 개씩 겹치지 않게 문자열을 바꾼다 — 같은 속성 클래스 두 개는 Tailwind 출력 순서가 이긴다, ui.ts 주석과 같은 이유).
- 재생 블록(지금의 `playProps` div)은 `flex min-w-0 flex-1 items-start gap-3`이다(`flex-1`: 블록이 남는 폭을 차지하고 줄어들 수 있어, 첫 줄 배지가 늘어도 수정·삭제 버튼이 다음 줄로 밀리지 않는다 — 2026-12-04 설계 대조 점검). 그 안에:
  - `onPlay`가 있을 때만 맨 앞 타일: `span aria-hidden="true" grid size-10 shrink-0 place-items-center rounded-lg`
    재생 중: `bg-primary-container text-on-primary-container` + `<AudioLines className={ICON}/>`, 아니면 `bg-surface-container text-on-surface-variant` + `<Play className={ICON}/>`.
  - 그 오른쪽 `div flex min-w-0 flex-col gap-1`:
    - 첫 줄 `div flex flex-wrap items-center gap-2`:
      시작 시각 `span rounded-md bg-surface-container px-2 py-0.5 font-mono text-sm tabular-nums text-secondary`,
      (endTime) 길이 `span font-mono text-sm tabular-nums text-on-surface-variant`(그대로),
      (가창 점수, 아래) `span rounded-md border border-outline-variant px-1.5 py-0.5 text-xs font-semibold tabular-nums text-tertiary` "가창 {Math.round(confidence * 100)}%",
      (재생 중) `span text-sm font-semibold text-secondary` "재생 중"(그대로).
    - 아래 줄: 곡명/"곡명 입력 필요"·아티스트·메모(그대로).
- 가창 점수는 `track.confidence !== null && 0 <= confidence && confidence <= 1`일 때만.
- 수정·삭제 버튼: 보이는 글자("수정"·"삭제")를 지우고 `<Pencil aria-hidden="true" className={ICON}/>`·`<Trash2 aria-hidden="true" className={ICON}/>`만 둔다.
  `aria-label`("{곡} 수정"·"{곡} 삭제")·클래스(`BUTTON`·`DELETE_BUTTON`)·autoFocus 규칙 그대로. 삭제 확인 그룹의 "삭제"·"취소" 글자 버튼은 그대로.

## 사용자 문구 (한국어, 그대로 복사)

| 위치 | 문구 |
|---|---|
| 헤더 | 총 {N}곡 / 곡명 미정 {N}개 / 총 가창시간 {X} / 영상 길이 {X} / 타임스탬프 복사 |
| 지금 재생 중 | 지금 재생 중(영역 이름) / #{n} NOW PLAYING / 곡명 미정 / 트랙을 누르면 그 시각부터 재생돼요 |
| 복사 카드 | 유튜브 댓글용 타임스탬프 / 전체 복사 / TXT 받기 / CSV 받기 / 직접 곡 추가 |
| 트랙 카드 | 트랙 / {N}개 / 가창 {N}% / 재생 중 |
| 미리보기 카드 | 유튜브 댓글 미리보기 / 댓글 미리보기(pre 이름) / 유튜브 댓글에 붙여넣으면 시각이 재생 링크로 바뀌어요 |
| 토스트 | 클립보드에 복사했어요 |

## 내부 인터페이스

- `CopyButton` `icon?: LucideIcon` prop, `NowPlayingCard`(`now-playing-card.tsx`), `CopyCard`(`copy-card.tsx`), `ADD_TRACK_START_ID`(`track-form.tsx`).
- `VideoPlayer`에서 `nowPlayingLabel` prop 삭제. 나머지 props 변경 없음.

(2026-12-04 설계 대조 점검 보완: 복사 카드의 설명 문장은 미리보기 카드 안내 줄과 같은 문장이라 지웠다 — 시안도 복사 카드에 설명이 없다.)
