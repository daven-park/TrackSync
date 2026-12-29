# 129 태스크

공통 검증은 frontend lint, typecheck, test, 관련 Playwright 시나리오다.

### T1 파형 간격과 호버 강조, 구간 이동
- 담당: Codex
- 테스트: frontend/src/lib/waveform.test.ts, frontend/src/components/waveform-overview.test.tsx, frontend/src/components/segment-timeline.test.tsx, frontend/src/components/loudness-bars.test.tsx
- 수정 파일: frontend/src/lib/waveform.ts, frontend/src/components/loudness-bars.tsx, frontend/src/components/waveform-detail.tsx, frontend/src/components/waveform-overview.tsx, frontend/src/components/segment-timeline.tsx, frontend/src/app/globals.css
- 커밋: feat(ui): space waveform bars and navigate overlapping time windows

### T2 앨범 이미지와 대체 아이콘
- 담당: Codex
- 테스트: frontend/src/components/waveform-tooltip.test.tsx
- 수정 파일: frontend/src/components/waveform-tooltip.tsx, frontend/src/lib/album-art.json, scripts/refresh_album_art.py
- 커밋: feat(ui): show circular album artwork in waveform previews

### T3 트랙 목록 스크롤 분리
- 담당: Codex
- 테스트: frontend/src/components/track-list.test.tsx
- 수정 파일: frontend/src/components/track-list.tsx
- 커밋: feat(ui): contain scrolling within the track list

### T4 브라우저 탐색 회귀 검증
- 담당: Codex
- 테스트: frontend/e2e/waveform-explorer.spec.ts
- 수정 파일: 없음
- 유형: 확인 테스트
- 커밋: test(e2e): verify waveform focus and independent track scrolling

### T5 정상 연결 안내를 상단바와 홈에서 제거
- 담당: Codex
- 테스트: frontend/src/components/topbar.test.tsx, frontend/src/components/home-header.test.tsx, frontend/e2e/home-extras.spec.ts
- 수정 파일: frontend/src/components/topbar.tsx, frontend/src/components/home-header.tsx
- 커밋: feat(ui): hide routine server connection badges
