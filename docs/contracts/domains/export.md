# 도메인 계약 — EXP 내보내기

**책임**: 트랙 목록을 사용자가 다른 곳에 붙여넣거나 저장할 형태로 바꾼다. 입력만 보고 결과를 만드는
**순수 함수**만 가진다 — 저장소·네트워크를 모른다.
**상태**: 014에서 구현, 026에서 메모·027에서 챕터 반영 (프론트엔드 `frontend/src/lib/`).

## 입력

```ts
type ExportTrack = {
  kind: "song" | "chapter"; // 027
  startTime: number;        // 초
  endTime: number | null;   // 초
  title: string | null;
  artist: string | null;
  note: string | null;      // 026, 댓글 포맷에만 반영
  confidence: number | null;
};
type ExportInput = {
  tracks: ExportTrack[];          // 순서 보장 없음 — 함수가 정렬한다
  durationSeconds: number | null; // 영상 길이 (모르면 null)
  sourceTitle: string | null;     // 파일 이름에 사용
};
```

## 함수

```ts
// frontend/src/lib/timecode.ts (013에서 만들고 트랙 편집 화면과 함께 쓴다)
formatTimestamp(seconds: number, useHours: boolean): string
hoursFor(durationSeconds: number | null, startTimes: number[]): boolean   // 2026-10-11 025에서 갱신: 옛 이름 useHoursFor (훅이 아니라 순수 함수)

// frontend/src/lib/export.ts (014)
formatComment(input: ExportInput, format: CommentFormat = "standard"): string  // 유튜브 댓글 포맷 (TXT도 같은 내용), 080에서 형식 추가
toCsv(input: ExportInput): string
exportFileName(sourceTitle: string | null, ext: "txt" | "csv"): string
```

## 규칙

### 시각 표기
- 초 미만은 버린다 (`874.9` → `14:34`).
- `useHours`: 영상 길이가 3600초 이상이면 true. 길이를 모르면 **가장 늦은 시작 시각**이 3600초 이상일 때 true.
- `useHours = true` → `HH:MM:SS` (두 자리 0 채움, `00:14:32`), false → `MM:SS` (`14:32`).
- 한 결과물 안에서는 모든 줄이 같은 형식이다.

### 유튜브 댓글 포맷
- chapter 한 줄 = `시각 🎙️ 제목` (027). 메모 규칙도 동일하다.
- song 한 줄 = `시각 아티스트 - 곡명`. 아티스트가 없으면 `시각 곡명`.
- 메모(`note`)가 있으면(026) 그 뒤에 ` (메모)`를 덧붙인다 — `시각 아티스트 - 곡명 (메모)` / `시각 곡명 (메모)`.
- `title`이 null인 트랙(후보)은 뺀다. 단 141: `includeSuggestions`를 켜면 1위 추천의 점수가 숫자이고 `lowConfidence`가 아닌 후보는 그 추천의 가수·제목으로 확정 song과 같은 규칙의 줄이 된다(결과 화면은 기본 켜짐, 공유 화면·CSV는 해당 없음).
- 시작 시각 오름차순, 같으면 원래 순서.
- 줄바꿈 `\n`, 마지막 줄 뒤에 줄바꿈 없음. 머리말·꼬리말·홍보 문구를 붙이지 않는다.
- 내보낼 트랙이 없으면 빈 문자열.
- 형식(080, `CommentFormat`): 시각 부분과 song 본문만 다르고 나머지 규칙은 위와 같다.

  | format | 시각 부분 | song 본문(아티스트 있음 / 없음) | chapter 본문 |
  |---|---|---|---|
  | `standard`(기본) | `시각` | `아티스트 - 곡명` / `곡명` | `🎙️ 제목` |
  | `bracket` | `[시각]` | `아티스트 - 곡명` / `곡명` | `🎙️ 제목` |
  | `title-first` | `시각` | `곡명 / 아티스트` / `곡명` | `🎙️ 제목` |
  | `markdown` | `- **시각**` | `아티스트 - 곡명` / `곡명` | `🎙️ 제목` |

예 (길이 4시간, 두 번째 트랙에 메모 있음):
```
00:14:32 윤하 - 사건의 지평선
00:28:10 NewJeans - Hype Boy (Acoustic ver.) (감동 레전드 구간 😭)
```

### CSV
- 열: `start,end,artist,title,confidence` (머리글 1줄). 메모(`note`, 026)는 CSV에 넣지 않는다(범위 밖).
- `start`/`end`는 시각 표기 규칙의 문자열, `end`가 없으면 빈 칸. `confidence`는 소수 그대로, 없으면 빈 칸.
- 후보 트랙(`title = null`)도 **포함**한다 — 스프레드시트에서 채워 넣을 수 있게.
- RFC 4180 따옴표 규칙: 쉼표·따옴표·줄바꿈이 있는 값은 `"`로 감싸고 `"`는 `""`로.
- 줄바꿈 `\r\n`. 엑셀에서 한글이 깨지지 않도록 맨 앞에 UTF-8 BOM(`﻿`).
- 시작 시각 오름차순(같으면 원래 순서), 마지막 줄 뒤에는 줄바꿈을 붙이지 않는다 (댓글 포맷과 같다). 시각 표기 형식은 후보 트랙까지 포함한 모든 트랙의 시작 시각으로 정한다.

### 파일 이름
- `<sourceTitle>-tracklist.<ext>`. 제목이 없으면 `tracklist.<ext>`.
- 파일 이름에 쓸 수 없는 문자(`/ \ : * ? " < > |`, 제어 문자)는 `_`로 바꾸고, 100자에서 자른다.
  자르는 것은 제목 부분이다 — `-tracklist.<ext>`는 항상 남는다. 글자 수는 유니코드 글자(코드 포인트) 기준이다.

## 외부 계약

[014](../../../specs/014-comment-export/contract.md) — 미리보기·복사·다운로드 화면.
[026](../../../specs/026-track-note/contract.md) — 댓글 줄에 트랙 메모 반영.
[141](../../../specs/141-suggested-comment/contract.md) — 확신 높은 1위 추천 곡을 댓글에 포함(체크박스, 기본 켜짐).
[027](../../../specs/027-chapter-track/contract.md) — 비노래 챕터 줄. CSV는 기존 열로 모든 행 포함.

## 범위 밖

포맷 선택기(`00:00 제목 / 가수`, Markdown 링크), 서명 줄 — Post-MVP 또는 제외
([wireframe-analysis.md](../../wireframe-analysis.md) W-63·W-75·W-77). 트랙 메모(W-76)는 026에서 구현됐다
(댓글 포맷만 — CSV는 범위 밖, 위 참고).
