---
id: "081"
title: 공유 링크 (읽기 전용 트랙 목록)
status: In Progress
milestone: Post-MVP
domains: [UI, TRK, IDN]
prd: [FR-25, NFR-08]
depends_on: ["080"]
---

# 081 공유 링크

## 배경
시안 `~/Downloads/tracksync_UI/_1`의 결과 화면에는 "공유"·"공유 링크" 버튼이 있다. 지금은 결과를 남에게 보여 줄 방법이 없다: 결과 API(`GET /timeline/{id}`)와 화면은
로그인한 주인만 볼 수 있다(`api/ownership.py` `owned_video`).

사용자 결정(2026-12-05):
- **공개 범위**: 링크를 가진 누구나 로그인 없이 본다(추측할 수 없는 무작위 토큰, 검색엔진 색인 막음).
- **만료**: 없음. 주인이 취소하면 즉시 막힌다. 다시 만들면 새 링크다.
- **공유 화면**: 트랙 목록과 복사만(제목·채널·곡 수, 곡명 있는 트랙 목록, 댓글 형식 선택·전체 복사·미리보기). 플레이어·구간·편집·후보·계정 정보는 없다.

코드에서 확인한 사실:
- 새 테이블은 시작 시 `create_all`이 기존 DB에도 만든다(`api/main.py` `lifespan`). 기존 테이블에 컬럼을 더하는 것이 아니라 새 테이블이라 기존 로컬 DB에 문제없다.
- 앱 셸(`components/app-shell.tsx`)은 `/login`만 셸 없이 그린다. 공유 화면은 로그인하지 않은 사람이 보므로 사이드바·로그인 버튼 대신 셸 없이 자체 머리 줄을 둔다.
- 댓글 만들기는 `lib/export.ts` `formatComment`(080, 형식 네 가지)를 그대로 쓴다.

## 사용자 스토리
- 스트리머로서 결과를 링크 하나로 시청자·편집자에게 보내고, 원할 때 끊고 싶다.
- 시청자로서 로그인 없이 그 방송의 곡 목록을 보고 내가 쓰는 형식으로 복사하고 싶다.

## 요구사항
- R1. **링크 데이터.** 작업마다 공유 링크는 0개 또는 1개다. 토큰은 `secrets.token_urlsafe(24)`(추측 불가)이고 유일하다. 취소하면 행을 지운다. (FR-25)
- R2. **주인 API.** `GET /jobs/{jobId}/share`는 `{token}`(없으면 `null`), `POST`는 링크를 만들거나 있는 것을 돌려주고, `DELETE`는 지운다(204, 없어도 204).
  비로그인 401, 남의·없는 작업 404(`"no job with that id"`). (FR-25)
- R3. **공개 API.** `GET /shared/{token}`은 로그인 없이 제목·플랫폼·채널·영상 길이와 **곡명 있는** 트랙(`kind`·`startTime`·`endTime`·`title`·`artist`·`note`)을 준다.
  모르는·취소된 토큰은 404 `"share link not found"`. 트랙 id·점수·방법·추천 곡·원본 주소·썸네일·주인 정보는 주지 않는다. (FR-25, NFR-08)
- R4. **공유 카드(주인).** 결과 화면 복사 카드 아래 카드 "공유 링크"가 상태에 따라 "공유 링크 만들기" 또는 링크 주소(읽기 전용)·"링크 복사"·"공유 취소"를 보인다. (FR-25)
- R5. **공유 화면.** `/shared/{token}`은 셸 없이 머리 줄(로고 + "TrackSync로 정리한 타임라인")과 제목·채널·"총 N곡", 댓글 형식 선택·"전체 복사", 읽기 전용 트랙 목록, 댓글 미리보기를 보인다.
  없는 링크면 "공유가 끝났거나 없는 링크예요". 검색엔진 색인을 막는다(`robots: noindex`). (FR-25)
- R6. **회귀.** 기존 결과 화면·API·이름은 그대로다. (NFR-08)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 내 작업, When `POST /jobs/{id}/share` 두 번, Then 둘 다 200·같은 `token`(길이 32, URL 안전 문자)이고, `GET`이 그 토큰을 준다 | R1, R2 | integration |
| AC-2 | Given 공유된 작업, When `DELETE /jobs/{id}/share`, Then 204이고 `GET`이 `{"token": null}`, 다시 `DELETE`도 204, 다시 `POST`하면 다른 토큰 | R1, R2 | integration |
| AC-3 | Given 비로그인, Then 세 주인 API가 401; Given 남의 작업·없는 id, Then 404 `{"detail": "no job with that id"}` | R2 | integration |
| AC-4 | Given 곡명 있는 트랙 2개·후보 1개·챕터 1개가 있는 공유된 작업, When 쿠키 없이 `GET /shared/{token}`, Then 200이고 `tracks`가 곡명 있는 3개(챕터 포함)를 시작 시각 순으로, 계약의 필드만 담는다(id·confidence·method·suggestions·sourceUrl·thumbnailUrl 없음) | R3 | integration |
| AC-5 | Given 모르는 토큰과 취소된 토큰, When `GET /shared/{token}`, Then 404 `{"detail": "share link not found"}` | R3 | integration |
| AC-6 | Given 공유 카드, `GET`이 `null`, Then "공유 링크 만들기"가 보이고, 누르면 `POST` 뒤 링크 주소 `{origin}/shared/{token}`(읽기 전용 입력칸 "공유 링크 주소")·"링크 복사"·"공유 취소"가 보인다 | R4 | unit |
| AC-7 | Given 공유된 카드, When "공유 취소", Then `DELETE` 뒤 "공유 링크 만들기"로 돌아가고, 요청 실패면 "공유 링크를 바꾸지 못했어요"가 보인다 | R4 | unit |
| AC-8 | Given `fetchSharedTimeline`, Then 200 본문은 가드를 통과해 돌려주고, 404는 `notFound`, 그 밖·모양 다름·네트워크 오류는 `failed` | R5 | unit |
| AC-9 | Given 공유 화면 데이터, Then 머리 줄 문구·제목·채널·"총 2곡", 형식 선택 "댓글 형식"·"전체 복사", 트랙 카드(시각·곡명·아티스트, 수정·삭제 버튼 없음), 미리보기가 보이고, 형식을 바꾸면 미리보기가 바뀐다 | R5 | unit |
| AC-10 | Given 없는 링크, Then "공유가 끝났거나 없는 링크예요"와 홈 링크; 응답 전엔 "불러오는 중" | R5 | unit |
| AC-11 | Given 경로 `/shared/abc`, Then 앱 셸(사이드바·상단바)이 없다; `/jobs/1`은 셸이 있다 | R5 | unit |
| AC-12 | Given 실제 프런트·백엔드, When 주인이 결과 화면에서 "공유 링크 만들기" 후 그 주소를 **쿠키 없는 새 브라우저 컨텍스트**로 열면, Then 트랙 목록이 보이고, 주인이 "공유 취소"한 뒤 다시 열면 "공유가 끝났거나 없는 링크예요" | R2~R5 | e2e |
| AC-13 | Given 기존 Playwright·pytest 전체, Then 통과한다 | R6 | e2e |
| AC-14 | Given 갱신된 문서, Then PRD FR-25, ERD `share_links`, 계약 색인, DESIGN.md 11장(공유 화면 행)이 이 스펙과 같다 | R1~R5 | 문서 (spec-verify에서 확인) |
| AC-15 | Given 결과 화면 공유 카드와 공유 화면을 라이트·다크 × 1440·375px로 봄, Then 가로 스크롤이 없고 공유 화면에 편집 요소·계정 정보가 없다 | R4, R5 | 문서 (설계 대조 점검·spec-verify 스크린샷) |

## 계약
[contract.md](contract.md).

## 데이터 변경
새 테이블 `share_links` — [docs/erd.md](../../docs/erd.md)를 같은 커밋에서 고친다. 기존 테이블 변경 없음.

## 범위 밖
- 만료·조회수·비밀번호, 링크 여러 개, 공유 화면의 플레이어·구간·후보, 작업 삭제 시 링크 정리(작업 삭제 기능이 없다), 공개 API 요청 제한(운영 스펙에서).

## 미결 사항
없음. 사용자 결정(2026-12-05): 링크 가진 누구나, 취소할 때까지 유지, 공유 화면은 트랙 목록과 복사만.

## 검증 기록
spec-verify가 채운다.
