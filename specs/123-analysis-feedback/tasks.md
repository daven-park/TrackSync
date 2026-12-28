# 123 태스크

공통 검증은 pnpm lint, pnpm typecheck, pnpm test 및 브라우저 확인이다.

### T1 분석 단계와 실제 완료율 표시
- 담당: Codex
- 테스트: frontend/src/components/job-progress.test.tsx
- 수정 파일: frontend/src/components/job-progress.tsx, frontend/src/app/globals.css
- 커밋: feat(ui): show active analysis stages and measured chunk progress

### T2 파형 위치에 맞는 곡 정보 표시
- 담당: Codex
- 테스트: frontend/src/components/segment-timeline.test.tsx, frontend/src/components/waveform-detail.test.tsx
- 수정 파일: frontend/src/components/segment-timeline.tsx, frontend/src/components/waveform-detail.tsx, frontend/src/components/waveform-overview.tsx, frontend/src/components/waveform-tooltip.tsx
- 커밋: feat(ui): show track details under the waveform pointer

### T3 브라우저에서 진행 애니메이션과 파형 곡 정보 확인
- 담당: Codex
- 테스트: frontend/e2e/analysis-feedback.spec.ts, frontend/e2e/job-progress.spec.ts
- 수정 파일: 없음
- 유형: 확인 테스트
- 커밋: test(e2e): verify progress motion and waveform song details
