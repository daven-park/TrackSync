# 025 계약

공통 규칙은 [docs/contracts/README.md](../../docs/contracts/README.md#공통-규칙). 이 스펙은 외부 약속을 둘 바꾼다: 업로드 작업의 `steps`(API), `/login`의 셸(화면).
나머지 둘(소유권 의존성, `hoursFor`)은 내부 이름·구조만 바꾸고 외부 약속은 그대로다.

## API

### `GET /jobs/{jobId}` (001·024 계약에서 갱신)
- 인증·에러·`status`·`progressText`·`progress`·`updatedAt`은 그대로다. 없거나 남의 작업이면 404 `{"detail": "no job with that id"}`.
- `steps`가 작업의 `platform`에 따라 달라진다 (라벨 순서 고정):

  | platform | steps 라벨 |
  |---|---|
  | `upload` | 대기열 등록, 오디오 추출, 세그먼트 생성 (3개) |
  | `youtube` · null (005 이전 작업) | 대기열 등록, 다운로드, 오디오 추출, 세그먼트 생성 (4개, 지금과 같음) |

  `done`은 024와 같다: **그 단계가 끝났을 때만 true**. 업로드의 `done` (라벨 순서 위 표):
  | status | done |
  |---|---|
  | `queued` | false, false, false |
  | `downloading` (업로드는 거치지 않지만 값이 있으면) | true, false, false |
  | `extracting_audio` | true, false, false |
  | `segmenting` | true, true, false |
  | `done` · `partial` | true, true, true |
  | `failed` | false, false, false |

  YouTube·null은 024 표 그대로 (`queued` FFFF, `downloading` TFFF, `extracting_audio` TTFF, `segmenting` TTTF, `done`·`partial` TTTT, `failed` FFFF).
- 구현: `_steps(status, platform)`이 전체 4단계에서 "끝난 단계" 계산(`index < current`)을 한 뒤, `platform == upload`면 다운로드 단계를 뺀다
  (업로드의 `downloading`도 에러 없이 `[T,F,F]`로 계산된다).

### 소유권 오류 (변경 없음, 확인용)
| 라우트 | 없거나 남의 것 | 본문 |
|---|---|---|
| `GET /jobs/{jobId}` | 404 | `{"detail": "no job with that id"}` |
| `POST /jobs/{jobId}/tracks`, `PATCH`·`DELETE /jobs/{jobId}/tracks/{trackId}` | 404 | `{"detail": "no job with that id"}` |
| `GET /timeline/{videoId}` | 404 | `{"detail": "no video with that id"}` |

비로그인은 위 모두 소유권 판단 전에 401이다. (URL의 `{videoId}`는 그대로이고 FastAPI 경로 매개변수 이름만 `job_id`로 맞춘다 — 아래.)
알려진 차이 하나: `POST`·`PATCH`의 요청 본문이 틀렸고 작업도 없거나 남의 것이면, 이전에는 본문 검증 422가 먼저였고 이제는 의존성이 먼저라 404다.
둘 다 남의 작업의 존재를 알리지 않는다 (NFR-03).

## 화면

### `/login` 셸 없음 (006·008 계약에서 갱신)
- `RootLayout`(`frontend/src/app/layout.tsx`)은 `<html>`과 `<body>`만 갖는다: `<body className="flex min-h-full flex-col">`, 자식은 `<AppShell>{children}</AppShell>`.
  008이 `<body>`에 둔 그리드(2열×3행 / `17.5rem 1fr`×2행)는 `AppShell`이 만드는 래퍼 `div`로 옮긴다. 그리드 정의·`Sidebar`·`Topbar`·본문 래퍼의 열/행 지정은 그대로다.
- `frontend/src/components/app-shell.tsx` (client — `usePathname` 사용)
  ```ts
  export function AppShell({ children }: { children: ReactNode }): JSX.Element;
  ```
  | pathname | 렌더 |
  |---|---|
  | `/login` | `<div className="flex-1">{children}</div>` — 사이드바·상단바 없음 |
  | 그 밖의 모든 경로 | `<div className="grid flex-1 grid-cols-… md:grid-cols-… …">` (008의 body 그리드 클래스 그대로) 안에 `Sidebar`, `Topbar`, 본문 래퍼 `div.col-span-2.min-w-0.md:col-span-1` |
- `/login` 화면 자체(`login/page.tsx`)는 바꾸지 않는다. 소개 패널의 `Logo`가 화면의 유일한 로고다. 상단바가 없으므로 "로그인" 링크도 없다.
- "로그아웃" → `router.push("/login")`은 그대로다. 클라이언트 이동이어도 `usePathname`이 바뀌어 셸이 빠진다.
- `Sidebar`의 주석 "body grid (see layout.tsx)"는 "shell grid (see app-shell.tsx)"로 고친다.

### 기법 선택: pathname 검사 (라우트 그룹이 아니라)
- 후보 둘: (a) Next.js 라우트 그룹 `(app)`/`(auth)` + 레이아웃 둘, (b) 루트 레이아웃 안 클라이언트 `AppShell`의 `usePathname()` 검사.
- (b)를 고른다. 셸 없는 화면이 `/login` 하나뿐이다. (a)는 `page.tsx`·`page.test.tsx`·`jobs/`를 `(app)/`으로 옮겨야 해서 파일 이동과
  옛 스펙 문서 10곳 남짓의 경로 표기(`frontend/src/app/page.tsx` 등)가 어긋나는데, 얻는 건 하나뿐인 예외를 구조로 표현하는 것이다.
  (b)는 파일 하나(`app-shell.tsx`)와 문자열 비교 하나다. `usePathname`은 서버 렌더에서도 값이 있어 깜빡임이 없고, `Sidebar`가 이미 같은 훅을 쓴다.
- 한계(= 갈아탈 때): 셸 없는 라우트가 둘째로 생기면 비교를 늘리지 말고 라우트 그룹으로 옮긴다. 이 문서가 그 기준이다.
- 하드코딩 위험(경로를 바꾸면 셸이 다시 붙음)은 AC-10·AC-12가 막는다.

### 변경하지 않는 것 (R7)
- 375px 헤더 두 줄 배치와 데스크톱 사이드바 280px: `shell.spec.ts`(008 AC-9·AC-10)가 기대값 변경 없이 통과한다.
- `Sidebar`·`Topbar` 컴포넌트 코드와 그 단위 테스트.

## 내부 인터페이스

### 소유권 의존성 — `src/setlister/api/ownership.py` (새 파일, api 계층)
```python
def owned_source(missing_detail: str) -> Callable[[int, UserRecord, Session], SourceRecord]
owned_job = owned_source("no job with that id")
owned_video = owned_source("no video with that id")
```
- 반환된 의존성의 시그니처: `(job_id: int, user: UserRecord = Depends(get_current_user), db: Session = Depends(get_db)) -> SourceRecord`.
  `get_current_user`가 먼저 풀려 소유권 판단 전에 401이 나온다. `source is None or source.user_id != user.id`이면 `HTTPException(404, missing_detail)`.
- 경로 매개변수 이름은 `job_id`로 고정이다. `timeline.py`의 경로 매개변수는 `video_id` → `job_id`로 바꾼다 (URL은 그대로 `/timeline/{…}`).
- 라우트는 `source: SourceRecord = Depends(owned_job)`로 받는다 (`routers/jobs.py` `get_job_status`, `routers/tracks.py` 3개), `routers/timeline.py`는 `Depends(owned_video)`.
  `tracks.py`의 `_owned_job`은 지운다. `_job_track`(트랙 소속 확인)은 그대로다.
- `owned_source`가 팩토리인 이유: `detail`이 두 개다("job"/"video") — 문자열을 호출처가 못 바꾸므로 의존성 둘을 한 구현에서 만든다. 구현은 하나다.
- 도메인 패키지는 이 모듈을 import하지 않는다 (api 계층, CONTRIBUTING.md 3.1 D).

### `hoursFor` — `frontend/src/lib/timecode.ts`
```ts
export function hoursFor(durationSeconds: number | null, startTimes: number[]): boolean;
```
- `useHoursFor`의 이름만 바꾼다 (규칙·반환 그대로, 013·export 계약 참고). 호출처: `components/track-list.tsx`, `lib/export.ts`(별칭·주석 제거), `lib/timecode.test.ts`.
