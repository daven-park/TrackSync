# 132 태스크

검증은 frontend lint, typecheck, test 및 관련 Playwright 시나리오다.

### T1 파형 포인터 정렬과 휠 전파 방지
- 담당: Codex
- 테스트: frontend/src/components/segment-timeline.test.tsx, frontend/src/components/waveform-overview.test.tsx, frontend/e2e/waveform-explorer.spec.ts
- 수정 파일: frontend/src/components/segment-timeline.tsx, frontend/src/components/waveform-overview.tsx, frontend/src/components/loudness-bars.tsx, frontend/src/app/globals.css
- 커밋: fix(ui): align overview focus and contain waveform wheel input
