# 091 인계 — C 설계 단계 보고 (2026-12-22)

- 워크트리 `C:/Users/user/orca/workspaces/TrackSync/waveform-visualization`, 브랜치 `feature/waveform-visualization`, 기준 HEAD `9d066fbbc4e8d1fcd07220c77a544a9f455d6b22`(시작 시 작업 트리 깨끗함). 문서 커밋 `78a7beb`와 이 파일의 커밋이 있다.
- 산출물: [spec.md](spec.md) (Draft, R1~R13, AC-1~20) · [contract.md](contract.md) · [tasks.md](tasks.md) (T1~T16) · [RESEARCH.md](RESEARCH.md) (관측 줄번호, 집계 비교, 라이브러리 비교, 0.1초 비용).
- 이 단계에서 하지 않은 것: 제품 소스·테스트 변경, `specs/README.md`·`DESIGN.md` 갱신(총괄 조율 대상), 서버·Dev 접속, 실제 데이터 열람. 그래서 AC-20(분석 ID 1 재계산)은 아직 하지 않았다.

## 관측 (요약, 상세 RESEARCH.md 1절)
- `src/setlister/ingest/loudness.py:17-36` `loudness_per_second` — 1초 RMS dBFS → `round(clamp((dB+60)/60)×100)`, 0~100 정수, 0 = −60dBFS 이하.
- `frontend/src/lib/segments.ts:31-36` `downsampleMax`(최댓값), `:38-40` `labelAt`(첫 라벨 하나), `:44-57` `segmentShares`(분모 Σ구간).
- `frontend/src/components/segment-timeline.tsx:10-12` 배율 1·2·4·8, `:34` 240막대 고정, `:65-78` 클릭만 탐색, `:109-119` 마커.
- `frontend/src/components/video-player.tsx:49-53` PLAYING일 때만 500ms 폴링 → B 090이 `Playback`로 확장.

## 외부 출처 (2026-12-22)
wavesurfer.js v8 BSD-3 14.8kB gz, Peaks.js 4.0 LGPL-3.0 23.2kB gz + Konva·waveform-data. 둘 다 외부(YouTube) 플레이어 연결은 README에서 확인하지 못했다. 권장: 기존 SVG 유지(의존성·락파일 변경 없음, jsdom 100% 커버리지 유지).

## 미결 (spec.md "미결 사항")
Q1 기본 표시 방식(권장 RMS + 절대 척도), Q2 D 함수 일정, Q3 "미분류" 통일, Q4 playbackStatus prop(권장: 받지 않음), Q5 AC-20 데이터 사본 제공 주체·시점.

## Codex 첫 태스크 — T1
- AC-1·AC-2. 테스트 `frontend/src/lib/waveform.test.ts`: "aggregates seconds into bars by max, median, p95 and rms", "keeps missing seconds as null and never makes more bars than seconds".
- 수정 파일 `frontend/src/lib/waveform.ts`(새 파일). 기대값은 contract.md 1절 표(Python 검산값).
- VERIFY `pnpm --dir frontend lint && pnpm --dir frontend typecheck && pnpm --dir frontend test` (Node 22, 커버리지 100%).
- 공용 계약과 무관해 총괄의 구현 위임 지시 뒤 바로 인계할 수 있다. T2·T3도 같다.
