---
id: "082"
title: 감지 구간 고도화 (실제 음량 파형·트랙 마커·확대/축소·막대 디자인)
status: Done
milestone: Post-MVP
domains: [ING, UI, SEG]
prd: [FR-14, FR-20, FR-26, NFR-08, NFR-10]
depends_on: ["081"]
---

# 082 감지 구간 고도화

## 배경
079의 감지 구간 카드는 라벨별 색 칸 막대 하나라 시안 `~/Downloads/tracksync_UI/_1`의 "전체 4시간 오디오 파형 & 감지 구간"보다 빈약하다는 사용자 의견(2026-12-05).
사용자 결정([UI-ROADMAP-2026-12](../UI-ROADMAP-2026-12.md) 082): **실제 음량 파형**, **트랙 마커 + 확대/축소**, **막대 디자인 다듬기**. 확장 통계 카드는 넣지 않는다.

코드에서 확인한 사실:
- 파형을 그릴 오디오가 없다: `ingest/pipeline.py` `finalize_source`가 끝 상태를 저장한 뒤 `remove_source_dir`로 오디오를 지운다(004).
  그러나 `finalize_source` 시점엔 청크 wav(모노 22050Hz, 600초 + 겹침 15초, `ingest/ffmpeg.py` `extract_and_chunk`)가 아직 있다 → **지우기 전에 1초 단위 음량을 계산해 저장**하면 실제 파형을 그릴 수 있다.
  `ingest`는 `numpy`를 import할 수 없으므로(아키텍처 가드, 017) **이미 쓰는 ffmpeg의 `astats` 필터**로 1초 RMS를 잰다. 4시간 = 약 15,000개 정수(JSON 수십 KB).
- 앞으로 처리하는 작업부터 생긴다. 이미 끝난 작업은 음량이 없다(`loudness: null`) → 079 칸 막대(디자인만 다듬음)를 그대로 보인다.
- 파이프라인 테스트(`tests/test_upload_pipeline.py` 등)는 존재하지 않는 청크 경로로 `finalize_source`를 부른다 → 청크 파일이 하나라도 없으면 음량을 저장하지 않고 넘어간다(작업 실패로 만들지 않는다).
- `GET /timeline`의 응답을 정확히 비교하는 테스트가 있다(`tests/test_timeline.py:178`) → 새 필드 추가 시 함께 고친다.

## 사용자 스토리
- 스트리머로서 방송의 실제 소리 크기 흐름 위에 노래·토크 구간이 어디인지 보고 싶다.
- 스트리머로서 곡이 시작된 자리를 막대에서 바로 누르고, 확대해서 구간 경계를 자세히 보고 싶다.

## 요구사항
- R1. **음량 계산.** 청크 wav를 ffmpeg `astats`로 1초마다 RMS dBFS를 재서 `round(clamp((dBFS + 60) / 60, 0, 1) × 100)`(0~100 정수)를 만든다. 청크의 겹침 구간은 다음 청크 쪽 값을 쓴다(각 청크는 다음 청크 시작 전까지만). (FR-26, NFR-10)
- R2. **음량 저장.** `finalize_source`가 오디오를 지우기 전에 작업의 음량 목록을 새 테이블 `source_loudness`에 저장한다(같은 커밋, 다시 처리되면 덮어씀). 청크 파일이 하나라도 없거나 읽기에 실패하면 저장하지 않고 진행한다. (FR-26)
- R3. **응답.** `GET /timeline/{id}`가 `loudness: int[] | null`(1초당 하나, 없으면 null)을 준다. (FR-26)
- R4. **파형.** 음량이 있으면 감지 구간 카드가 막대 대신 **가운데 기준 위아래 대칭 파형**(SVG 막대)을 그리고, 각 막대는 그 시각의 구간 라벨 색(구간 밖은 중립색)이다. 화면 폭에 맞게 묶어(`downsampleMax`) 최대 240개 막대. (FR-14, FR-26)
- R5. **확대/축소.** "확대"·"축소" 버튼으로 1×·2×·4×·8× 배율, 배율이 1×보다 크면 "보기 위치" 슬라이더로 보이는 구간을 옮긴다. 눈금·클릭 이동·파형·마커·현재 위치가 보이는 구간 기준으로 바뀐다. (FR-20)
- R6. **트랙 마커.** 곡명 있는 트랙의 시작 시각마다 막대 위에 마커(버튼)를 두고, 누르면 그 시각으로 이동한다(플레이어가 있을 때). 마커 이름 "{곡명} {시각}". (FR-20)
- R7. **말풍선.** 마우스를 막대 위에 올리면 그 위치의 시각과 라벨("01:23:45 · 완곡 가창", 구간 밖은 "분류 안 됨")을 보인다. (FR-14)
- R8. **막대 디자인.** 음량이 없을 때의 칸 막대: 높이 `h-14`, 칸 사이 1px 간격(칸 오른쪽 `border-r` 바탕색), 칸 진하기 = 구간 점수(`0.45 + 0.55 × confidence`, 점수 없으면 1). (FR-14)
- R9. **회귀.** 079 동작(범례·비율·클릭 이동·업로드는 보기만)과 기존 이름은 그대로다. (NFR-08)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given ffmpeg 출력이 초마다 RMS `-inf`·`-inf`·`-9.03`·`-9.03`, When `loudness_per_second(path, 0, 4)`, Then `[0, 0, 85, 85]`; `offset 2`·`count 3`이면 `[85, 85, 0]`; ffmpeg 실패면 `RuntimeError` | R1 | unit |
| AC-2 | Given 청크 두 개(0~615초·600~1215초 파일)의 음량, When `stitch_loudness`, Then 길이 = 원본 길이(1215)이고 600~614초는 둘째 청크 값이다 | R1 | unit |
| AC-3 | Given 실제 wav 청크가 있는 작업, When `finalize_source`, Then `source_loudness` 행이 생기고 값 개수 = 영상 길이(초, 올림)이며, 청크 파일이 없는 작업은 행 없이 끝 상태가 된다 | R2 | integration |
| AC-4 | Given 음량이 저장된 작업과 없는 작업, When `GET /timeline/{id}`, Then 각각 `loudness`가 정수 배열 / `null` | R3 | integration |
| AC-5 | Given `downsampleMax([1,5,2,8,3,3], 3)` → `[5,8,3]`, 막대 수보다 값이 적으면 그대로; `labelAt(segments, t)`는 t를 포함하는 구간 라벨 또는 null | R4 | unit |
| AC-6 | Given 음량 1200개·구간, Then 카드에 `svg` 파형(이름 "음량 파형")과 막대 240개가 있고, 0~600초 막대는 완곡 가창 채움 클래스, 구간 밖은 중립 클래스다; 음량 null이면 079 칸 막대가 보인다 | R4, R9 | unit |
| AC-7 | Given 길이 1200, When "확대"를 두 번, Then 배율 4×이고 눈금 끝이 "05:00"; "보기 위치" 슬라이더를 끝으로 옮기면 첫 눈금 "15:00"; "축소" 두 번이면 1×이고 슬라이더가 없다 | R5 | unit |
| AC-8 | Given 4× 배율·보기 시작 600초·막대 폭 400px, When x=200 클릭, Then `onSeek(750)` | R5 | unit |
| AC-9 | Given 곡명 있는 트랙 2개·후보 1개, Then 마커 버튼 2개("사건의 지평선 00:14:32" 등)가 시작 위치에 있고, 누르면 `onSeek(시작 시각)`; 보이는 구간 밖 트랙은 마커가 없다 | R6 | unit |
| AC-10 | Given 막대 위 마우스 이동(x=100/400, 길이 1200, 0~600 가창), Then 말풍선 "05:00 · 완곡 가창"; 구간 밖이면 "· 분류 안 됨"; 마우스가 나가면 사라진다 | R7 | unit |
| AC-11 | Given 음량 없음, Then 칸 막대가 `h-14`, 각 칸에 `border-r`, 점수 0.5인 칸 `opacity` 0.725, 점수 없는 칸 1 | R8 | unit |
| AC-12 | Given 실제 프런트·백엔드와 업로드로 끝난 작업(무음 3초 → 음량 `[0,0,0]` 저장), When `/timeline` 응답에 유튜브 흉내·구간·음량을 넣고 열면, Then 파형 svg가 보이고, "확대" 뒤 눈금이 바뀌고, 마커를 누르면 플레이어 `seekTo`가 그 시각이다 | R3~R6 | e2e |
| AC-13 | Given 기존 pytest·Playwright 전체, Then 통과한다 | R9 | e2e |
| AC-14 | Given 갱신된 문서, Then PRD FR-26, ERD `source_loudness`, 계약 색인(`/timeline` 필드), DESIGN.md 11장, 내보내기·구간 도메인 계약이 이 스펙과 같다 | R1~R8 | 문서 (spec-verify에서 확인) |
| AC-15 | Given 결과 화면(음량 있음·없음)을 라이트·다크 × 1440·375px로 봄, Then 시안처럼 파형 위 구간 색·마커가 보이고 375px 가로 스크롤이 없다 | R4~R8 | 문서 (설계 대조 점검·spec-verify 스크린샷) |

## 계약
[contract.md](contract.md).

## 데이터 변경
새 테이블 `source_loudness` — [docs/erd.md](../../docs/erd.md)를 같은 커밋에서 고친다. 기존 테이블 변경 없음(새 테이블이라 기존 로컬 DB에도 `create_all`이 만든다).

## 범위 밖
- 이미 끝난 작업의 음량 다시 계산(오디오가 없다), 확장 통계 카드, 파형 위 곡명 글자, 터치 핀치 줌, 실시간 스트림의 파형(087에서).

## 미결 사항
없음. 결정: [UI-ROADMAP-2026-12](../UI-ROADMAP-2026-12.md) 082. Claude 기본값(로드맵 취지): 음량은 1초·0~100 정수, -60dBFS 이하 0, 최대 240막대, 배율 1·2·4·8.

## 검증 기록
- 날짜: 2026-12-05. 커밋 범위: `44ae850..HEAD` (Codex 구현 커밋 11개 `d0c95b5`~`222d866` + Claude 문서 커밋). 구현은 codex-relay, 검토·점검은 Claude.
  Codex STOPPED 2회 — T1: 계약이 `ingest`에서 `numpy`를 쓰게 해 아키텍처 가드(017)와 충돌 → ffmpeg `astats`로 재설계(`b5d27b1`); T7: 커서 표시 규칙이 079 테스트(0%·100% 자르기)와 충돌 → "자른 뒤 보이는 구간에서만"으로 보완(`16f3f10`).
- 백엔드: ruff·format(638 files)·mypy(79 files) 통과, unit `839 passed`, integration `215 passed`, 전체 `1048 passed, 8 deselected`,
  `TOTAL 3584 0 734 0 100%` (`Required test coverage of 100% reached. Total coverage: 100.00%`; `ingest/loudness.py 28 0 8 0 100%`, `ingest/pipeline.py 120 0 20 0 100%`), e2e `8 passed`.
- 프런트엔드(T11 뒤): lint·typecheck 통과, vitest `49 files, 328 passed`, 구문 858/858·분기 803/803·함수 258/258·라인 743/743(100%), build 통과, Playwright `37 passed`(기존 36 + segment-waveform 1).

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1·2 | tests/test_loudness.py 두 테스트 (ffmpeg 출력 흉내) | 통과 |
| AC-3 | tests/test_upload_pipeline.py test_finalize_saves_loudness_before_removing_audio, test_finalize_skips_loudness_when_chunk_audio_is_missing | 통과 |
| AC-4 | tests/test_timeline.py test_timeline_includes_loudness_when_saved | 통과 |
| AC-5 | segments.test.ts "checks, downsamples and labels" | 통과 |
| AC-6·11 | segment-timeline.test.tsx "draws a loudness waveform coloured by segment", "polishes the block bar without loudness"; job-view·result-area 전달 테스트 | 통과 |
| AC-7·8 | "zooms and pans the visible window", "seeks within the zoomed window" | 통과 |
| AC-9 | "marks titled tracks and seeks from a marker" | 통과 |
| AC-10 | "shows a time and label tooltip on hover" | 통과 |
| AC-12 | e2e/segment-waveform.spec.ts | 통과(확인 테스트, 가드: 마커 기대 301 → 1 failed) |
| AC-13 | pytest·Playwright 전체 | 통과 |
| AC-14 | PRD FR-26, ERD `source_loudness`, 계약 색인, 구간 도메인 계약, DESIGN.md | 일치(`6b9de62`, 음량 방식은 `b5d27b1`) |
| AC-15 | 스크린샷 대조 | 통과(T11 뒤) |

- 계약 대조: 음량은 ffmpeg `astats` 1초 RMS → 0~100(-60dBFS 이하 0), 겹침은 다음 청크 값, 청크 파일이 없으면 저장 생략. `ingest`에 `numpy` 없음(아키텍처 가드 통과). 응답 `loudness` null/배열.
  화면 트리·문구·아이콘 일치. diff에 `Any`·`any`·`# type: ignore`·`@ts-ignore`·hex 색 없음. `agent_scope --range` 전 구간 통과.
- 실제 ffmpeg 확인: 진폭 1/16 사인 3초 wav에 계약의 필터를 돌려 초마다 `RMS_level=-27.09`가 나옴(스펙 정의 때).
- 설계 대조 점검에서 고친 것: 확대/축소 아이콘이 24px로 큼, 트랙 마커가 검은 네모로 무거움(T11).
- 화면 확인: e2e DB 업로드 작업 + `/timeline` 가로채기(구간 10개, 15158초 음량을 구간별 기준값으로 지어 넣음, 트랙 5개) + 플레이어 흉내로 8장 + 1× 카드·4× 확대·말풍선 — 가로 넘침 0px, 콘솔 오류 0.
  음량 없는 업로드 화면은 다듬은 칸 막대(h-14·간격·점수 진하기). 임시 스크린샷 스크립트는 지웠다.
- 확인 못 함: 실제 방송 오디오로 계산한 음량의 모양(스크린샷 값은 지어낸 흉내), 실제 PANNs 구간, 터치 기기 말풍선, Safari·Firefox.
