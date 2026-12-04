# 083 계약 — 공통 셸 보강

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 색·모양은 075 계약·`ui.ts`, 아이콘은 077 계약 규칙(`aria-hidden`, `ICON`).
**배치 규칙**: 상단바는 `justify-between`, 서버 상태는 `hidden md:inline-flex`, PRO 글자는 `hidden sm:inline`(링크 이름은 `aria-label`로 항상 "PRO 업그레이드"),
이메일·플랜 묶음은 `hidden md:flex`. 알림 목록은 `w-80 max-w-[calc(100vw-2rem)]`로 375px에서 넘치지 않는다. 사이드바 메뉴 줄은 768px 미만 `overflow-x-auto`, 항목 `shrink-0`.

## 데이터 (`src/setlister/db/models.py`)

```python
class NotificationKind(StrEnum):
    JOB_DONE = "job_done"
    JOB_PARTIAL = "job_partial"
    JOB_FAILED = "job_failed"


class NotificationRecord(Base):
    """One in-app notice for a user (specs/083)."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"))
    kind: Mapped[NotificationKind] = mapped_column(_str_enum(NotificationKind))
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    read_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), default=None)
```
(`_str_enum`은 같은 파일의 기존 도우미.)

## 알림 만들기 (`src/setlister/ingest/notifications.py`, 새)

```python
KIND_FOR_STATUS = {
    SourceStatus.DONE: NotificationKind.JOB_DONE,
    SourceStatus.PARTIAL: NotificationKind.JOB_PARTIAL,
    SourceStatus.FAILED: NotificationKind.JOB_FAILED,
}


def notify_job_finished(session: Session, source: SourceRecord) -> None:
    """Add (not commit) the owner's notice for a source that just reached a terminal status (specs/083)."""
```
- `source.status`가 끝 상태가 아니면 아무것도 하지 않는다. `session.add(NotificationRecord(user_id=source.user_id, source_id=source.id, kind=…))`.
- `ingest/pipeline.py`: `finalize_source`에서 `source.status`를 정한 직후(그 함수의 `session.commit()` 전), 그리고 `process_youtube_job`·`process_upload_job`의 `except`에서 `source.status = FAILED` 다음 `session.commit()` 전에 호출.

## API

### `GET /notifications` · `POST /notifications/read-all` (`src/setlister/api/routers/notifications.py`, 새 — `main.py`에 `include_router`)
- 인증 `get_current_user`(401 `"not authenticated"`).
- `GET` 200
  ```json
  { "unreadCount": 3, "items": [ { "id": 41, "kind": "job_done", "jobId": 12, "jobTitle": "240518 노래방송", "createdAt": "2026-12-05T01:02:03Z", "read": false } ] }
  ```
  `items`는 내 알림 `created_at DESC, id DESC` 20개, `jobTitle`은 `sources.title`(nullable), `read` = `read_at is not None`. `unreadCount`는 내 안 읽은 전체 수.
- `POST /notifications/read-all` 204: 내 안 읽은 알림의 `read_at`을 지금(UTC)으로.
- 스키마 `NotificationOut`(camelCase alias, `createdAt: UtcDateTime`), `NotificationListOut`.

### `GET /jobs/usage` (`api/routers/jobs.py`, **`/{job_id}` 위에**)
- 인증 `get_current_user`. 200 `{"monthSeconds": 4200.0}` — 내 작업 중 `status in (done, partial)`이고 `created_at`이 이번 UTC 달 1일 0시 이상인 것의 `duration_seconds` 합(null은 0). 스키마 `UsageOut(month_seconds: float, alias "monthSeconds")`.

## 프런트 lib

### `lib/server-status.ts` (새)
```ts
export type ServerStatus = "checking" | "connected" | "down";
export function fetchServerStatus(): Promise<Exclude<ServerStatus, "checking">>   // GET /health, 077 HomeHeader의 규칙 그대로
```
`components/home-header.tsx`의 `fetchConnection`을 이것으로 바꾼다(동작·호출 수 그대로).

### `lib/notifications.ts` (새)
```ts
export type NotificationKind = "job_done" | "job_partial" | "job_failed";
export type AppNotification = { id: number; kind: NotificationKind; jobId: number; jobTitle: string | null; createdAt: string; read: boolean };
export type NotificationList = { unreadCount: number; items: AppNotification[] };
export function fetchNotifications(): Promise<NotificationList | null>   // GET, credentials include; 200+가드 통과 아니면 null
export function markAllRead(): Promise<boolean>                          // POST read-all, 204면 true
export const NOTIFICATION_TEXT: Record<NotificationKind, string> = { job_done: "분석이 끝났어요", job_partial: "일부만 분석했어요", job_failed: "분석에 실패했어요" };
```

### `lib/usage.ts` (새)
```ts
export function fetchMonthUsage(): Promise<number | null>   // GET /jobs/usage, 200이고 monthSeconds가 number면 그 값, 아니면 null
```

## `NotificationBell` (`components/notification-bell.tsx`, 새, client)

```tsx
export function NotificationBell(): JSX.Element
```
마운트 때와 열 때 `fetchNotifications`. 상태 `open`, `list`.
```
div relative
├─ button type="button" aria-label={unread > 0 ? `알림 (안 읽음 ${unread}개)` : "알림"} aria-expanded={open} aria-haspopup="true"
│     className={`relative ${BUTTON_OUTLINE_SM} px-2`}   <Bell className={ICON}/>
│     (unread > 0) span aria-hidden absolute top-1 right-1 size-2 rounded-full bg-error
└─ (open) section aria-label="알림 목록"  fixed inset-x-4 top-16 z-50 sm:absolute sm:inset-x-auto sm:right-0 sm:top-full sm:mt-2 sm:w-80 {CARD} p-2 shadow-lg
     (640px 미만은 화면 양옆 1rem 여백으로 고정 — 종 기준 오른쪽 정렬이면 375px에서 왼쪽으로 잘린다)
     ├─ div flex items-center justify-between px-2 py-1: p text-sm font-semibold "알림" + button text-xs LINK "모두 읽음" disabled={unread === 0}
     ├─ items 0개 → p px-2 py-4 text-center text-sm text-on-surface-variant "아직 알림이 없어요"
     └─ ul flex max-h-96 flex-col overflow-y-auto
          li > Link href={`/jobs/${jobId}`} className={`flex items-start gap-2 rounded-lg px-2 py-2 hover:bg-surface-container-low ${FOCUS}`} onClick → 닫기
             span aria-hidden size-2 mt-1.5 shrink-0 rounded-full  (read ? "bg-transparent" : "bg-secondary")
             span flex min-w-0 flex-col: span text-sm font-medium text-on-surface "{NOTIFICATION_TEXT[kind]}" · span truncate text-sm text-on-surface-variant "{jobTitle ?? "제목 없음"}" · span text-xs text-on-surface-variant "{formatDateTime(createdAt)}"
```
- "모두 읽음": `markAllRead()`가 true면 `list`의 모든 `read`를 true, `unreadCount` 0. 실패면 그대로.
- 닫기: Escape 키(문서 `keydown`), 바깥 `mousedown`(감싸개 밖), 항목 클릭. 닫을 때 종 버튼으로 포커스를 돌려준다.

## 상단바 (`components/topbar.tsx`)

```
header (기존 클래스에서 justify-end → justify-between)
├─ <ServerStatusBadge/>  — 같은 파일 안 작은 컴포넌트: 마운트 때 fetchServerStatus, p (role 없음 — 실시간 안내가 아닌 표시라 `status` 역할을 주지 않는다; 주면 화면의 다른 `role="status"`(복사 토스트·홈 배지)와 겹친다) data-testid="server-status" hidden md:inline-flex items-center gap-2 rounded-full border border-outline-variant bg-surface-container-low px-3 py-1 text-xs
│     점(size-2 rounded-full bg-outline/bg-tertiary/bg-error) + "분석 서버 확인 중" / "분석 서버 연결됨" / "분석 서버에 연결할 수 없어요"(text-error)
└─ div flex items-center gap-2 md:gap-3
    me 있음:
      Link href="/pricing" prefetch={false} aria-label="PRO 업그레이드" className={`inline-flex h-9 items-center gap-1.5 rounded-lg bg-primary-container px-3 text-sm font-semibold text-on-primary-container ${FOCUS}`}
          <Sparkles className={ICON}/> <span className="hidden sm:inline">PRO 업그레이드</span>
      <NotificationBell/>
      div flex items-center gap-2
          span aria-hidden hidden sm:grid size-8 shrink-0 place-items-center rounded-full bg-primary-container text-sm font-semibold text-on-primary-container  {email[0].toUpperCase()}
              (640px 미만에선 숨김 — 첫 줄에 로고·PRO·종·로그아웃만 두어야 로고 글자가 잘리지 않는다)
          div hidden md:flex flex-col leading-tight:  span text-sm text-on-surface-variant {email}  ·  span text-xs text-on-surface-variant "Free 플랜"
      button "로그아웃" (기존 그대로)
    me null: Link "로그인" (기존 그대로)
    me undefined: 기존 그대로(빈 자리)
```
- 기존 이메일 span(`hidden md:inline`)은 위 묶음 안으로 옮기되 글자·숨김 규칙(375px 숨김)은 같다.

## 사이드바 (`components/sidebar.tsx`)

- 메뉴 묶음 div: 기존 클래스에 `overflow-x-auto md:overflow-visible`. 각 링크에 `shrink-0`(기존 `flex-1`은 `md:`에서만 유지하지 않고 지운다 — 4개라 균등 분할 대신 내용 폭).
- 메뉴 4개(아이콘 `ICON`): 업로드 & 분석 `/`(`AudioLines`, 현재: `pathname === "/"`) · 분석 결과 `/jobs`(`ListMusic`, 현재: `/jobs` 또는 `/jobs/…`) ·
  요금제 & 멤버십 `/pricing`(`CreditCard`, 현재: `/pricing…`) · 실시간 스트림 모니터 `/monitor`(`Radio`, 현재: `/monitor…`). 클래스는 기존 링크와 같다.
- `/pricing`·`/monitor` 링크는 `prefetch={false}`(그 페이지는 084·087에서 생긴다 — 미리 불러오기가 404를 내 콘솔 오류가 된다. 페이지가 생긴 뒤에도 그대로 둔다).
- 메뉴 아래(md 이상) `<UsageCard/>`: nav 안 마지막, `hidden md:block md:mt-auto`.

## `UsageCard` (`components/usage-card.tsx`, 새, client)

마운트 때 `fetchMonthUsage`. null이면 아무것도 안 그림.
```
section aria-label="이번 달 사용량"  CARD flex flex-col gap-1 p-3
├─ p flex items-center gap-1.5 text-xs text-on-surface-variant   <Gauge className={ICON}/> "이번 달 사용량"
├─ p text-lg font-semibold tabular-nums text-on-surface  {formatDuration(monthSeconds)}
└─ p text-xs text-on-surface-variant "분석한 영상 길이 · 한도 없음"
```

## 사용자 문구 (한국어, 그대로 복사)

| 위치 | 문구 |
|---|---|
| 상단바 | 분석 서버 확인 중 / 분석 서버 연결됨 / 분석 서버에 연결할 수 없어요 / PRO 업그레이드 / Free 플랜 / 로그아웃 / 로그인 |
| 알림 | 알림 / 알림 (안 읽음 {N}개) / 알림 목록 / 모두 읽음 / 아직 알림이 없어요 / 분석이 끝났어요 / 일부만 분석했어요 / 분석에 실패했어요 / 제목 없음 |
| 사이드바 | 업로드 & 분석 / 분석 결과 / 요금제 & 멤버십 / 실시간 스트림 모니터 / 이번 달 사용량 / 분석한 영상 길이 · 한도 없음 |

## 내부 인터페이스
- `NotificationKind`·`NotificationRecord`(`db/models.py`), `notify_job_finished`(`ingest/notifications.py`), `api/routers/notifications.py`, `UsageOut`·`/jobs/usage`.
- `fetchServerStatus`(`lib/server-status.ts`), `lib/notifications.ts`, `fetchMonthUsage`(`lib/usage.ts`), `NotificationBell`, `UsageCard`.

(2026-12-05 T11 STOPPED 뒤 보완: 상단바 배지의 `role="status"`가 기존 e2e의 `getByRole("status")`와 겹쳤고, 아직 없는 `/pricing`·`/monitor`를 Next가 미리 불러와 결과 화면 e2e에 콘솔 404가 생겼다.)

(2026-12-05 설계 대조 점검 보완: 375px에서 알림 목록이 왼쪽 화면 밖으로 잘렸고, 첫 줄이 비좁아 로고 글자가 'TrackSyn'으로 잘렸다.)
