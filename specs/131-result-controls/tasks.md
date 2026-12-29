# 131 태스크

검증은 frontend lint, typecheck, test 및 관련 Playwright 테스트로 한다.

### T1 결과 화면 탐색과 공유 조작 개선
- 담당: Codex
- 테스트: frontend/src/components/result-area.test.tsx, frontend/src/components/segment-timeline.test.tsx, frontend/src/components/copy-card.test.tsx, frontend/src/components/share-card.test.tsx, frontend/e2e/waveform-explorer.spec.ts, frontend/e2e/result-layout.spec.ts, frontend/e2e/share-link.spec.ts
- 수정 파일: frontend/src/components/result-area.tsx, frontend/src/components/segment-timeline.tsx, frontend/src/components/copy-card.tsx, frontend/src/components/share-card.tsx
- 커밋: feat(ui): page the waveform per wheel event and share results from export controls

### T2 좁은 결과 패널에서도 CSV 받기와 공유하기를 나란히 표시
- 담당: Codex
- 테스트: frontend/src/components/copy-card.test.tsx, frontend/src/components/share-card.test.tsx, frontend/e2e/waveform-explorer.spec.ts
- 수정 파일: frontend/src/components/copy-card.tsx, frontend/src/components/share-card.tsx
- 커밋: fix(ui): keep CSV and share controls on the same row
