---
id: "078"
title: 결과 화면 2단 레이아웃 (시안 _1)
status: Done
milestone: Post-MVP
domains: [UI]
prd: [FR-11, FR-12, FR-13, FR-14, FR-20, NFR-08, NFR-10]
depends_on: ["077"]
---

# 078 결과 화면 2단 레이아웃

## 배경
사용자 시안 `~/Downloads/tracksync_UI/_1/screen.png`(2026-12-03)이 결과 화면의 기준이다. 지금 결과 화면(`components/job-view.tsx`·`result-area.tsx`)은 폭 `max-w-3xl`
한 열에 헤더 카드 → "트랙" 카드(플레이어·추가 폼·트랙 목록·댓글 미리보기+전체 복사·TXT/CSV)를 쌓은 구조다. 시안은 **헤더 카드 → 왼쪽(플레이어 + 지금 재생 중) | 오른쪽(복사 카드 → 트랙 카드들 → 댓글 미리보기)** 2단이다.
077에서 사용자는 "실제 값으로 보여 줄 수 있는 시안 요소는 넣는다"를 기본으로 정했고, 아이콘(`lucide-react`)을 들였다.

코드에서 확인한 사실:
- 트랙의 `confidence`는 곡 인식 점수가 아니다: 구간 분류기(`segmentation/audioset.py`)의 노래 점수(0~1)로 `method=segment` 후보에만 있고,
  곡을 확정하거나(`tracklist/service.py` confirm) 사람이 고치면 `None`이 된다. 그래서 시안의 "99.8% 매칭"·헤더 "인식 신뢰도 99.4%"는 거짓이 된다(NFR-10).
  대신 후보 트랙에 **"가창 87%"**(노래일 점수)로 보인다. 헤더 평균은 넣지 않는다(의미가 다른 값의 평균).
- 플레이어 위 "NOW PLAYING — 곡" 겹침 글자(`video-player.tsx`)가 영상 일부를 가린다. 시안처럼 플레이어 아래 별도 카드로 옮긴다.
- 복사 알림("클립보드에 복사했어요")은 버튼 옆 글자라 버튼이 화면 밖이면 안 보인다(`copy-button.tsx`). 시안의 복사 토스트로 바꾼다.
- 업로드 작업은 플레이어가 없다(029): 왼쪽 칸이 비므로 한 열로 쌓는다.

시안 요소 분류(넣는 것 / 다른 스펙 / 빼는 것):
- **넣는다**: 헤더 카드(썸네일 + 길이 배지, 플랫폼·채널·분석 완료, 제목 두 줄, 아이콘 붙은 통계 줄, 타임스탬프 복사), 2단 배치, 지금 재생 중 카드(#번호·제목·아티스트),
  복사 카드(제목·큰 전체 복사·TXT/CSV·직접 곡 추가), 트랙 카드(재생 타일·시각 칩·길이·가창 점수·재생 중 강조·아이콘 수정/삭제), 댓글 미리보기 카드(아이콘 제목·안내 줄), 복사 토스트.
- **다른 스펙**: 파형·감지 구간·음악/토크 비율(079), 형식 선택·검색(080), 공유 버튼·공유 링크(081).
- **뺀다(NFR-10)**: "인식 신뢰도 99.4%", "99.8% 매칭", "VOD REPLAY SYNC 1080p60", "Stems separation OK", 장르·조성(Key), 평균 인식 시간·MR 분리율·저작권 상태 카드,
  자체 재생 컨트롤(유튜브 플레이어 자체 컨트롤을 쓴다), "TrackSync AI 실시간 음원 분석 생성" 서명, 셸의 PRO·알림·할당량.

## 사용자 스토리
- 스트리머로서 영상을 보면서 오른쪽 트랙 목록을 고치고, 지금 어떤 곡이 재생 중인지 크게 보고 싶다.
- 스트리머로서 화면 위쪽에서 바로 전체 복사하고, 복사됐는지 어디서든 알고 싶다.
- 스트리머로서 곡명이 빈 후보가 정말 노래 구간인지 점수로 가늠하고 싶다.

## 요구사항
- R1. **폭.** 결과 화면 본문 최대 폭은 `max-w-6xl`이다. (FR-20)
- R2. **헤더 카드.** 썸네일(160×90, https일 때만) 오른쪽 아래에 영상 길이 배지, 위 줄에 플랫폼·채널·상태·"분석 완료 {시각}", 제목은 최대 두 줄,
  아래 통계 줄에 아이콘과 함께 "총 N곡"·"곡명 미정 N개"·"총 가창시간 X"·"영상 길이 X"(값 있을 때만), 오른쪽에 아이콘 붙은 "타임스탬프 복사". (FR-12)
- R3. **2단.** 유튜브 작업(플레이어 있음)은 1024px(`lg`) 이상에서 왼쪽(플레이어 + 지금 재생 중, 스크롤해도 따라옴)과 오른쪽(복사 카드 → 트랙 카드 → 댓글 미리보기)이 나란히,
  그 미만과 업로드 작업은 한 열로 쌓인다. (FR-20)
- R4. **지금 재생 중 카드.** 재생 중인 트랙이 있으면 "#{순번} NOW PLAYING", 제목(없으면 "곡명 미정"), 아티스트를, 없으면 "트랙을 누르면 그 시각부터 재생돼요"를 보인다.
  플레이어 위 겹침 글자는 없다. (FR-20)
- R5. **복사 카드.** 제목 "유튜브 댓글용 타임스탬프", 카드 폭의 "전체 복사", 그 아래 "TXT 받기"·"CSV 받기"·"직접 곡 추가". "직접 곡 추가"는 트랙 추가 폼의 시작 시각 칸으로 포커스를 옮긴다. (FR-11, FR-12, FR-13)
- R6. **트랙 카드.** 트랙마다 카드 하나. 재생할 수 있으면 왼쪽에 재생 타일(재생 중이면 다른 아이콘·포인트 채움), 시작 시각 칩·길이·(후보면) "가창 N%"·(재생 중이면) "재생 중",
  아래 제목·아티스트·메모. 수정·삭제는 아이콘 버튼이고 이름("{곡} 수정"·"{곡} 삭제")은 그대로다. 재생 중 카드는 포인트 테두리. (FR-11, FR-14, FR-20, NFR-10)
- R7. **댓글 미리보기 카드.** 아이콘 붙은 제목 "유튜브 댓글 미리보기", 미리보기(`댓글 미리보기`) 또는 빈 안내, 아래 안내 줄 "유튜브 댓글에 붙여넣으면 시각이 재생 링크로 바뀌어요". 복사 버튼은 복사 카드에만 있다. (FR-12)
- R8. **복사 토스트.** 복사에 성공하면 화면 아래 가운데에 "클립보드에 복사했어요" 토스트가 2초 보인다(`role="status"`). 실패 문구는 지금처럼 버튼 옆에 남는다. (FR-12)
- R9. **회귀.** 기존 이름("분석 결과"·"작업 요약"·"트랙 목록"·"영상 플레이어"·"전체 복사"·"트랙 추가"·"챕터 추가"·"{곡} 수정/삭제"·"재생 중"·"댓글 미리보기")과 동작(재생 동기화·편집·삭제·추천 곡 확정·추가)은 그대로다.
  e2e는 계약이 바꾸는 두 곳(NOW PLAYING 위치, 업로드 배치 확인)만 고친다. (NFR-08)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 결과 화면, Then `main`이 `max-w-6xl`이다 | R1 | unit |
| AC-2 | Given https 썸네일·`durationSeconds` 3725인 헤더, Then 썸네일 위 "01:02:05" 배지, 위 줄에 플랫폼·채널·"분석 완료", 제목 `line-clamp-2`, 통계 줄 "총 N곡"·"총 가창시간"·"영상 길이"에 `svg[aria-hidden]`, 버튼 "타임스탬프 복사" 안에 `svg[aria-hidden]` | R2 | unit |
| AC-3 | Given `durationSeconds` null·썸네일 null인 헤더, Then 썸네일·배지·"영상 길이"가 없다 | R2 | unit |
| AC-4 | Given `videoId`가 있는 결과, Then 영역 "분석 결과"가 `lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]` 격자이고 첫 칸에 "영상 플레이어"와 "지금 재생 중"(`lg:sticky`), 둘째 칸에 복사 카드 → 트랙 카드 → 댓글 미리보기 순서다 | R3 | unit |
| AC-5 | Given `videoId`가 null인 결과, Then 격자 클래스가 없고 "영상 플레이어"·"지금 재생 중"이 없으며 복사 카드가 첫 자식이다 | R3 | unit |
| AC-6 | Given 재생 중인 트랙이 목록의 3번째(제목 "사건의 지평선", 아티스트 "윤하"), Then 지금 재생 중 카드에 "#3 NOW PLAYING"·"사건의 지평선"·"윤하"; 재생 전이면 "트랙을 누르면 그 시각부터 재생돼요"; 제목 없는 트랙이면 "곡명 미정" | R4 | unit |
| AC-7 | Given 영상 플레이어, Then 영역 안에 "NOW PLAYING" 글자가 없고 폭 제한(`max-w-2xl`)이 없다 | R4 | unit |
| AC-8 | Given 복사 카드, Then "전체 복사"가 `BUTTON_PRIMARY_LG`이고 "TXT 받기"·"CSV 받기"·"직접 곡 추가"가 보이며, When "직접 곡 추가"를 누르면 트랙 추가 폼의 "시작 시각" 칸에 포커스가 간다 | R5 | unit |
| AC-9 | Given `onPlay`가 있는 트랙 목록, Then 각 트랙이 `CARD` 카드이고 재생 블록 안에 재생 타일(`svg[aria-hidden]`)과 시작 시각 칩(`font-mono`)이 있으며, 재생 중 트랙 카드는 `border-secondary`이고 타일 아이콘이 바뀐다 | R6 | unit |
| AC-10 | Given `confidence` 0.874·`title` null인 후보와 `confidence` null인 트랙, Then 앞 카드에 "가창 87%", 뒤 카드에는 "가창"이 없다; `confidence`가 0~1 밖이면 보이지 않는다 | R6 | unit |
| AC-11 | Given 트랙 카드, Then "{곡} 수정"·"{곡} 삭제" 버튼이 글자 없이 `svg[aria-hidden]`만 보이고, 누르면 기존 편집 폼·삭제 확인이 열린다 | R6, R9 | unit |
| AC-12 | Given 댓글 미리보기 카드, Then 제목 "유튜브 댓글 미리보기" 앞 `svg[aria-hidden]`, 미리보기 `pre` 또는 빈 안내, 안내 줄이 보이고 "전체 복사" 버튼은 없다 | R7 | unit |
| AC-13 | Given 복사 버튼, When 복사에 성공하면, Then `role="status"` "클립보드에 복사했어요"가 `fixed` 토스트로 보이고 2초 뒤 사라지며, 실패하면 버튼 옆 `role="alert"`가 남는다 | R8 | unit |
| AC-14 | Given 실제 프런트·백엔드와 업로드로 끝난 작업, When 결과 화면을 열면, Then 한 열에 복사 카드 → 트랙 카드 → 미리보기가 보이고, "직접 곡 추가"가 시작 시각 칸에 포커스를 주며, 트랙을 추가하고 "전체 복사"를 누르면 토스트가 보인다 | R3, R5, R8 | e2e |
| AC-15 | Given 기존 Playwright 스펙 전체(계약의 두 곳 수정 포함), Then 통과한다 | R9 | e2e |
| AC-16 | Given 갱신된 문서, Then DESIGN.md 11장 "분석 결과" 행이 이 스펙의 넣는 것·빼는 것과 같다 | R2~R8 | 문서 (spec-verify에서 확인) |
| AC-17 | Given 결과 화면(유튜브 스텁·업로드)을 라이트·다크 × 1440·375px로 띄워 시안 `_1`과 나란히 봄, Then 헤더 → 2단(왼쪽 플레이어·재생 중 | 오른쪽 복사·트랙·미리보기) 구조가 같고 375px 가로 스크롤이 없다 | R2~R8 | 문서 (설계 대조 점검·spec-verify 스크린샷) |

## 계약
[contract.md](contract.md). API 변경 없음.

## 데이터 변경
없음.

## 범위 밖
- 파형·감지 구간·음악/토크 비율(079), 내보내기 형식 선택·트랙 검색·필터(080), 공유 버튼·링크(081).
- 배경의 "뺀다" 목록 전부.
- 트랙 목록 자체 스크롤 영역(왼쪽 칸이 따라오므로 필요 없음).

## 미결 사항
없음. 결정(2026-12-04): 시안 요소 분류는 077의 사용자 원칙(실데이터만 최대 포함)을 따른다. `confidence`는 노래 점수라 "가창 N%"로 표기한다(시안의 "매칭"·"인식 신뢰도"는 사실과 달라 뺀다).

## 검증 기록
- 날짜: 2026-12-04. 커밋 범위: `03f158d..HEAD` (Codex 구현 커밋 16개 `5c545bb`~`80ba2de` + Claude 문서 커밋). 구현은 codex-relay(Codex gpt-6.1-sol medium), 검토·점검은 Claude. Codex STOPPED 0회.
- 백엔드(변경 없음, 회귀 확인): ruff·format(621 files)·mypy(77 files) 통과, unit `831 passed`, integration `200 passed`, 전체 `1031 passed, 8 deselected`,
  `TOTAL 3482 0 718 0 100%` (`Required test coverage of 100% reached. Total coverage: 100.00%`), e2e `8 passed`.
- 프런트엔드(T16 뒤): lint·typecheck 통과, vitest `45 files, 290 passed`, 구문 686/686·분기 634/634·함수 195/195·라인 600/600(100%), build 통과, Playwright `33 passed`(기존 32 + result-layout 1).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | job-view.test.tsx "uses the wide page width" | 통과 |
| AC-2·3 | result-header.test.tsx "shows a large thumbnail…", "hides the thumbnail…", "keeps the thumbnail wrapper…" | 통과 |
| AC-4·5 | result-area.test.tsx "lays out a player column…", "stacks one column for uploads and focuses the add form" | 통과 |
| AC-6 | now-playing-card.test.tsx 두 테스트, result-area.test.tsx 순번 | 통과 |
| AC-7 | video-player.test.tsx "has no overlay and no width cap" | 통과 |
| AC-8 | copy-card.test.tsx, track-form.test.tsx "gives the start input a fixed id", result-area.test.tsx 포커스 | 통과 |
| AC-9 | track-list.test.tsx "draws each track as a card…", "has no play tile without a player", "lets the play block take the free width" | 통과 |
| AC-10 | track-list.test.tsx "shows the singing score only for valid confidences" | 통과 |
| AC-11 | track-list.test.tsx "uses icon buttons for edit and delete" | 통과 |
| AC-12 | comment-preview.test.tsx "shows the preview card…" | 통과 |
| AC-13 | copy-button.test.tsx 두 테스트 | 통과 |
| AC-14 | e2e/result-layout.spec.ts | 통과(확인 테스트, 가드: 이름 한 글자 변경 → 1 failed) |
| AC-15 | Playwright 전체 33개(video-player.spec 두 곳·thumbnail.spec 크기 수정 포함) | 통과 |
| AC-16 | DESIGN.md 11장 "분석 결과" 행 | 일치(`7c211f8`) |
| AC-17 | 스크린샷 대조 | 통과(T14~T16 뒤) |

- 계약 대조: 화면 트리·문구·아이콘·클래스 일치(복사 카드 설명 삭제는 계약·R5에 반영). 재생 중 카드는 CARD 문자열 치환으로 테두리·바탕 클래스가 겹치지 않는다. diff에 `any`·`@ts-ignore`·hex 색 없음. `agent_scope --range` 전 구간 통과.
- 설계 대조 점검에서 고친 것(모두 계약 누락): 후보 트랙의 "가창 87%" 때문에 수정·삭제가 다음 줄로 밀림(T14), 375px 헤더 길이 배지가 카드 끝에 붙음(T15), 복사 카드 설명과 미리보기 안내가 같은 문장(T16).
- 화면 확인: e2e DB(`data/e2e.db`)의 업로드 작업 + 유튜브 작업은 기존 video-player.spec 방식의 플레이어 흉내와 `/timeline` 응답 가로채기(트랙 5개, 노래 점수 0.874 후보 1개, https 썸네일, 긴 제목)로
  유튜브·업로드 × 라이트·다크 × 1440·375px 8장 — 가로 넘침 0px, 콘솔 오류 0. 시안 `_1`과 헤더 → 2단 구조·순서 같음. "Sparks 재생" 클릭 → "#4 NOW PLAYING"·카드 강조 확인. 임시 스크린샷 스크립트는 지웠다.
- 확인 못 함: 실제 유튜브 플레이어(오프라인 흉내만), 실제 분류기가 만든 후보의 점수(응답 가로채기로만), 스크롤 중 왼쪽 칸 sticky 동작(정지 스크린샷만), Safari·Firefox.
