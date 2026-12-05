# 086 계약 — 설정 + 최근 내 라이브

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 색·모양은 075 계약·`ui.ts`, 아이콘은 077 계약 규칙.
**배치 규칙**: 칩 줄은 `flex flex-wrap gap-2`, 칩은 `min-w-0 max-w-full`이고 제목은 `truncate`(375px에서 넘치지 않음 — flex 항목의 기본 `min-width: auto`가 제목 전체 폭이라 `min-w-0` 없이는 `max-w-full`이 지고 잘리지 않는다; 2026-12-05 설계 대조 점검 보완). 또 홈 `app/page.tsx`의 2단 grid는 `lg` 아래에서 열 지정이 없어 기본 `auto` 열이 가장 긴 제목 한 줄 폭까지 넓어진다 → 기본에 `grid-cols-1`(Tailwind v4: `minmax(0,1fr)`)을 둔다(T13).

## 데이터 (`src/setlister/db/models.py`)

```python
class UserSettingsRecord(Base):
    """Per-user settings (specs/086). Kept apart from `users` so old databases need no column change."""

    __tablename__ = "user_settings"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    youtube_channel_url: Mapped[str | None] = mapped_column(default=None)
```

## 채널 목록 (`src/setlister/ingest/channel.py`, 새)

```python
CHANNEL_PATH = re.compile(r"^/(@[\w.\-]+|channel/UC[\w\-]{10,}|c/[\w.\-]+|user/[\w.\-]+)/?$")
YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}


class ChannelReadError(Exception):
    """yt-dlp could not list the channel's streams."""


@dataclass(frozen=True)
class ChannelVideo:
    video_id: str
    title: str | None
    url: str
    thumbnail_url: str | None
    duration_seconds: float | None


def normalize_channel_url(value: str) -> str | None:
    """https://www.youtube.com/<path> for a YouTube channel address, None for anything else (specs/086)."""


def recent_streams(channel_url: str, limit: int = 5) -> list[ChannelVideo]:
    """The channel's latest live replays from one flat yt-dlp listing (no per-video calls)."""
```
- `normalize_channel_url`: 앞뒤 공백 제거, 스킴이 없으면 `https://`를 붙여 `urllib.parse.urlsplit`. 호스트(소문자)가 `YOUTUBE_HOSTS`에 있고 경로가 `CHANNEL_PATH`에 맞으면 `https://www.youtube.com` + 경로(끝 `/` 제거). 쿼리·조각은 버린다. 아니면 None.
- `recent_streams`: `subprocess.run(["yt-dlp", "--flat-playlist", "-J", "--playlist-end", str(limit), f"{channel_url}/streams"], capture_output=True, text=True, check=False, timeout=60)`.
  `returncode != 0`·`json.JSONDecodeError`·`subprocess.TimeoutExpired` → `ChannelReadError`. `entries`(리스트, 없으면 빈 목록)에서 `id`가 문자열인 것만 앞에서 `limit`개:
  `title`(문자열 아니면 None), `url = f"https://www.youtube.com/watch?v={id}"`, 썸네일 = `thumbnails`(리스트)의 **마지막** 원소의 `url`이 `https://`로 시작하면 그것, 아니면 None,
  `duration`이 숫자면 float, 아니면 None.
- **e2e 흉내**: 환경 변수 `SETLISTER_FAKE_CHANNEL_STREAMS`(JSON 문자열)가 있으면 yt-dlp를 부르지 않고 그 JSON을 yt-dlp 출력처럼 해석한다(실제 서비스에선 설정하지 않음 — e2e에서 외부 네트워크 없이 돌리기 위함). `frontend/e2e/e2e-env.ts`에서만 넣는다.

## API (`src/setlister/api/routers/settings.py`, 새 — prefix `/settings`, `main.py`에 `include_router`)

| 메서드·경로 | 인증 | 요청 | 성공 | 오류 |
|---|---|---|---|---|
| `GET /settings` | 필요 | | 200 `{"youtubeChannelUrl": "https://www.youtube.com/@Ine_Ch"}` 또는 `null` | 401 |
| `PUT /settings` | 필요 | `{"youtubeChannelUrl": "youtube.com/@Ine_Ch"}` 또는 `null` | 200 저장된 정규형 | 422(정규화 실패 — pydantic 검사기), 401 |
| `GET /settings/recent-lives` | 필요 | | 200 `{"channelSet": true, "items": [{"videoId": "abc", "title": "…", "url": "https://www.youtube.com/watch?v=abc", "thumbnailUrl": "https://…", "durationSeconds": 15158.0}]}`, 채널이 없으면 200 `{"channelSet": false, "items": []}` | 502 `"could not read the channel"`, 401 |
- 스키마 `SettingsIn`·`SettingsOut`(camelCase, `populate_by_name`), `ChannelVideoOut`, `RecentLivesOut`.
- `PUT`은 행이 없으면 만들고(`session.merge`) 값을 바꾼다.

## 프런트

### `lib/settings.ts` (새)
```ts
export type Settings = { youtubeChannelUrl: string | null };
export type ChannelVideo = { videoId: string; title: string | null; url: string; thumbnailUrl: string | null; durationSeconds: number | null };
export function fetchSettings(): Promise<Settings | null>                    // 200+가드 아니면 null
export function saveSettings(url: string | null): Promise<{ kind: "ok"; settings: Settings } | { kind: "invalid" } | { kind: "failed" }>  // 200/422/그 밖
export type RecentLives = { kind: "ok"; items: ChannelVideo[] } | { kind: "noChannel" } | { kind: "signedOut" } | { kind: "failed" };
export function fetchRecentLives(): Promise<RecentLives>                       // 200 channelSet true → ok, 200 channelSet false → noChannel, 401 → signedOut, 그 밖 → failed
```
모두 `credentials: "include"`, 가드로 좁힌다.

### 설정 화면 (`app/settings/page.tsx` + `components/settings-form.tsx`, 새)
page: `main mx-auto flex w-full max-w-3xl flex-col gap-6 p-4 break-keep md:p-8` > h1 "설정" + `<SettingsForm/>`.
```
section aria-label="YouTube 채널"  {CARD} flex flex-col gap-4 p-4 md:p-6
├─ h2 flex items-center gap-2 text-lg font-semibold  <Youtube className="size-5 shrink-0 text-secondary"/> "YouTube 채널"
├─ p text-sm text-on-surface-variant "내 채널 주소를 저장하면 홈에서 최근 라이브 다시보기를 바로 골라 분석할 수 있어요."
└─ form aria-label="채널 저장" flex flex-col gap-3
     label "채널 주소" + input(INPUT) placeholder="https://www.youtube.com/@내채널" value(불러온 값)
     div flex flex-wrap gap-2: button submit BUTTON_PRIMARY_SM "저장" · button type="button" BUTTON_OUTLINE_SM "지우기"(값 없으면 비활성)
     (ok) p role="status" text-sm text-tertiary "채널을 저장했어요" / (지움) "채널을 지웠어요"
     (invalid) p role="alert" text-sm text-error "YouTube 채널 주소를 확인해 주세요" / (failed) "저장하지 못했어요. 잠시 후 다시 시도해 주세요"
```
불러오는 중엔 칸 비활성. `fetchSettings`가 null(비로그인 등)이면 "로그인하면 설정을 바꿀 수 있어요" + `/login` 링크.

### 상단바 (`components/topbar.tsx`)
`me`가 있을 때 알림 종 다음에 `Link href="/settings" aria-label="설정" className={`${BUTTON_OUTLINE_SM} px-2`}`  <Settings className={ICON}/>.
로그아웃 버튼은 PRO 링크와 같은 모바일 패턴으로: `aria-label="로그아웃"`, `<LogOut className={ICON}/>` + `<span className="hidden sm:inline">로그아웃</span>`, 모바일에서 `px-2`(`sm:px-3`). 버튼이 하나 늘어 375px에서 로고가 잘리지 않게(2026-12-05 설계 대조 점검 보완 — "TrackSy"로 잘렸다).

### 최근 내 라이브 (`components/recent-lives.tsx`, 새, client) — `submit-panel.tsx` 링크 탭의 "다른 플랫폼" 줄 **위**
```tsx
export function RecentLives({ onPick, disabled }: { onPick: (url: string) => void; disabled: boolean }): JSX.Element | null
```
마운트 때 `fetchRecentLives`.
```
signedOut → null
div flex flex-col gap-2 text-sm
├─ span inline-flex items-center gap-1.5 text-on-surface-variant  <History className={ICON}/> "최근 내 라이브"
└─ loading  → span text-on-surface-variant "최근 라이브를 찾는 중"
   noChannel→ Link href="/settings" className={LINK} "채널을 설정하면 최근 라이브를 바로 고를 수 있어요"
   failed   → span text-error "최근 라이브를 불러오지 못했어요"
   ok, 0개  → span text-on-surface-variant "채널에 최근 라이브 다시보기가 없어요"
   ok       → div flex flex-wrap gap-2: button type="button" disabled={disabled} 마다
                className="inline-flex min-w-0 max-w-full items-center gap-2 rounded-full border border-outline-variant px-3 py-1 text-on-surface hover:bg-surface-container {FOCUS} disabled:opacity-60"
                aria-label={`${title ?? "제목 없음"} 분석하기`}
                <span className="truncate">{title ?? "제목 없음"}</span> (durationSeconds !== null) <span className="shrink-0 font-mono text-xs tabular-nums text-on-surface-variant">{formatTimestamp(d, d >= 3600)}</span>
                onClick → onPick(url)
```
### 제출 패널 (`components/submit-panel.tsx`)
링크 탭에 `<RecentLives disabled={submitting} onPick={(picked) => { setUrl(picked); void submitYoutube(picked); }} />`.
지금의 제출 함수가 상태(`url`)에서 요청을 만든다면, 링크 제출 부분을 `submitYoutube(url: string)`로 뽑아 폼 제출과 칩이 같이 쓴다(동작·오류 처리·이동 그대로).

## 문서 갱신 (스펙 정의 커밋에서 Claude가)
PRD FR-32, ERD `user_settings`, 계약 색인 3경로, DESIGN.md 11장(업로드 행에 "최근 내 라이브", 새 "설정" 행).

## 사용자 문구
위 트리의 문구를 그대로 복사한다.

## 내부 인터페이스
- `UserSettingsRecord`, `ingest/channel.py`(`normalize_channel_url`·`recent_streams`·`ChannelVideo`·`ChannelReadError`), `api/routers/settings.py`.
- `lib/settings.ts`, `SettingsForm`, `RecentLives`, `app/settings/page.tsx`.

(2026-12-05 T9 STOPPED 뒤 보완: 처음엔 채널이 없을 때 404였는데, 채널 미설정은 정상 상태라 홈을 거치는 모든 화면의 브라우저 콘솔에 404 기록이 남아 "콘솔 오류 0"을 기대하는 기존 e2e 5개가 깨졌다 → 200 `channelSet: false`.)
