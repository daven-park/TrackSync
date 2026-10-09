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
        "status": "segmenting",
        "progress": {"done": 2, "total": 5},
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
  | jobs[].title / platform / durationSeconds | nullable | 005 이전 작업이나 처리 전엔 null일 수 있음 |
  | jobs[].progress | `{done, total}` \| null | 청크가 없으면 null |
- 구현: `api/routers/jobs.py`에 `@router.get("")`, 스키마 `JobListOut`, `JobSummaryOut` (camelCase alias).
  N+1을 피하려고 청크 집계는 작업 id 목록으로 한 번에 센다.

## 화면

### `JobList` — `frontend/src/components/job-list.tsx` (client), 홈(`/`)의 `SubmitPanel` 아래
- props 없음. `GET /jobs`를 마운트 시 1회 부른다.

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
| 제목 | `title` 또는 "제목 없음", 아래 작은 글씨로 제출 시각 `YYYY.MM.DD HH:mm` (로컬) |
| 플랫폼 | 배지 "YouTube" / "파일" / (null) 표시 안 함 |
| 상태 | 끝나지 않음: `분석 중 2/5` + 진행 바 (progress null이면 "대기 중"). `done` "완료", `partial` "부분 완료", `failed` "실패" |
| 길이 | `H시간 M분` (1시간 이상) / `M분` / null이면 "—" |

갱신: 응답에 끝 상태(`done`·`partial`·`failed`)가 아닌 작업이 있으면 5초 뒤 다시 부른다. 언마운트 시 타이머 정리.

복사 형식 안내: "결과는 `00:14:32 아티스트 - 곡명` 형식으로 복사할 수 있어요" (와이어프레임 W-47의 반대 순서를 바로잡음).
