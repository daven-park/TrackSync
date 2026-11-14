# 010 계약

## API

### `GET /jobs`
- 인증: 필요 (없으면 401)
- 응답 `200`
  ```json
  {
    "total": 25,
    "jobs": [
      {
        "jobId": 31,
        "title": "240518 노래방송 다시보기",
        "platform": "youtube",
        "thumbnailUrl": "https://i.ytimg.com/vi/abc/hqdefault.jpg",
        "status": "segmenting",
        "progress": {"done": 2, "total": 5},
        "trackCount": 0,
        "durationSeconds": 15158.0,
        "createdAt": "2026-10-10T12:00:00Z",
        "updatedAt": "2026-10-10T12:03:10Z"
      }
    ]
  }
  ```
  | 필드 | 타입 | 설명 |
  |---|---|---|
  | total | int | 내 작업 전체 개수 |
  | jobs | array | `created_at` 내림차순(같으면 id 내림차순) 최대 20개 |
  | jobs[].status | `SourceStatus` 값 | `queued` … `failed` (ING 상태 전이) |
  | jobs[].title / platform / durationSeconds | nullable | 005 이전 작업이나 처리 전엔 null일 수 있음. `platform`은 `youtube` \| `upload` |
  | jobs[].thumbnailUrl | string \| null | 028. yt-dlp `thumbnail`. 028 이전 작업·업로드 작업은 null ([028 계약](../028-video-thumbnail-channel/contract.md)) |
  | jobs[].progress | `{done, total}` \| null | 청크가 없으면 null. `done` = `done` 상태 청크 수, `total` = 전체 청크 수 |
  | jobs[].trackCount | int | 012에서 추가. 그 작업의 전체 트랙 수(곡명 없는 후보 포함), 없으면 0 |
  | jobs[].createdAt / updatedAt | ISO-8601 UTC, `Z` 접미사 | DB(SQLite)가 시간대 없는 값을 돌려주므로 응답에서 UTC를 붙인다 — 브라우저가 로컬 시각으로 바꿀 수 있게 (공통 규칙의 날짜시간 예시와 같은 형식) |
- 구현: `api/routers/jobs.py`에 `@router.get("")`, 스키마 `JobListOut`, `JobSummaryOut`, `JobProgressOut` (camelCase alias,
  `status: SourceStatus`, `platform: Platform | None`).
  N+1을 피한다: 요청당 쿼리 4개 — 내 작업 개수, 최근 20개(`ORDER BY created_at DESC, id DESC LIMIT 20`),
  그 20개의 청크 집계(`WHERE source_id IN (…) GROUP BY source_id`로 전체·완료 수를 한 번에), 그 20개의 트랙 수 집계(012, 같은 모양의 `tracks` 쿼리).

## 화면

### `JobList` — `frontend/src/components/job-list.tsx` (client), 홈(`/`)의 `SubmitPanel` 아래
- props 없음. `GET /jobs`를 마운트 시 부른다 (`credentials: "include"`, 주소는 `lib/auth.ts`의 `API_URL`). 응답 본문은
  같은 파일의 타입 가드로 좁힌다 — `as` 단언 없음 (CONTRIBUTING.md 3.1). 가드를 통과하지 못하면 "실패(그 밖)"로 본다.
- 마크업: `<section aria-labelledby>` 안에 `<h2>최근 작업</h2>`와 "총 N건", 행들. 한국어 문구에는 `break-keep`.

| 상태 | 보이는 것 |
|---|---|
| 로딩 | "작업 목록을 불러오는 중" |
| 401 | "로그인하면 최근 작업이 여기에 보여요" + 링크 "로그인하기" |
| 실패(그 밖) | "작업 목록을 불러오지 못했어요" |
| 0개 | "아직 분석한 영상이 없어요" |
| 정상 | 머리 "최근 작업" + "총 N건", 행 목록, 아래 복사 형식 안내 |

행 (`role="link"`, `tabIndex=0`, 클릭·Enter → `router.push(\`/jobs/${jobId}\`)`)
| 칸 | 내용 |
|---|---|
| 썸네일 | > 2026-11-13 028에서 갱신: 행 맨 앞에 고정 크기(64×36px) 썸네일. 값이 없거나 `https://`가 아니면 같은 크기의 중립 placeholder 상자(`Thumbnail` 컴포넌트, [028 계약](../028-video-thumbnail-channel/contract.md)) |
| 제목 | `title` 또는 "제목 없음", 아래 작은 글씨로 제출 시각 `YYYY.MM.DD HH:mm` (로컬). 011에서 갱신 — 포매터는 `lib/format.ts`의 `formatDateTime`, 길이 포매터도 `formatDuration`으로 옮겼다 |
| 플랫폼 | 배지 "YouTube" / "파일" / (null) 표시 안 함 |
| 상태 | 끝나지 않음: `segmenting`이고 progress가 있으면 `분석 중 2/5` + 진행 바 (`role="progressbar"`, `aria-valuenow`=done, `aria-valuemax`=total). **011에서 갱신** — 상태 문구는 `status`마다 하나씩이다: `queued` "대기 중", `downloading` "다운로드 중", `extracting_audio` "오디오 추출 중", `segmenting` "분석 중"(progress가 없으면 문구만). 010의 "progress null이면 대기 중"은 폐기. `done` "완료", `partial` "부분 완료", `failed` "실패" (끝 상태는 progress가 있어도 숫자·바를 보이지 않는다). 매핑은 `lib/job-status.ts` ([011 계약](../011-job-progress/contract.md)) |
| 길이 | `H시간 M분` (1시간 이상) / `M분` / null이면 "—". 분은 내림 (15158초 → "4시간 12분") |

갱신: 응답에 끝 상태(`done`·`partial`·`failed`)가 아닌 작업이 있으면 5초 뒤 한 번 더 부르고(`setTimeout`), 그 응답을 다시 같은
기준으로 본다 — 모두 끝나면 더 부르지 않는다. 다시 부르는 동안 목록은 그대로 두고(로딩 문구는 첫 호출에만), 응답이 오면
통째로 바꾼다. 다시 부르다 401·실패가 나오면 그 상태 화면으로 바뀌고 갱신은 멈춘다. 언마운트 시 타이머를 지우고,
늦게 도착한 응답은 버린다.

복사 형식 안내: "결과는 `00:14:32 아티스트 - 곡명` 형식으로 복사할 수 있어요" (와이어프레임 W-47의 반대 순서를 바로잡음).

### 홈 `/` (`frontend/src/app/page.tsx`)
`SubmitPanel` 아래에 `<JobList />`를 붙인다. 홈 단위 테스트(`page.test.tsx`)는 `JobList`가 마운트 시 `fetch`를 부르므로
`fetch`를 목 처리한다 (009 계약의 "데이터 fetch 없음"은 서버 컴포넌트 자신에 대한 말이다 — 여전히 `async`가 아니다).
