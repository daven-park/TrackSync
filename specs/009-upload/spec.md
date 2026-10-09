---
id: "009"
title: 업로드 & 분석 화면 (링크·파일 제출)
status: Planned
milestone: M2
domains: [ING, UI]
prd: [FR-02, FR-03, FR-04, FR-05]
depends_on: ["005", "006", "007"]
---

# 009 업로드 & 분석 화면

## 배경
홈(`/`)은 Phase 0의 곡 카탈로그 표다. 와이어프레임([upload-dark.png](../../docs/design/wireframes/upload-dark.png))의
홈은 YouTube 링크/파일 업로드 제출 화면이다. 백엔드 제출 API는 001·005에 있다.

## 사용자 스토리
- 방송을 마친 스트리머로서 다시보기 링크를 붙여넣거나 녹화 파일을 끌어다 놓아 바로 분석을 시작하고 싶다.
- 실수로 너무 큰 파일이나 잘못된 링크를 넣으면 왜 안 되는지 바로 알고 싶다.

## 요구사항
- R1. 홈의 카탈로그 화면을 걷어내고 소개 문구 + 제출 패널로 바꾼다 (백엔드 `/songs`는 유지).
- R2. "YouTube 링크" / "파일 업로드" 탭으로 입력 방식을 고른다 (기본: YouTube 링크).
- R3. 링크 탭: URL 입력 + "분석 시작". 입력이 비면 버튼 비활성. 제출하면 `POST /jobs/youtube`.
- R4. 파일 탭: 드래그 앤 드롭 영역 + "파일 선택". 고른 파일 이름·크기 표시. 제출하면 `POST /jobs/video`.
- R5. 파일 여러 개를 놓으면 거절, 500MB 초과 파일은 요청 없이 거절.
- R6. 제출이 성공하면 `/jobs/{jobId}`로 이동한다.
- R7. 실패하면 이유를 보여준다 (401 로그인 안내, 413 용량, 422 링크, 그 외, 네트워크).
- R8. 제출 중엔 버튼을 비활성화하고 "제출 중…"을 보여준다.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 홈, Then 소개 제목과 제출 패널이 보이고 곡 카탈로그 표는 없다 | R1 | unit |
| AC-2 | When "파일 업로드" 탭을 누르면, Then 드롭 영역이 보이고 링크 입력은 사라진다 (다시 누르면 반대) | R2 | unit |
| AC-3 | Given 링크 입력, When "분석 시작", Then `POST /jobs/youtube`를 `{"url": …}` 본문·credentials include로 부른다 | R3 | unit |
| AC-4 | Given 빈 링크, Then "분석 시작"이 비활성이다 | R3 | unit |
| AC-5 | Given "파일 선택"으로 고른 파일, When "분석 시작", Then `POST /jobs/video`를 `file` 필드 FormData로 부른다 | R4 | unit |
| AC-6 | When 파일 하나를 드롭 영역에 놓으면, Then 그 파일 이름과 크기가 보인다 | R4 | unit |
| AC-7 | When 파일 두 개를 놓으면, Then "파일은 한 번에 하나만 올릴 수 있어요"가 보이고 선택되지 않는다 | R5 | unit |
| AC-8 | Given 500MB 초과 파일, Then "500MB 이하 파일만 올릴 수 있어요"가 보이고 요청하지 않는다 | R5 | unit |
| AC-9 | Given 202 `{jobId: 12}`, Then `/jobs/12`로 이동한다 | R6 | unit |
| AC-10 | Given 413, Then "500MB를 넘는 영상은 아직 처리할 수 없어요"가 보인다 | R7 | unit |
| AC-11 | Given 422 (링크 탭), Then "영상 정보를 읽을 수 없어요. 링크를 확인해 주세요"가 보인다 | R7 | unit |
| AC-12 | Given 401, Then "로그인이 필요해요"와 `/login` 링크가 보인다 | R7 | unit |
| AC-13 | Given 네트워크 오류, Then "서버에 연결할 수 없어요"가 보이고 버튼이 다시 활성화된다 | R7, R8 | unit |
| AC-14 | Given 로그인 상태, When 짧은 wav 파일을 올리면, Then 주소가 `/jobs/<숫자>`가 된다 | R4, R6 | e2e |

## 계약
[contract.md](contract.md). 백엔드 계약: [001](../001-ingestion-core/contract.md), [005](../005-video-metadata/contract.md).

## 데이터 변경
없음.

## 범위 밖
- 붙여넣기 버튼, 최근 내 라이브 가져오기, 치지직·트위치, AI 모델 설정, 가창 감지기 토글, 통계 (Post-MVP/제외, W-21~W-31)
- 업로드 진행률 표시 — Post-MVP

## 미결 사항
없음.

## 검증 기록
