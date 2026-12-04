# 081 계약 — 공유 링크

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙)(camelCase, 상태 코드, 오류 본문 `{"detail": …}`, 소유권 404).
색·모양은 075 계약·`ui.ts`, 아이콘은 077 계약 규칙. **배치 규칙**: 링크 주소 칸은 `min-w-0 flex-1`, 버튼은 `shrink-0`, 375px에서 줄이 넘치면 버튼이 아래로 내려간다(`flex-wrap`).

## 데이터 (`src/setlister/db/models.py`)

```python
class ShareLinkRecord(Base):
    """A job's public read-only link (specs/081). At most one per job; revoking deletes the row."""

    __tablename__ = "share_links"
    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), unique=True)
    token: Mapped[str] = mapped_column(unique=True, index=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

## API (`src/setlister/api/routers/shares.py`, 새 — `api/main.py`에 `include_router`)

라우터 하나(`APIRouter(tags=["shares"])`, prefix 없음)에 네 경로.

### `GET /jobs/{jobId}/share` · `POST /jobs/{jobId}/share` · `DELETE /jobs/{jobId}/share` (주인)
- 의존성 `owned_job`(401 먼저, 남의·없는 작업 404 `{"detail": "no job with that id"}`).
- `GET` 200 `{"token": "…"}` 또는 `{"token": null}`.
- `POST` 200 `{"token": "…"}` — 행이 있으면 그 토큰, 없으면 `secrets.token_urlsafe(24)`로 만들어 저장. (같은 요청을 두 번 보내도 결과가 같다.)
- `DELETE` 204, 본문 없음 — 행이 있으면 지우고, 없어도 204.
- 스키마 `ShareOut(BaseModel): token: str | None`.

### `GET /shared/{token}` (공개, 인증 없음)
- 토큰의 행이 없으면 404 `{"detail": "share link not found"}`.
- 200
  ```json
  {
    "sourceTitle": "240518 노래방송",
    "platform": "youtube",
    "channelName": "아이네 Ch.",
    "durationSeconds": 15158.0,
    "tracks": [
      { "kind": "chapter", "startTime": 0.0, "endTime": null, "title": "오프닝", "artist": null, "note": null },
      { "kind": "song", "startTime": 872.0, "endTime": 1094.0, "title": "사건의 지평선", "artist": "윤하", "note": null }
    ]
  }
  ```
  | 필드 | 타입 | 설명 |
  |---|---|---|
  | sourceTitle / platform / channelName / durationSeconds | nullable | `sources`의 값 그대로 |
  | tracks | array | `list_tracks` 순서(시작 시각, id)에서 `title`이 null인 후보를 뺀 것 |
  | tracks[].kind·startTime·endTime·title·artist·note | | `TrackOut`과 같은 이름. `title`은 항상 문자열 |
- 스키마 `SharedTrackOut`(위 6필드, `title: str`), `SharedTimelineOut`(camelCase alias, `populate_by_name=True`). id·confidence·method·suggestions·sourceUrl·thumbnailUrl·사용자 정보는 **넣지 않는다**.

## 프런트 `lib/share.ts` (새)

```ts
export type ShareState = { kind: "ok"; token: string | null } | { kind: "failed" };
export function fetchShare(jobId: number): Promise<ShareState>     // GET, credentials: "include"
export function createShare(jobId: number): Promise<ShareState>    // POST
export function deleteShare(jobId: number): Promise<boolean>       // DELETE, true = 204

export type SharedTrack = { kind: "song" | "chapter"; startTime: number; endTime: number | null; title: string; artist: string | null; note: string | null };
export type SharedTimeline = { sourceTitle: string | null; platform: Platform | null; channelName: string | null; durationSeconds: number | null; tracks: SharedTrack[] };
export type SharedResult = { kind: "ok"; timeline: SharedTimeline } | { kind: "notFound" } | { kind: "failed" };
export function fetchSharedTimeline(token: string): Promise<SharedResult>   // GET /shared/{encodeURIComponent(token)}, credentials 없음
export function shareUrl(token: string): string                              // `${window.location.origin}/shared/${token}`
```
- 모든 응답은 가드로 좁힌다(`as` 없음). 200인데 모양이 다르면 `failed`, 네트워크 예외도 `failed`.

## 공유 카드 (`frontend/src/components/share-card.tsx`, 새, client)

```tsx
export function ShareCard({ jobId }: { jobId: number }): JSX.Element
```
마운트 때 `fetchShare`.
```
section aria-label="공유 링크"  CARD flex flex-col gap-3 p-4 md:p-6
├─ h3 flex items-center gap-2 text-lg font-semibold text-on-surface   <Share2 className="size-5 shrink-0 text-secondary"/> "공유 링크"
├─ p text-sm text-on-surface-variant  "링크를 가진 사람은 로그인 없이 트랙 목록을 볼 수 있어요"
├─ 상태별
│   loading  → p text-sm text-on-surface-variant "불러오는 중"
│   token null → button `${BUTTON_OUTLINE_SM} self-start`  <Link2/> "공유 링크 만들기"   (누르는 동안 disabled; self-start: 세로 flex에서 카드 폭으로 늘어나지 않게)
│   token 있음 → div flex flex-wrap items-center gap-2
│                 ├─ input readOnly aria-label="공유 링크 주소" value={shareUrl(token)}  className={`${INPUT} w-full min-w-0 font-mono text-sm sm:w-auto sm:flex-1`}  onFocus → select()
│                 │     (640px 미만: 주소 칸이 한 줄을 다 쓰고 버튼 둘은 아래 줄. 기본에 `flex-1`을 주면 basis 0이 `w-full`을 이겨 칸이 쪼그라든다)
│                 ├─ <CopyButton text={shareUrl(token)} label="링크 복사" className={BUTTON_OUTLINE_SM} icon={Copy} />
│                 └─ button BUTTON_OUTLINE_SM의 글자색만 text-error  <Link2Off/> "공유 취소"   (누르는 동안 disabled)
└─ (오류) p role="alert" text-sm text-error  "공유 링크를 불러오지 못했어요"(처음 조회 실패) / "공유 링크를 바꾸지 못했어요"(만들기·취소 실패)
```
- 취소 버튼 클래스: `BUTTON_OUTLINE_SM.replace("text-on-surface", "text-error")`(track-list의 `DELETE_BUTTON`과 같은 방식).

## 결과 영역 (`frontend/src/components/result-area.tsx`)

오른쪽 칸(업로드는 한 열)에서 `<CopyCard …/>` 바로 다음에 `<ShareCard jobId={jobId} />`. 그 밖 그대로.

## 앱 셸 (`frontend/src/components/app-shell.tsx`)

셸 없이 그리는 경로: `pathname === "/login" || pathname.startsWith("/shared/")`. 주석을 "로그인과 공유 화면"으로 고친다.

## 공유 화면

### `frontend/src/app/shared/[token]/page.tsx` (새, 서버 컴포넌트)
```tsx
export const metadata: Metadata = { title: "공유된 타임라인 · TrackSync", robots: { index: false, follow: false } };
export default async function SharedPage({ params }: { params: Promise<{ token: string }> }) {
  const { token } = await params;
  return <SharedView token={token} />;
}
```
(async 서버 컴포넌트라 `/* v8 ignore start/stop */`로 감싼다 — `app/jobs/[jobId]/page.tsx`와 같다. 동작은 e2e.)

### `frontend/src/components/shared-view.tsx` (새, client)
```tsx
export function SharedView({ token }: { token: string }): JSX.Element
```
마운트 때 `fetchSharedTimeline(token)`. 상태: 형식 `format`(기본 "standard").
```
div min-h-full bg-background
├─ header flex items-center justify-between gap-3 border-b border-outline-variant px-4 py-3 md:px-8
│   ├─ Link href="/" (FOCUS, rounded) <Logo/>
│   └─ p text-sm text-on-surface-variant  "TrackSync로 정리한 타임라인"
└─ main mx-auto flex w-full max-w-3xl flex-col gap-6 p-4 break-keep md:p-8
    loading  → p text-on-surface-variant "불러오는 중"
    notFound → div CARD flex flex-col items-start gap-3 p-4:  p text-on-surface "공유가 끝났거나 없는 링크예요" + Link href="/" LINK "TrackSync 홈으로"
    failed   → p text-error "타임라인을 불러오지 못했어요"
    ok →
      section aria-label="공유된 작업"  CARD flex flex-col gap-2 p-4 md:p-6
         div flex flex-wrap items-center gap-x-3 gap-y-1 text-sm  (platform && PlatformBadge) (channelName && span text-on-surface-variant)
         h1 line-clamp-2 text-xl font-bold tracking-tight break-words text-on-surface md:text-2xl   {sourceTitle ?? "제목 없음"}
         p text-sm tabular-nums text-on-surface-variant  "총 {song 개수}곡"  (+ durationSeconds 있으면 " · 영상 길이 {formatDuration}")
      section aria-label="유튜브 댓글용 타임스탬프"  CARD flex flex-col gap-4 p-4 md:p-6
         div flex flex-wrap items-center justify-between gap-2:  h2 "유튜브 댓글용 타임스탬프"(점 포함, CopyCard와 같은 모양) + select aria-label="댓글 형식"(CopyCard와 같은 클래스·옵션·좁히기)
         <CopyButton text={comment} label="전체 복사" className={BUTTON_PRIMARY_LG} icon={Copy} />
      section aria-label="트랙 목록"  flex flex-col gap-3
         tracks 0개 → p (빈 안내 클래스) "아직 정리된 트랙이 없어요"
         ul flex flex-col gap-3 > li CARD p-4 마다:
            div flex flex-wrap items-center gap-2: 시각 칩(track-list와 같은 클래스, `formatTimestamp(startTime, useHours)`) + (endTime) 길이(`formatLength`)
            p font-semibold break-words text-on-surface  {kind === "chapter" ? "🎙️ " : ""}{title}
            (artist) p text-sm text-on-surface-variant · (note) p text-sm italic text-on-surface-variant
      <CommentPreview text={comment} />
```
- `comment = formatComment({ tracks: tracks.map((t) => ({ ...t, confidence: null })), durationSeconds, sourceTitle }, format)`.
- `useHours = hoursFor(durationSeconds, tracks.map((t) => t.startTime))`.
- 편집·삭제·추가·재생·후보·TXT/CSV·계정 정보는 없다.

## 문서 갱신 (스펙 정의 커밋에서 Claude가)
- PRD FR-25 "결과를 읽기 전용 공유 링크로 보내고 취소한다".
- ERD: 다이어그램 `sources ||--o| share_links`, 테이블 정의 `share_links`, 삭제 정책(작업 삭제 기능이 생기면 함께 지운다).
- 계약 색인: 네 경로.
- DESIGN.md 11장: "분석 결과" 행에 공유 카드, 새 행 "공유 화면 `/shared/[token]`".

## 사용자 문구 (한국어, 그대로 복사)

| 위치 | 문구 |
|---|---|
| 공유 카드 | 공유 링크 / 링크를 가진 사람은 로그인 없이 트랙 목록을 볼 수 있어요 / 불러오는 중 / 공유 링크 만들기 / 공유 링크 주소(이름) / 링크 복사 / 공유 취소 / 공유 링크를 불러오지 못했어요 / 공유 링크를 바꾸지 못했어요 |
| 공유 화면 | 공유된 타임라인 · TrackSync(탭 제목) / TrackSync로 정리한 타임라인 / 불러오는 중 / 공유가 끝났거나 없는 링크예요 / TrackSync 홈으로 / 타임라인을 불러오지 못했어요 / 공유된 작업(영역 이름) / 총 {N}곡 / 영상 길이 {X} / 아직 정리된 트랙이 없어요 |

## 내부 인터페이스
- `ShareLinkRecord`(`db/models.py`), `ShareOut`·`SharedTrackOut`·`SharedTimelineOut`(`api/schemas.py`), `api/routers/shares.py`.
- `lib/share.ts` 함수·타입, `ShareCard`, `SharedView`, `app/shared/[token]/page.tsx`.

(2026-12-05 설계 대조 점검 보완: 처음 계약대로면 '공유 링크 만들기'가 카드 폭으로 늘어났고, 375px에서 주소 칸이 `http://l`만 보일 만큼 줄었다.)
