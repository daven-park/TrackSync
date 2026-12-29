# 133 태스크

검증은 frontend lint, typecheck, test와 관련 Playwright 시나리오다.

### T1 댓글 본문을 복사 버튼 위로 옮기고 후보 안내 축약
- 담당: Codex
- 테스트: frontend/src/components/comment-preview.test.tsx, frontend/src/components/candidate-summary.test.tsx, frontend/src/components/result-area.test.tsx, frontend/src/components/shared-view.test.tsx, frontend/e2e/result-layout.spec.ts, frontend/e2e/result-playback-toggle.spec.ts
- 수정 파일: frontend/src/components/comment-preview.tsx, frontend/src/components/copy-card.tsx, frontend/src/components/shared-view.tsx, frontend/src/components/result-area.tsx, frontend/src/components/candidate-summary.tsx
- 커밋: refactor(ui): show comment text above copy and keep only candidate counts

### T2 전체 파형 클릭과 드래그 위치에 선택 범위 정렬
- 담당: Codex
- 테스트: frontend/src/components/waveform-overview.test.tsx, frontend/src/components/segment-timeline.test.tsx, frontend/e2e/waveform-explorer.spec.ts
- 수정 파일: frontend/src/components/waveform-overview.tsx
- 커밋: fix(ui): centre the overview window on click and drag
