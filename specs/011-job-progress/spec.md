---
id: "011"
title: 결과 화면 — 진행 상태와 헤더
status: Planned
milestone: M2
domains: [ING, UI]
prd: [FR-06, FR-09]
depends_on: ["002", "005", "009"]
---

# 011 결과 화면 — 진행 상태와 헤더

## 배경
제출 후 이동하는 `/jobs/{jobId}` 화면이 없다. 처리 중이면 진행 상황을, 끝나면 결과 영역을 보여줘야 한다.
트랙 목록(013)과 내보내기(014)는 이 화면의 결과 영역에 붙는다.

## 사용자 스토리
- 영상을 제출한 사용자로서 처리가 어디까지 왔는지 보고, 끝나면 바로 결과를 보고 싶다.

## 요구사항
- R1. 라우트 `/jobs/[jobId]`. 숫자가 아닌 id는 Next.js not found.
- R2. 헤더: 제목(없으면 "제목 없음"), 플랫폼 배지, 길이, 끝났으면 "분석 완료 YYYY.MM.DD HH:mm".
- R3. 끝나지 않았으면 `progressText`, 단계 체크리스트, 진행 바를 보여주고 4초마다 상태를 다시 부른다.
- R4. `done`·`partial`이 되면 폴링을 멈추고 타임라인을 다시 불러 결과 영역을 보여준다. `partial`이면 안내를 덧붙인다.
- R5. `failed`면 폴링을 멈추고 실패 안내와 홈 링크를 보여준다.
- R6. 404면 "작업을 찾을 수 없어요" + 홈 링크, 401이면 로그인 안내.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `segmenting` 응답, Then `progressText`·단계 4개(완료 표시 포함)·진행 바가 보인다 | R3 | unit |
| AC-2 | Given 진행 중, When 4초 지나면, Then `GET /jobs/{id}`를 다시 부른다 | R3 | unit |
| AC-3 | Given 다음 응답이 `done`, Then 폴링이 멈추고 타임라인을 다시 부르며 결과 영역("처리가 끝났어요")이 보인다 | R4 | unit |
| AC-4 | Given `partial`, Then 결과 영역과 "일부 구간을 처리하지 못했어요. 나머지 결과는 그대로 쓸 수 있어요"가 보인다 | R4 | unit |
| AC-5 | Given `failed`, Then 폴링이 멈추고 "분석에 실패했어요"와 홈 링크가 보인다 | R5 | unit |
| AC-6 | Given 404 / 401, Then "작업을 찾을 수 없어요" / "로그인이 필요해요"가 보인다 | R6 | unit |
| AC-7 | Given 타임라인 `sourceTitle`·`platform`·`durationSeconds`, Then 헤더에 제목·배지·길이가 보이고, 제목이 null이면 "제목 없음"이다 | R2 | unit |
| AC-8 | Given `done`과 `updatedAt`, Then 헤더에 "분석 완료" 시각이 보인다 | R2 | unit |
| AC-9 | Given 로그인 상태에서 짧은 wav를 제출, When 결과 화면에서 기다리면, Then "처리가 끝났어요"가 보인다 | R3, R4 | e2e |

## 계약
[contract.md](contract.md).

## 데이터 변경
없음.

## 범위 밖
- 트랙 목록·편집(013), 내보내기(014), 썸네일·채널명·플레이어·파형 (Post-MVP)

## 미결 사항
없음.

## 검증 기록
