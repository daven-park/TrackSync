---
id: "141"
title: 곡명 미확인 트랙에 가장 비슷한 추천 곡 표시, 확신 높은 추천 곡을 댓글에 자동 포함
status: Done
milestone: Post-MVP
domains: [UI, EXPORT]
prd: [FR-12, FR-13, FR-15]
depends_on: ["014", "080", "123", "140"]
---

# 141 — 추천 곡 표시와 댓글 자동 포함

## 배경

- 가창 감지 트랙은 곡명 추천 3개를 받지만(123·129·140), 트랙 목록에는 `곡명 미확인` 배지만 보이고 추천은 접힌 `추천 곡 N개` 안에 있다(`frontend/src/components/track-list.tsx` 279줄).
- 댓글 미리보기·복사·TXT는 `formatComment`(`frontend/src/lib/export.ts`)가 만들고, `title`이 null인 트랙은 뺀다. 그래서 추천 곡을 하나씩 확정하기 전에는 댓글에 아무것도 안 나온다.
- 평가 방송 2편(140): 1위 점수 0.80 이상은 정답 65·오답 0, 0.80 미만은 오답이 섞인다. API는 점수 < 0.80이면 `lowConfidence: true`를 준다(140).

## 사용자 결정 (2027-01-01)

- 댓글에는 **1위 추천 곡 중 0.80 이상(`lowConfidence`가 아님)만** 넣는다. 나머지 후보는 지금처럼 뺀다.
- 댓글 카드에 **"추천 곡 포함" 체크박스, 기본 켜짐**. 끄면 지금처럼 확정한 곡만.
- 트랙 목록의 `곡명 미확인` 자리에 **`추천` 배지 + 1위 곡 제목·가수·점수**. 0.80 미만은 흐리게 `확신 낮음`.

## 요구사항

- R1. `formatComment`는 선택적으로 추천 곡을 넣는다: 곡명이 없고 1위 추천의 점수가 숫자이며 `lowConfidence`가 아니면, 그 곡의 가수·제목으로 확정 곡과 같은 형식의 줄을 만든다. 기본은 넣지 않는다(공유 화면·CSV 등 지금 동작 그대로).
- R2. 결과 화면 댓글 카드에 `추천 곡 포함` 체크박스(기본 켜짐)를 두고, 미리보기·전체 복사·TXT 받기가 같은 값을 쓴다.
- R3. 결과 화면 머리글의 `타임스탬프 복사`도 추천 곡을 넣는다(기본 켜짐과 같음, 형식은 지금처럼 기본 형식).
- R4. 트랙 목록에서 곡명이 없고 추천이 있는 트랙은 `곡명 미확인` 배지 대신 `추천` 배지와 1위 곡 제목·가수·점수를 보인다. 점수가 0.80 미만이면 흐리게 `확신 낮음`. 추천이 없으면 지금처럼 `곡명 미확인`.
- R5. 곡을 확정하는 동작(`추천 곡 N개` 펼치기·선택·확정)과 `곡명 미확인 N개` 집계는 그대로다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 곡명 없는 트랙 3개(1위 0.91 / 1위 0.72 `lowConfidence` / 1위 점수 없음)와 확정 곡 1개, When `formatComment(input, format, { includeSuggestions: true })`, Then 확정 곡과 0.91 곡만 시간순 줄, 4가지 형식 모두 확정 곡과 같은 규칙(메모 포함) | R1 | unit |
| AC-2 | Given 같은 입력, When 옵션 없이 / `false`, Then 지금과 같다(곡명 없는 트랙 모두 뺌) | R1 | unit |
| AC-3 | Given 결과 화면, When 처음 보임, Then `추천 곡 포함` 체크박스가 켜져 있고 미리보기에 0.91 곡 줄이 있다. 끄면 줄이 사라진다 | R2 | unit |
| AC-4 | Given 체크박스 켜짐/꺼짐, When TXT 받기, Then 미리보기와 같은 문자열을 받는다 | R2 | unit |
| AC-5 | Given 확신 높은 추천이 있는 결과, When 머리글 `타임스탬프 복사`, Then 그 줄이 들어간다 | R3 | unit |
| AC-6 | Given 곡명 없는 트랙(추천 있음·0.80 이상 / 0.80 미만 / 점수 없음 / 추천 없음), When 트랙 목록, Then 각각 `추천`+제목·가수·`점수 0.91` / 흐리게 `점수 0.72 · 확신 낮음` / 점수 줄 없음 / `곡명 미확인` | R4 | unit |
| AC-7 | Given 추천 확정 흐름, When 펼치고 선택·확정, Then 지금과 같다. 머리글 `곡명 미확인 N개`도 그대로 | R5 | unit |
| AC-8 | Given 실제 백엔드에 점수 있는 추천을 넣은 결과, When 결과 화면, Then 행에 `추천` 곡, 미리보기에 0.80 이상 곡 줄만, 체크 해제 시 사라짐. 라이트·다크·375px 스크린샷 | R1~R4 | e2e |
| AC-9 | 프런트 lint·typecheck·커버리지 100%(라인·브랜치·함수·구문) | R1~R5 | unit |

## 계약

[contract.md](contract.md). 도메인 계약 [export.md](../../docs/contracts/domains/export.md) "유튜브 댓글 포맷"에 141 규칙을 더한다.

## 데이터 변경

없음. 백엔드 변경 없음(API가 이미 `suggestions`·`score`·`lowConfidence`를 준다).

## 범위 밖

- 공유 화면(공개 API는 추천을 주지 않는다), CSV(이미 후보 트랙을 빈 곡명으로 포함).
- 재생 중 카드(`now-playing-card.tsx`)·파형 말풍선(`waveform-tooltip.tsx`)의 `곡명 미확인` 문구.
- 추천 곡을 자동으로 확정 저장하기(댓글에만 넣고 DB 트랙은 바꾸지 않는다).

## 미결 사항

없음.

## 검증 기록

- 날짜: 2027-01-01. 커밋 범위: `10b04eb..892d13b`(T1 `ef9bf9d`, T2 `c108de4`, T3 `ac1f7a5`, T4 `663a614`, T5 `e6899a3`, T6 `e809789`, T7 `b0d3857`, T8 `aaa249c`, T9 `892d13b`).
- 프런트: `pnpm lint`·`pnpm typecheck` 통과, `Test Files 92 passed (92)`, `Tests 526 passed (526)`, 커버리지 표에 100% 미만 파일 없음(임계값 100%), Playwright `57 passed (4.0m)`. 백엔드는 바꾸지 않았다.

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1·AC-2 | `export.test.ts` — `adds a confident top suggestion for an untitled track when asked`, `leaves untitled tracks out by default`, `confidentSuggestion` | 통과 |
| AC-3 | `copy-card.test.tsx` `toggles the suggested songs`, `result-area.test.tsx` `includes confident suggestions in the preview until the box is unchecked` | 통과 |
| AC-4 | `export-buttons.test.tsx` `downloads the suggested lines only when includeSuggestions is on` | 통과 |
| AC-5 | `job-view.test.tsx` `copies confident suggestions from the header` | 통과 |
| AC-6·AC-7 | `track-list.test.tsx` `shows the closest suggestion in place of 곡명 미확인`, 기존 추천 확정 테스트 | 통과 |
| AC-8 | `e2e/suggested-comment.spec.ts`, `e2e/song-suggestions.spec.ts` | 통과 |
| AC-9 | 위 수치 | 통과 |

- 계약 대조: 1~6절 diff 대조 일치. 점수 기준 숫자를 프런트에 쓰지 않고 `lowConfidence`만 본다. `any`·`@ts-ignore`·`as` 없음.
- 화면 확인(e2e 스크린샷, 라이트 1280px·다크 375px): 행에 `추천` 배지·곡명, 가수 줄, 점수 줄. 0.72 행은 흐리게 `확신 낮음`. 댓글 미리보기에 `00:10 가수 A - 별빛`만, 체크 해제 시 사라짐. 375px에서 가수·점수가 중간에 끊기던 것을 T7~T9로 고쳤다(두 번 고친 끝에 가수와 점수를 다른 줄로).
- Dev 반영(2027-01-01): develop `0a24135`로 릴리스, 컨테이너 healthy, 인식 목록 clews-140 그대로. 실제 방송 결과 화면은 사용자가 확인한다(작업 8에서 0.80 이상 1위 추천 17곡이 댓글에 들어가야 한다).
