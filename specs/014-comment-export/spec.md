---
id: "014"
title: 유튜브 댓글 내보내기 (미리보기·복사·TXT/CSV)
status: Done
milestone: M2
domains: [EXP, UI]
prd: [FR-12, FR-13]
depends_on: ["013"]
---

# 014 유튜브 댓글 내보내기

## 배경
이 서비스의 핵심 산출물은 유튜브 댓글에 붙여넣는 타임스탬프 목록이다(PRD 1장). 트랙(013)을 그 형식으로
미리 보고, 한 번에 복사하고, 파일로 내려받게 한다. 와이어프레임 결과 화면의 "유튜브 댓글용 타임스탬프"
영역과 "유튜브 댓글 포맷 미리보기"에 해당한다.

## 사용자 스토리
- 스트리머로서 결과 화면에서 버튼 한 번으로 댓글 텍스트를 복사해 유튜브에 붙여넣고 싶다.
- 기록을 따로 보관하고 싶을 때 TXT나 CSV로 받고 싶다.
- 결과 헤더의 한글 문구가 자간이 벌어져 어색하지 않았으면 좋겠다. 입력이 거절되면 한국어로 이유를 알려 줬으면 한다.

## 014에서 함께 바꾸는 것 (사용자 요청, 2026-10-11)
내보내기와 같은 화면을 다듬는 두 가지를 이 스펙에서 같이 처리한다. 둘 다 결정이 끝난 사항이다.
- **결과 헤더 글꼴**: 지금 `ResultHeader`는 메타 줄 전체(길이·총 N곡·총 가창시간·분석 완료)가 모노 폰트(`font-mono`)라 한글 라벨
  ("총 가창시간", "분석 완료")의 자간이 벌어져 보인다. 메타 줄은 본문 폰트(Plus Jakarta Sans) + `tabular-nums`로 바꾼다.
  모노 폰트는 **트랙 행의 시작·끝 시각과 댓글 미리보기**에만 쓴다. 이전 규칙을 적은 문서(DESIGN.md 11장, 011·013 계약, CONTRIBUTING.md 4장)에
  "014에서 갱신" 메모를 단다.
- **서버 검증 오류의 한국어 문구**: 013의 트랙 편집 화면은 422의 문자열 `detail`을 그대로 보여 줘서 영어가 화면에 나온다.
  백엔드의 영어 `detail`은 API 계약(012)이라 그대로 두고, 프런트가 `lib/tracks.ts` 한 곳에서 한국어로 바꾼다.

## 요구사항
- R1. 댓글 포맷·CSV·파일 이름 규칙은 [export.md](../../docs/contracts/domains/export.md)를 그대로 따른다.
- R2. 결과 영역에 미리보기와 안내 문구를 보여준다.
- R3. "전체 복사"는 미리보기 텍스트를 클립보드에 넣고 완료를 잠깐 알린다. 실패하면 직접 복사하도록 안내한다.
- R4. 헤더의 "타임스탬프 복사"도 같은 텍스트를 복사한다.
- R5. TXT·CSV 다운로드.
- R6. 내보낼 곡(곡명 있는 트랙)이 없으면 복사(미리보기의 "전체 복사"와 헤더의 "타임스탬프 복사")·TXT 버튼은 비활성이고 미리보기 자리에 안내를 보여준다. CSV는 트랙이 하나라도 있으면 활성.
- R7. 결과 헤더 메타 줄은 본문 폰트 + `tabular-nums`다. 모노 폰트는 트랙 행의 시각과 댓글 미리보기에만 쓴다.
- R8. 트랙 추가·수정이 서버 422로 거절되면 한국어 문구만 보여준다. 영어 서버 문자열을 그대로 보여주지 않는다.

## 수용 기준

| ID | 수용 기준 | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 길이 4시간·트랙 2개(순서 뒤섞임), Then `formatComment` = `00:14:32 윤하 - 사건의 지평선\n00:28:10 NewJeans - Hype Boy` | R1 | unit |
| AC-2 | Given 길이 50분, Then 시각이 `MM:SS`다 | R1 | unit |
| AC-3 | Given 길이 null·가장 늦은 시작 3700초, Then `HH:MM:SS`다 | R1 | unit |
| AC-4 | Given 곡명 없는 트랙, Then 댓글 포맷에서 빠진다 / 아티스트 없는 트랙은 `시각 곡명`이다 / 내보낼 트랙이 없으면 빈 문자열 | R1 | unit |
| AC-5 | Given 쉼표·따옴표가 든 곡명과 후보 트랙, Then CSV는 BOM + 머리글 + CRLF, 따옴표 처리, 후보 포함이다 | R1 | unit |
| AC-6 | Given 제목 `a/b:c` / null / 150자, Then 파일 이름은 `a_b_c-tracklist.txt` / `tracklist.txt` / 100자로 자른 이름이다 | R1 | unit |
| AC-7 | Given 트랙, Then 미리보기에 포맷 결과와 "유튜브 댓글에 붙여넣으면 시각이 재생 링크로 바뀌어요"가 보인다 | R2 | unit |
| AC-8 | When "전체 복사", Then 클립보드에 포맷 결과가 쓰이고 "클립보드에 복사했어요"가 보였다가 2초 뒤 사라진다 | R3 | unit |
| AC-9 | Given 클립보드 쓰기 실패, Then "복사하지 못했어요. 텍스트를 직접 선택해 복사해 주세요"가 보인다 | R3 | unit |
| AC-10 | When 헤더 "타임스탬프 복사", Then 같은 텍스트가 복사된다 | R4 | unit |
| AC-11 | When "TXT 받기" / "CSV 받기", Then 해당 내용·파일 이름으로 다운로드가 일어난다 | R5 | unit |
| AC-12 | Given 곡명 있는 트랙 0개, Then "전체 복사"·헤더 "타임스탬프 복사"·"TXT 받기"가 비활성이고 "곡명이 있는 트랙을 추가하면 여기에 댓글 형식으로 보여요"가 보인다. 후보 트랙만 있으면 "CSV 받기"는 활성, 트랙이 0개면 비활성이다 | R6 | unit |
| AC-13 | Given 로그인 상태, When 파일 제출 → 처리 완료 → 트랙 추가 → "전체 복사", Then 클립보드 텍스트에 그 트랙 줄이 있다 | R3 | e2e |
| AC-14 | Given 결과 헤더(길이·총 N곡·총 가창시간·분석 완료가 모두 있음), Then 메타 줄의 어느 요소에도 `font-mono` 클래스가 없고 메타 줄은 `tabular-nums`다 | R7 | unit |
| AC-15 | Then 트랙 행의 시작 시각과 댓글 미리보기 `<pre>`에는 `font-mono`가 그대로 있다 | R7 | unit |
| AC-16 | Given 서버 422 `detail` = `"endTime must be greater than startTime"` / `"startTime must be less than the video duration"` / `"endTime must not exceed the video duration"`, Then 메시지는 각각 "끝 시각은 시작 시각보다 늦어야 해요" / "시작 시각이 영상 길이를 넘어요" / "끝 시각이 영상 길이를 넘어요". 그 밖의 문자열 `detail`과 배열 `detail`은 "입력값을 확인해 주세요". 서버 문자열은 어떤 경우에도 그대로 나오지 않는다 | R8 | unit |
| AC-17 | Given 서버 422(추가 폼·편집 행 모두), Then 화면에 AC-16의 한국어 문구가 보이고 서버의 영어 문자열은 보이지 않는다 | R8 | unit |
| AC-18 | Given 로그인 상태에서 처리 끝난 3초 파일의 작업, When 트랙 시작 시각을 영상 길이를 넘는 값으로 수정해 저장, Then 실제 서버의 422가 "시작 시각이 영상 길이를 넘어요"로 보인다 | R8 | e2e |

## 계약
[contract.md](contract.md). 도메인: [export.md](../../docs/contracts/domains/export.md).

## 데이터 변경
없음.

## 범위 밖
- 포맷 선택기, 챕터 줄, 트랙 메모, 서명 줄, 공유 링크 (Post-MVP/제외, W-55·W-63·W-75~W-77)

## 미결 사항
없음.

## 검증 기록

- 날짜: 2026-10-11. 커밋 범위 `4d2e55f..HEAD` (시작 커밋 `4d2e55f`; 구현 T1~T15 15개 + 문서 갱신 커밋: 요청 추가 `e80c214`·`ae7d166`, 계약 보강 `efb75d8`·`32ec17b`·`7816977`).
- 백엔드는 코드를 고치지 않았다(영어 `detail`은 012 계약). 파이프라인은 전부 돌렸다: `ruff check`·`ruff format --check`·`mypy` 통과, unit `145 passed`, integration `109 passed`,
  전체 게이트 `254 passed, 4 deselected`(라인·브랜치 TOTAL 1021 stmts / 148 branches, Miss 0, 파일 전부 100%), e2e(`pytest -m e2e`) `4 passed`.
- 프론트엔드: `pnpm lint`·`pnpm typecheck` 통과, Vitest `25 files, 153 passed`, Statements 444/444, Branches 391/391, Functions 133/133, Lines 386/386
  (새·바뀐 파일: `lib/export.ts` 16/16 br, `lib/clipboard.ts` 4/4 st, `lib/tracks.ts` 34/34 br, `components/copy-button.tsx` 8/8 br, `comment-preview.tsx` 2/2 br,
  `export-buttons.tsx` 12/12 st, `result-header.tsx` 10/10 br, `result-area.tsx` 3/3 st, `job-view.tsx` 75/75 br — 전부 100%), `pnpm build` 통과, Playwright `16 passed`.

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1 | lib/export.test.ts::formatComment › formats tracks as YouTube comment lines | PASSED |
| AC-2, AC-3 | export.test.ts::formatComment › uses MM:SS under an hour, › falls back to the latest start time | PASSED |
| AC-4 | export.test.ts::formatComment › skips untitled tracks and handles missing artists | PASSED |
| AC-5 | export.test.ts::toCsv › builds an Excel-friendly CSV | PASSED |
| AC-6 | export.test.ts::exportFileName › builds safe export file names | PASSED |
| AC-7 | comment-preview.test.tsx::previews the comment text, job-view.test.tsx::shows the comment preview of the tracks | PASSED |
| AC-8 | comment-preview.test.tsx::copying › copies and confirms, lib/clipboard.test.ts::writes text to the clipboard | PASSED |
| AC-9 | comment-preview.test.tsx::copying › explains a failed copy, clipboard.test.ts::reports failure when writing is refused or unsupported | PASSED |
| AC-10 | result-header.test.tsx::copies timestamps from the header, job-view.test.tsx::copies the tracklist from the header | PASSED |
| AC-11 | export-buttons.test.tsx::downloads the comment as TXT, ::downloads the tracks as CSV | PASSED |
| AC-12 | comment-preview.test.tsx::shows a hint and disables copy with nothing to export, result-header.test.tsx::disables the header copy with nothing to export, export-buttons.test.tsx::disables export with nothing to export | PASSED |
| AC-13 | e2e/manual-tracklist.spec.ts::copies a manually added track as a YouTube comment line | PASSED |
| AC-14 | result-header.test.tsx::uses the body font for the meta line | PASSED |
| AC-15 | comment-preview.test.tsx::previews the comment text (`<pre>`의 `font-mono`), track-list.test.tsx::keeps the monospace font on start times | PASSED |
| AC-16 | tracks.test.ts::shows Korean messages for the known validation errors, ::never passes an unknown server string through, ::reports validation and other failures | PASSED |
| AC-17 | track-form.test.tsx::shows server errors, track-list.test.tsx::shows server errors while editing | PASSED |
| AC-18 | e2e/track-editor.spec.ts::edits and deletes a track (실서버 422가 "시작 시각이 영상 길이를 넘어요"로 보임) | PASSED |

- 계약 대조: `lib/export.ts`·`lib/clipboard.ts`의 시그니처, `CopyButton`·`CommentPreview`·`ExportButtons`·`ResultArea`·`ResultHeader`·`JobView`의 문구·props·비활성 규칙이 contract.md와 같다.
  시각 표기는 `lib/timecode.ts`의 `formatTimestamp`·`useHoursFor`를 그대로 쓴다(함수 이름이 훅처럼 보여 `react-hooks/rules-of-hooks`가 걸려 `export.ts`에서만 `hoursFor`로 별칭을 쓴다).
  422 변환은 `lib/tracks.ts`의 한 곳(`Map` 조회)이다. CONTRIBUTING.md 3.1: diff에 `any`·`@ts-ignore`·단언 `as`·hex 색 없음.
- 화면 확인: 임시 SQLite DB(`scratchpad/014/shot.db`: 완료 작업 + 트랙 4개, 후보 트랙만 있는 작업, 트랙 없는 작업)에 실제 백엔드(테스트용 비밀키, 그 프로세스 환경에서만)와 프로덕션 빌드 프런트를 띄워 Playwright(Chromium)로 확인했다.
  - `export-light.png`·`export-dark.png`: 헤더 메타 줄이 본문 폰트(Plus Jakarta Sans, 계산된 font-family로 확인)이고 미리보기·행 시각은 JetBrains Mono, 힌트·"전체 복사"·"TXT 받기"·"CSV 받기"가 보인다.
  - `export-copied.png`: "클립보드에 복사했어요" 표시(2.3초 뒤 사라짐 확인). 헤더 "타임스탬프 복사"도 같은 문구. 클립보드 내용은 미리보기 텍스트와 같다.
  - `export-empty.png`: 트랙 0개 — "타임스탬프 복사"·"전체 복사"·TXT·CSV 비활성, 안내 문구. 후보 트랙만 있는 작업은 CSV만 활성.
  - `track-error-korean.png`: 끝 시각 없는 트랙의 시작 시각을 영상 길이보다 크게 저장 → "시작 시각이 영상 길이를 넘어요"(영어 없음). 끝이 시작보다 이르면 "끝 시각은 시작 시각보다 늦어야 해요".
  - `export-375.png`: 375px, scrollWidth 375 = clientWidth 375(복사 알림 표시 후에도).
  - 실제 브라우저로 TXT·CSV를 받아 이름(`<제목의 /를 _로 바꾼 이름>-tracklist.txt|csv`)·내용·CSV의 BOM(`efbbbf`)·CRLF를 확인했다. 콘솔 에러 없음(422를 일부러 일으킨 구간의 브라우저 네트워크 로그 2건 제외).
  - 확인 못 함: 세 번째 서버 문구("endTime must not exceed the video duration")의 실서버 재현(단위 테스트로만 확인), Firefox·Safari의 다운로드·클립보드 동작(Chromium만 설치돼 있음), 실제 스크린 리더 낭독.
