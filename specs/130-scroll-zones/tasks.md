# 130 태스크

공통 검증은 frontend lint, typecheck, test와 Playwright다.

### T1 분석 결과에서 포인터 위치에 따라 스크롤과 파형 탐색 분리
- 담당: Codex
- 테스트: frontend/src/components/result-area.test.tsx, frontend/src/components/segment-timeline.test.tsx, frontend/src/components/loudness-bars.test.tsx, frontend/src/components/waveform-overview.test.tsx, frontend/e2e/waveform-explorer.spec.ts
- 수정 파일: frontend/src/components/result-area.tsx, frontend/src/components/segment-timeline.tsx, frontend/src/components/loudness-bars.tsx, frontend/src/components/waveform-tooltip.tsx, frontend/src/app/globals.css
- 커밋: fix(ui): isolate result scrolling and navigate waveform windows by wheel
