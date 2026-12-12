---
id: "071"
title: 로컬 곡 추천 및 직접 확정
status: Done
milestone: M4
domains: [REC, ING, TRK, UI]
prd: [FR-11, FR-15, FR-16, NFR-10]
depends_on: ["013", "016", "020", "070"]
---

로컬 실험 분석 결과에서 곡을 직접 확정할 수 있게 한다. 020은 1위 곡을 문턱으로 자동 채우고 기존 검수 도구는 별도 자료를 다룬다. 이번에는 새 실험 작업의 결과 화면을 사용한다.

- R1 (FR-15, NFR-10). 로컬 추천 모드에서는 기존 CLEWS 번들로 구간별 상위 3곡까지 저장한다. 타이틀은 사용자가 확정할 때까지 비워 둔다.
- R2 (FR-11, FR-16). 소유자가 저장된 후보를 명시적으로 확정하면 트랙과 정정 이력을 함께 기록한다.
- R3 (FR-11, NFR-10). 결과 화면에서 저장된 곡명·아티스트를 보고 하나를 선택해 확정한다. 빈 후보는 기존 직접 수정 동작으로 처리한다.

| ID | Given / When / Then | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | 새 추천이 있는 트랙을 조회·삭제·재생성하면 저장 순서가 보존되고, 제거된 트랙이나 오디오 범위를 바꾼 트랙의 이전 추천은 지워진다. | R1 | unit |
| AC-2 | 로컬 review 모드에서 새 노래 후보가 생기면 기존 20초 입력의 곡별 순위를 최대 3개 남기며, 자동 채움 모드는 기존 동작을 수행한다. | R1 | unit, 실측 GPU |
| AC-3 | 인증된 소유자가 유효한 추천을 확정하면 트랙과 정정 기록이 저장되고 재요청·낡은 후보는 기존 확정을 덮지 않는다. 미인증 401, 타 작업/트랙 404, 잘못된 입력 422를 반환한다. | R2 | unit, integration |
| AC-4 | 결과 화면에서 후보를 선택하면 확정 버튼이 활성화된다. 저장 중 중복을 막고, 성공 시 제목을 갱신하며, 실패 후 다시 시도할 수 있다. 새로고침 후 확정이 남는다. | R3 | frontend unit, browser e2e |

`track_song_suggestions` 테이블을 추가한다. 기존 테이블의 컬럼과 연구용 검수 원문은 유지한다. 운영 배포, 외부 검색, 예전 작업 재추론 및 새 정확도 평가를 후속 범위로 둔다.

미결 사항: 없음.

## 검증 기록

2026-11-27, edd988b..7a647fa. 백엔드 ruff·format·mypy 통과. 단위 824개, 통합 174개, 전체 998개 통과, 라인·브랜치 100%. E2E는 7개 통과, 기본 PANNs 체크포인트 경로가 없는 환경에서 1개 건너뜀. 별도 스모크는 명시적으로 지정한 실제 PANNs 체크포인트로 완료했다. 프론트엔드 lint·typecheck·build 통과, Vitest 229개 통과, 네 커버리지 항목 100%, Playwright 29 passed (1.6m).

| AC | 실행 증거 | 결과 |
|---|---|---|
| AC-1 | test_suggestions_follow_track_lifetime, test_timing_change_invalidates_old_suggestions | 순위·작업별 조회·삭제·재생성·시각 수정에 따른 무효화 통과 |
| AC-2 | test_finalize_saves_unconfirmed_suggestions, test_frozen_recommender, 071-local-smoke.log | 실제 GTX 1080에서 3곡 저장·확정, 합성 PANNs 업로드 처리와 오디오 정리, 기존 자동 채움 판정 재현 |
| AC-3 | test_owner_confirms_once, test_rejects_invalid_access, test_timing_change_invalidates_old_suggestions | 소유권·형식·만료·중복 확정·트랙과 정정 기록 검증 |
| AC-4 | track-list 단위, song-suggestions.spec.ts | 선택·저장 실패·재시도·새로고침·라이트·다크 375px 확인. 브라우저 콘솔 오류 0 |

브라우저 화면 검증에는 시드한 추천을 사용했고, GPU 검증에는 합성 오디오를 사용했다. 새 방송의 곡 정확도 평가는 후속 범위다.
