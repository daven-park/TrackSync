# 스펙 (SDD)

기능은 **스펙 단위**로 만든다. 스펙 하나 = 사용자에게 의미 있는 기능 하나 = 디렉터리 하나.

```
specs/NNN-이름/
  spec.md      무엇을, 왜 — 요구사항(R)과 수용 기준(AC). 상태는 frontmatter의 status
  contract.md  외부 약속 — API 요청/응답·에러, 화면 상태·동작, 내부 인터페이스
  tasks.md     어떻게 나눠 만드나 — 태스크(T) = 동작 1개 = 커밋 1개, AC↔T 연결표
```

상위 문서: [PRD](../docs/prd.md) (요구사항 FR) · [ERD](../docs/erd.md) (데이터) ·
[계약](../docs/contracts/README.md) (도메인·REST 공통 규칙) · [와이어프레임 분석](../docs/wireframe-analysis.md) ·
[DESIGN.md](../DESIGN.md) (설계 근거) · [CONTRIBUTING.md](../CONTRIBUTING.md) (TDD·테스트 규칙).

## 진행 흐름

`"<스펙 번호 또는 기능 설명> 진행해줘"`라고 요청하면 [sdd 스킬](../.claude/skills/sdd/SKILL.md)이 아래 4단계를 순서대로
자동으로 이어서 실행한다. 단계마다 산출물이 기준을 통과해야 다음 단계로 간다.

| 단계 | 스킬 | 산출물 | 끝나면 status |
|---|---|---|---|
| 1. 스펙 정의 | [spec-define](../.claude/skills/spec-define/SKILL.md) | spec.md, contract.md (+ PRD·ERD·계약 갱신) | Planned |
| 2. 태스크 정의 | [spec-tasks](../.claude/skills/spec-tasks/SKILL.md) | tasks.md | Planned |
| 3. 기능 구현 | [spec-implement](../.claude/skills/spec-implement/SKILL.md) | 태스크마다 RED→GREEN→커밋 | In Progress |
| 4. 테스트·검증 | [spec-verify](../.claude/skills/spec-verify/SKILL.md) | 전체 검증 + 수용 기준 대조 + 검증 기록 | Done |

이미 앞 단계를 통과한 스펙(예: status Planned)은 그 단계를 확인만 하고 넘어간다. 미결 사항이 생기거나 검증이
실패를 고치지 못하면 흐름은 멈추고 사용자에게 묻는다.

## 현황

| 스펙 | 제목 | 마일스톤 | 의존 | status |
|---|---|---|---|---|
| [000](000-foundation/spec.md) | 선행 기반 (Phase 0, 카탈로그, OAuth, 테스트 인프라) | 선행 | — | Done |
| [001](001-ingestion-core/spec.md) | 수집 코어 | M1 | 000 | Done |
| [002](002-job-completion/spec.md) | 작업 완료 처리 | M1 | 001 | Done |
| [003](003-restart-reprocessing/spec.md) | 재시작 재처리 | M1 | 002 | Done |
| [004](004-audio-cleanup/spec.md) | 처리 후 오디오 정리 | M1 | 002, 003 | Done |
| [005](005-video-metadata/spec.md) | 영상 메타데이터 + 링크 검증 + 파일명 안전 처리 | M1 | 002 | Done |
| [006](006-app-shell/spec.md) | 앱 셸 (토큰·폰트·사이드바·상단바) | M2 | — | Done |
| [007](007-e2e-auth/spec.md) | e2e 테스트용 로그인 세션 | M2 | — | Done |
| [008](008-login-page/spec.md) | 로그인 화면 | M2 | 006, 007 | Done |
| [009](009-upload/spec.md) | 업로드 & 분석 화면 | M2 | 005, 006, 007, 008 | Done |
| [010](010-job-history/spec.md) | 최근 작업 목록 | M2 | 005, 009 | Done |
| [011](011-job-progress/spec.md) | 결과 화면 — 진행 상태와 헤더 | M2 | 002, 005, 009 | Done |
| [012](012-track-api/spec.md) | 트랙 API | M2 | 005 | Done |
| [013](013-track-editor/spec.md) | 트랙 편집 화면 | M2 | 010, 011, 012 | Done |
| [014](014-comment-export/spec.md) | 유튜브 댓글 내보내기 | M2 | 013 | Done |
| [015](015-segment-pipeline/spec.md) | 구간 분류 파이프라인 (분류기 자리 + 저장·병합·후보) | M3 | 003, 004, 012, 013 | Done |
| [016](016-correction-log/spec.md) | 정정 기록 | M4 | 012, 015 | Done |
| [017](017-segment-classifier-spike/spec.md) | 노래/토크 구간 분류기 선택 스파이크 (PANNs vs 휴리스틱) | M3 | 015 | Done |
| [018](018-panns-classifier/spec.md) | PANNs 구간 분류기 (스텁 교체 + 임계값·후보 규칙 확정) | M3 | 015, 017 | Done |
| [019](019-reference-catalog/spec.md) | 레퍼런스 카탈로그 (K-pop 400곡 + iTunes 프리뷰 임베딩 인덱스) | M4 | 017 | Done |
| [020](020-local-recognition/spec.md) | 로컬 실험의 곡명 자동 채움 | M4 | 018, 070 | Done |
| [022](022-design-alignment/spec.md) | 설계 원칙 정렬 리팩터링 (상태 enum · 계층 · ML 의존성 분리 · 엄격한 타입) | 횡단 | 005 | Done |
| [023](023-jwt-secret-required/spec.md) | JWT 비밀키 필수화 | 횡단 | — | Done |
| [024](024-progress-accuracy/spec.md) | 진행 표시 정확도 (단계 체크는 끝난 단계만, 진행 바는 청크 진행) | M2 | 001, 010, 011 | Done |
| [025](025-cleanup-bundle/spec.md) | 정리 묶음 (소유권 확인 공유 · `hoursFor` 이름 · 업로드 단계 · 로그인 화면 셸) | M2 | 001, 006, 008, 011, 013, 014, 024 | Done |
| [026](026-track-note/spec.md) | 트랙 메모 (W-76) | Post-MVP | 012, 013, 014, 016 | Done |
| [027](027-chapter-track/spec.md) | 챕터 줄 (W-75) | Post-MVP | 012, 013, 014, 016, 026 | Done |
| [028](028-video-thumbnail-channel/spec.md) | 썸네일·채널명 (W-33·W-51) | Post-MVP | 005, 010, 011 | Done |
| [029](029-video-player-sync/spec.md) | 영상 플레이어 재생 동기화 (W-56·W-59·W-73 일부) | Post-MVP | 005, 011, 013 | Done |
| [030](030-studio-palette/spec.md) | 색 체계 재설계 (스튜디오 팔레트) | M2 | 006, 008 | Done |
| [031](031-local-google-login/spec.md) | 로컬 Google 로그인 완성 | M2 | 008 | Done |
| [032](032-catalog-corrections/spec.md) | 카탈로그 매칭 교정과 020 정답표 | M4 | 019 | Done |
| [033](033-embedding-bakeoff/spec.md) | 곡 인식 임베딩 모델 비교 스파이크 (Discogs-VINet · CQTNet · CLEWS vs chroma@0) + 아티스트 확장 커버 제외 | M4 | 019, 032 | Done |
| [034](034-experiment-provenance/spec.md) | 실험 입력 스냅샷과 서비스 검증 프로토콜 | M4 | 018, 019, 032, 033 | Done |
| [035](035-mlflow-observability/spec.md) | MLflow Dataset·Trace·코드 평가 연결 | M4 | 033, 034 | Done |
| [036](036-blind-label-review/spec.md) | 독립 청취 라벨 검수와 평가 입력 봉인 | M4 | 034, 035 | Done |
| [037](037-assisted-exception-review/spec.md) | 자동 초안과 예외 중심 간편 검수 | M4 | 033, 035, 036 | Done |
| [038](038-review-inline-player/spec.md) | 간편 검수 화면의 인라인 영상 재생 | M4 | 037 | Done |
| [039](039-review-song-search/spec.md) | 검수 중 온라인 곡 검색과 추가 | M4 | 037, 038 | Done |
| [040](040-review-youtube-source/spec.md) | 검수 검색 국가 대체와 YouTube 음원 출처 | M4 | 039 | Done |
| [041](041-music-only-review/spec.md) | YouTube Music 음원만 검수 검색 | M4 | 040 | Done |
| [042](042-review-catalog-diagnostics/spec.md) | 판정 기반 카탈로그 진단과 확장 인덱스 개발 비교 | M4 | 037, 041 | Done |
| [043](043-local-window-acceptance/spec.md) | 창별 수락과 연속 지지 구간 개발 검증 | M4 | 042 | Done |
| [044](044-blind-pilot-review/spec.md) | 새 방송의 짧은 블라인드 청취 준비 | M4 | 036, 043 | Done |
| [045](045-raw-blind-pilot/spec.md) | 봉인 판정 대조와 공식 raw 거리 블라인드 파일럿 | M4 | 043, 044 | Done |
| [046](046-catalog-positive-review/spec.md) | 고정 카탈로그 양성 후보의 점수 없는 청취 준비 | M4 | 044, 045 | Done |
| [047](047-sealed-positive-pilot/spec.md) | 봉인된 새 양성 후보의 고정 조건 독립 평가 | M4 | 045, 046 | Done |
| [048](048-review-metadata-search/spec.md) | 블라인드 검수의 표기 차이 검색과 명시적 곡 선택 | M4 | 044, 047 | Done |
| [049](049-confirmed-identity-diagnostic/spec.md) | 사용자 확인 곡 정체의 별도 사후 진단 | M4 | 047, 048 | Done |
| [050](050-retrieval-failure-audit/spec.md) | 저장 벡터 기반 검색 실패 원인과 검증 준비 진단 | M4 | 047, 049 | Done |
| [051](051-precision-validation-gate/spec.md) | 정밀도95%의 불확실성과 독립성 검증 게이트 | M4 | 049, 050 | Done |
| [052](052-fresh-calibration-review/spec.md) | 새 방송의 점수 없는 보정자료 검수 준비 | M4 | 048, 051 | Done |
| [053](053-frozen-catalog-aliases/spec.md) | 동결 제공자 표기로 검수 검색 누락 방지 | M4 | 048, 052 | Done |
| [054](054-sealed-calibration-comparison/spec.md) | 봉인된 새 보정자료의 고정 참조 비교 | M4 | 051, 052, 053 | Done |
| [055](055-calibration-stability-audit/spec.md) | 저장 보정점수의 방송 분리 안정성과 신뢰도 한계 진단 | M4 | 051, 054 | Done |
| [056](056-music-reference-window-pilot/spec.md) | 공식 Music 6곡의 고정 참조 구간 탐색 비교 | M4 | 054, 055 | Done |
| [057](057-fresh-locked-pilot-review/spec.md) | 고정 참조 조건의 새 performer 방송 검수 준비 | M4 | 051, 053, 056 | Done |
| [058](058-sealed-locked-pilot/spec.md) | 봉인된 새 방송의 잠금 정책 파일럿 평가 | M4 | 051, 057 | Done |
| [059](059-fresh-reference-audit/spec.md) | 새 방송 실패곡의 참조 감사와 고정 구간 보강 비교 | M4 | 058 | Done |
| [060](060-reference-policy-calibration/spec.md) | 새 참조의 개발 보정후보와 방송인별 안정성 분석 | M4 | 059 | Done |
| [061](061-provider-id-derived-calibration/spec.md) | 승인된 제공자 ID 규칙의 파생 보정과 검증 조건 고정 | M4 | 060 | Done |
| [062](062-fresh-accepted-sample-review/spec.md) | 고정 후보의 새 방송 수락 표본 검수 준비 | M4 | 061 | Done |
| [063](063-rejected-frame-diagnostic-review/spec.md) | 전체 거절 프레임의 최소 진단 검수 준비 | M4 | 062 | Done |
| [064](064-sealed-rejection-diagnostics/spec.md) | 봉인된 거절 사례의 카탈로그·음성 유형 진단 | M4 | 063 | Done |
| [065](065-official-coverage-source-plan/spec.md) | 목록 밖 3곡의 공식 Music·제공자 ID 참조 계획 | M4 | 064 | Done |
| [066](066-coverage-reference-comparison/spec.md) | 고정 Music 3곡 참조 추론과 카탈로그 범위 개발 비교 | M4 | 065 | Done |
| [067](067-official-source-recovery/spec.md) | 동일 제공자 ID 공식 Music 접근 복구와 개발 비교 | M4 | 066 | Done |
| [068](068-prescore-fresh-blind-review/spec.md) | 새 방송 2개의 점수 산출 전 8구간 블라인드 검수 준비 | M4 | 067 | Done |
| [069](069-sealed-fresh-pilot-evaluation/spec.md) | 봉인된 새 8구간의 고정 조건 평가와 브랜치 결론 | M4 | 068 | Done |
| [070](070-recognition-runtime-bundle/spec.md) | 로컬 곡 인식 실험 입력 번들 | M4 | 069 | Done |

| [071](071-local-song-review/spec.md) | 로컬 곡 추천 및 직접 확정 | M4 | 013, 016, 020, 070 | Done |

| [072](072-private-linux-demo/spec.md) | 단일 Linux 호스트 비공개 시연 배포 | Post-MVP | 003, 004, 018, 023, 031, 071 | Done |
| [073](073-linked-youtube-upload/spec.md) | YouTube 다시보기와 분석 파일 연결 | Post-MVP | 005, 009, 029, 072 | Done |
| [074](074-exclusive-submission-ui/spec.md) | 링크 제출과 파일 업로드 선택 | Post-MVP | 009, 073 | Done |
| [075](075-service-theme/spec.md) | 서비스 테마 (흰·검정 바탕 + 포인트 #B3B9F4, Pretendard, 컴포넌트 정돈) | Post-MVP | 030, 074 | Done |
| [076](076-home-redesign/spec.md) | 홈 화면 개편 (시안 _4 구조 + 분석 모델 카드) | Post-MVP | 075 | Done |
| [077](077-home-extras/spec.md) | 홈 보강 (실데이터 표시·내 기록 카드·서버 배지·전체 작업 기록·아이콘) | Post-MVP | 076 | Done |
| [078](078-result-layout/spec.md) | 결과 화면 2단 레이아웃 (시안 _1: 헤더·플레이어+재생 중·복사 카드·트랙 카드·미리보기·토스트) | Post-MVP | 077 | Done |
| [079](079-segment-timeline/spec.md) | 감지 구간 타임라인 (라벨별 구간 막대·범례·현재 위치·클릭 이동·비율) | Post-MVP | 078 | Done |
| [080](080-export-format-search/spec.md) | 댓글 형식 선택 + 트랙 검색 (기본·대괄호·곡명 먼저·Markdown, 곡명·아티스트 검색) | Post-MVP | 079 | Done |
| [081](081-share-link/spec.md) | 공유 링크 (링크 가진 누구나·취소할 때까지·트랙 목록과 복사만) | Post-MVP | 080 | Done |
| [082](082-segment-waveform/spec.md) | 감지 구간 고도화 (실제 음량 파형·트랙 마커·확대/축소·막대 디자인) | Post-MVP | 081 | Done |
| [083](083-app-shell-extras/spec.md) | 공통 셸 보강 (서버 상태·PRO·알림·프로필·메뉴 4개·이번 달 사용량) | Post-MVP | 082 | Done |
| [084](084-pricing-page/spec.md) | 요금제 & 멤버십 (가격·출시 예정·비교표·FAQ·문의 폼) | Post-MVP | 083 | Done |
| [085](085-email-auth/spec.md) | 이메일 가입·로그인 (인증·재설정 메일·계정 합치기·로그인 유지·약관 초안) | Post-MVP | 084 | Done |
| [086](086-recent-lives/spec.md) | 설정 + 최근 내 라이브 (채널 저장·최근 다시보기 5개·바로 분석) | Post-MVP | 085 | Done |
| [087](087-stream-monitor/spec.md) | 실시간 스트림 모니터 (YouTube 라이브 녹화·10분마다 감지 알림·끝나면 일반 작업) | Post-MVP | 086 | Done |
| [088](088-youtube-intake-hardening/spec.md) | YouTube 링크 접수 검증 | Post-MVP | 005, 073, 074 | Done |
| [089](089-mlflow-service-tracking/spec.md) | MLflow 서비스 분석 추적 (Dev 전용 서버·분석당 Run·지속 재전송·소급 등록) | Post-MVP | 015, 016, 018, 071, 072, 082 | Done (범위 T1, 나머지는 후속 연동) |
| [090](090-result-ux-improvement/spec.md) | 분석 결과 UX와 반응형 개선 (작업 목록 컨테이너 배치 · 트랙 재생/일시정지 토글 · 곡명 미확인 안내 · 가창 감지) | Post-MVP | 029, 077, 078, 079, 082 | Done |
| [091](091-waveform-visualization/spec.md) | 음량 파형 1단계 — 1초 음량 집계 계산 (최댓값·중앙값·RMS·P95·상대 정규화 비교) | Post-MVP | 082 | Done |
| [092](092-segmentation-evaluation/spec.md) | 가창 점수와 분류 시간 검증 | Post-MVP | 015, 018, 082 | Done |
| [093](093-song-recognition-integration/spec.md) | 서비스 곡명 추천 준비 (기본 OFF, 사용자 선택 Top-K 추천) | Post-MVP | 020, 070, 071 | Done |
| [094](094-mlflow-tracking-transport/spec.md) | MLflow 추적 전송 계층 (익명 분석 키·REST 클라이언트·오류 분류) | Post-MVP | 089 | Done |
| [095](095-song-recognition-runtime/spec.md) | 곡명 추천 격리 런타임 (기본 OFF, 권한 확인 시에만 CPU SUGGEST 초기화) | Post-MVP | 070, 071, 093 | Done |
| [096](096-segmentation-audit-report/spec.md) | 저장된 분석의 구간 집계 리포트 (읽기 전용) | Post-MVP | 092 | Done |
| [097](097-waveform-viewport/spec.md) | 음량 파형 2단계 — 개요·상세 보기 창과 탐색 (실제 폭·1초 원본·한 번 이동) | Post-MVP | 082, 091 | Done |
| [098](098-segment-overlap-display/spec.md) | 겹친 구간 표시 — 배타 색·분류 띠·겹친 라벨 말풍선·미분류·영상 길이 기준 비율 (C/D 화면 연동) | Post-MVP | 082, 090, 097, 103 | Done |
| [099](099-tracking-outbox-retry/spec.md) | MLflow 추적 로컬 지속 outbox (재시도·재시작 복구·단일 Run 보장) | Post-MVP | 089, 094 | Done |
| [100](100-recognition-process-isolation/spec.md) | 곡명 추천 CPU 추론의 선택적 자식 프로세스 격리 (기본 OFF, 강제 종료 가능한 상한) | Post-MVP | 093, 095 | Done |
| [101](101-tracking-lifecycle/spec.md) | MLflow 추적 수명주기 (outbox 경로·기록기·백그라운드 전송·앱 lifespan 연결) | Post-MVP | 089, 094, 099 | Done |
| [102](102-tracking-run-payload/spec.md) | MLflow 분석 Run 기록 내용 v1 (허용 목록·단위·측정 경계·분모·결측·한도) | Post-MVP | 089, 094, 099, 101 | Done |
| [103](103-segment-coverage-frontend/spec.md) | 구간 겹침·배타 시간 프런트 계산 (X2-BC 선행 — segmentCoverage·exclusiveLabelAt·labelsAt·percentOf) | Post-MVP | 082, 097 | Done |
| [104](104-tracking-run-artifacts/spec.md) | MLflow 분석 Run artifact 오프라인 생성 v1 (요약·설정 JSON·표·음량·그래프·리포트, 결정적·개인정보 차단) | Post-MVP | 089, 094, 099, 101, 102 | Done |
| [105](105-tracking-artifact-spool/spec.md) | MLflow artifact 사실 스풀 v1 (종료 기록과 같은 트랜잭션, 재시작·재시도 재생성, finalized 뒤 삭제) | Post-MVP | 089, 094, 099, 101, 102, 104 | Done |
| [106](106-tracking-artifact-upload/spec.md) | MLflow artifact 업로드 v1 (스풀 → 신뢰 프록시 PUT, 매니페스트 마지막, 필수 artifact 없으면 복구 가능한 멈춤) | Post-MVP | 089, 094, 099, 101, 102, 104, 105 | Done |
| [107](107-segment-legacy-helper-removal/spec.md) | 대체된 구간 헬퍼 삭제 (labelAt·SegmentShares·segmentShares) | Post-MVP | 098, 103 | Done |
| [108](108-tracking-segment-facts/spec.md) | 구간 집계 사실 어댑터 (092·096 → 102 SegmentFacts, 실패 청크·처리된 미분류 시간) | Post-MVP | 089, 092, 096, 102 | Done |
| [109](109-tracking-recognition-facts/spec.md) | 인식 사실 어댑터 (093·095 → 102 RecognitionFacts·RuntimeFacts) | Post-MVP | 089, 093, 095, 100, 102, 108 | Done |
| [110](110-tracking-analysis-snapshot/spec.md) | 저장된 분석 결과 스냅샷 (ORM → 102 AnalysisFacts·104 ArtifactFacts) | Post-MVP | 089, 094, 099, 101, 102, 104, 105, 106, 108, 109 | Done |
| [111](111-tracking-live-timing/spec.md) | 실시간 분석 계측 (단계 커밋 시각·청크 제출→결과·병합 전 구간·자원 차이·분류기 설정 → 102 AnalysisFacts) | Post-MVP | 089, 099, 101, 102, 104, 108, 109, 110 | Done |
| [112](112-tracking-analysis-hooks/spec.md) | 새 분석 훅 자리 (opt-in 측정기 생성·시작·진행·종료 콜백 인계, 기본 꺼짐 — 등록·기록 없음) | Post-MVP | 089, 099, 101, 102, 105, 106, 110, 111 | Done |
| [113](113-tracking-backfill-dry-run/spec.md) | 소급 등록 dry-run (읽기 전용 앱 DB → 재사용 가능한 Run·artifact 조립 → 개인정보 없는 JSON, 쓰기·네트워크 없음) | Post-MVP | 089, 094, 099, 101, 102, 104, 105, 106, 108, 109, 110, 111, 112 | Done |
| [114](114-tracking-outbox-inspect/spec.md) | 멈춘 outbox 행 읽기 전용 조회 CLI (이유·스풀 유무·크기, 쓰기·이동·네트워크 없음) | Post-MVP | 089, 099, 101, 105, 106, 113 | Done |
| [115](115-tracking-outbox-requeue/spec.md) | 멈춘 outbox 행 하나를 백업 뒤 다시 대기열로 (오프라인 requeue CLI, 삭제·finalize·네트워크 없음) | Post-MVP | 099, 101, 105, 106, 114 | Done |
| [116](116-tracking-live-activation/spec.md) | 새 분석 실시간 MLflow 기록 (112 F1·F2·F3 한 묶음 — 훅 구현·등록·artifact 스풀·업로더를 한 변경으로 켬, 기본 꺼짐) | Post-MVP | 089, 099, 101, 102, 104, 105, 106, 108, 109, 110, 111, 112, 113 | Done (106 C2 사용자 결정 뒤 T3, 로컬 런처 opt-in) |
| [117](117-tracking-dev-compose/spec.md) | Dev 전용 MLflow Compose 오버레이 (089 8절 — 고정 이미지·loopback·명시 Host/Origin, 백엔드 연결·활성화 없음) | Post-MVP | 089, 094, 101, 106 | Done (`environment`는 121이 대체) |
| [118](118-dev-release-compatibility/spec.md) | Dev 릴리스 e7ef372 호환 반영 (Dev 원본 17개 파일 — 16개 바이트 그대로, monitor.py는 큐·측정기 병합) | Post-MVP | 112, 116 | In Progress (백엔드 통과, 프런트 `pnpm test` 485/486 시간 초과로 Done 아님 — Dev에 한해 예외 배포 `6bc4da9`) |
| [119](119-tracking-backfill-register/spec.md) | 소급 등록 --register (113 조립 그대로 → 전용 소급 outbox → 099 검색 후 생성 + 106 업로드, 분석 하나) | Post-MVP | 089, 094, 099, 102, 104, 105, 106, 110, 113, 114, 115, 116 | Done (범위 한정, Dev 등록 1건은 [배포 문서](../deploy/README.md#dev-mlflow-실시간-기록-개발-서버-전용)) |
| [120](120-tracking-dev-activation/spec.md) | Dev 실시간 MLflow 기록 켜기 (116 런처 Dev 모드 + 활성화 오버레이 — 이미지 CMD 옵션 보존, 기본 꺼짐) | Post-MVP | 089, 101, 106, 116, 117 | Done (AC-4 서버 gcp·SMTP 병합 통과. 남은 G-Z6 확인은 spec 검증 기록) |
| [121](121-mlflow-job-execution-off/spec.md) | Dev MLflow 서버 작업 실행 끄기 (117 오버레이에 `MLFLOW_SERVER_ENABLE_JOB_EXECUTION=false` — 1 GiB 유지) | Post-MVP | 117, 120 | Done |
| [122](122-song-suggestion-service/spec.md) | 곡명 추천 로컬 서비스 연결 (앱 설정 opt-in → 095·100 런타임 → finalize Top 3 저장, 자동 채움 없음, 기본 OFF) | Post-MVP | 071, 093, 095, 100 | Done |
| [122](122-theme-toggle/spec.md) | 라이트·다크 테마 수동 전환 (상단바 토글 + 설정 화면) | Post-MVP | 075, 083 | Done |
| [123](123-dev-song-suggestions/spec.md) | Dev 곡명 추천 활성화 (CLEWS 추론 패키지화·의존성·추천 점수 저장·표시·분석 시점 기록·Dev 오버레이, 운영 OFF) | Post-MVP | 070, 093, 095, 100, 102, 109, 111, 116, 122 | In Progress (로컬 T1~T10 완료, Dev T11·T12는 승인 대기) |
| [123](123-analysis-feedback/spec.md) | 분석 진행 표시와 파형 곡 정보 | Post-MVP | 024, 029, 091 | Done |
| [124](124-yt-dlp-refresh/spec.md) | Dev YouTube 차단 대응 1단계 — yt-dlp 2026.12.12·yt-dlp-ejs 0.9.0 갱신 | Post-MVP | 123 | In Progress (T1 완료, Dev 확인은 125와 함께) |
| [125](125-youtube-pot-provider/spec.md) | Dev YouTube 차단 대응 2단계 — PO 토큰 제공기(bgutil) Dev 오버레이 | Post-MVP | 124 | In Progress (T1·T2 완료, T5 완료, Dev T4 남음) |
| [126](126-job-view-retry/spec.md) | 결과 화면 상태 요청 일시 실패 재시도 (연달아 3번일 때만 오류, 401·404 그대로) | Post-MVP | 011, 024 | In Progress (T1 완료, Dev T2 남음) |
| [127](127-channel-history-catalog/spec.md) | 채널 이력 비교 목록 — 지난 방송 셋리스트 자동 수집·확장 번들·069 대비 로컬 측정 (Dev 반영은 128) | Post-MVP | 069, 095, 123 | In Progress (T1~T8 완료·로컬 측정 1위 3→7곡, Dev 반영 128) |
| [128](128-dev-channel-bundle/spec.md) | Dev 확장 번들 반영 — clews-127 이름별 해시 고정·최신 번들 선택·"확신 낮음" 0.70·MLflow catalog 해시 | Post-MVP | 123, 127 | In Progress (Dev 배포 완료, 다음 분석에서 MLflow 확인) |
| [129](129-multi-window-suggestions/spec.md) | Dev 곡명 추천 정확도 — 트랙 앞 2분 20초 창 6개 최고값, "확신 낮음" 0.75, 검증된 비교 목록 clews-129(517곡) | Post-MVP | 128 | Done |
| [129](129-waveform-explorer/spec.md) | 파형 탐색과 트랙 목록 스크롤 | Post-MVP | 091, 123 | Done |
| [130](130-scroll-zones/spec.md) | 결과 화면 스크롤 분리와 파형 휠 탐색 | Post-MVP | 129 | Done |
| [131](131-result-controls/spec.md) | 결과 화면 휠 이동과 기기별 공유 | Post-MVP | 130 | Done |
| [132](132-waveform-pointer/spec.md) | 전체 파형 포인터와 휠 범위 | Post-MVP | 131 | Done |
| [133](133-inline-comment/spec.md) | 타임스탬프에 댓글 본문 통합 | Post-MVP | 132 | Done |
| [134](134-overview-range/spec.md) | 전체 파형 선택 범위 시각화 | Post-MVP | 133 | Done |
| [135](135-progress-logs/spec.md) | 분석 진행 로그 — 앱 로그 설정(`SETLISTER_LOG_LEVEL`), 구간 분류 조각별 완료·실패, 곡명 추천 요약 (이슈 #16) | Post-MVP | 129 | Planned |
| [136](136-youtube-bot-retry/spec.md) | YouTube 봇 확인 자동 재시도 — 링크 조회 3번(5·10초)·다운로드 30초 대기, 10분 쿨다운, 429 제외 (집 회선은 이슈 #18) | Post-MVP | 124, 125, 135 | Planned |
| [137](137-catalog-resolver-dedup/spec.md) | 비교 목록 도구 — 셋리스트 해석기(양방향 가수 확인·한국 상점 이름·곡명 아닌 줄)와 중복 곡 검사(번호·키·제목+가수) | Post-MVP | 127, 129 | Planned |
| [138](138-catalog-audio-verify/spec.md) | 비교 목록 도구 — 제목만 고른 곡을 원래 방송 오디오로 검증(0.70 맞음·0.50 미만 다른 곡)·다른 판 대체(0.80)·빼기 | Post-MVP | 137 | Planned |
| [139](139-catalog-collectors/spec.md) | 비교 목록 도구 — 출처값·해석 파일 여러 개·TJ·KY·iTunes 차트·영상 지정 수집·확인된 가수 인기곡(가수당 25곡) | Post-MVP | 137, 138 | Planned |
| [140](140-dev-catalog-5915/spec.md) | Dev 곡 목록 5,915곡(clews-140) 반영 — 곡별 점수 numpy, "확신 낮음" 0.80, 140 우선 배포 | Post-MVP | 129, 137, 138, 139 | Planned |

시안 UI 2차(082~087)는 2026-12-05에 검증을 마쳤으며 서비스 테마 PR이 `develop`에 반영됐다. [UI 결정 기록](UI-ROADMAP-2026-12.md)

Dev에서 Google 로그인, 이메일 발송, YouTube 분석을 확인했다. [출시 안정화 검증](#출시-안정화-검증)에 당시 측정값과 미검증 항목을 정리했다.
운영 곡명 자동 채움과 Pro 모델 적용은 보류 중이다. [평가 입력 및 인계](../docs/experiments.md#후속-워크트리-인계--음원과-가사로-곡명-비교), [배포 운영 문서](../deploy/README.md)를 참고한다.
현재 연구 종료 범위·서비스 미승인 근거: [BRANCH-CLOSEOUT.md](../BRANCH-CLOSEOUT.md). 069 새8개는known2/2·전체가창2/6·수락2/2이며95%게이트미통과다.
057의 새12개는 사용자가 봉인했고 058에서 고정 평가했다. 재검수는 필요없다.
058 결과는 목록 내 정답 채움1/5(20%)·수락 정밀도1/1이다. 단1건의 수락으로 95% 목표를 입증할 수 없다.
이번12개는 소비된 테스트이며 후속 비교에서 개발/진단 자료로만 사용한다. [058 REPORT](058-sealed-locked-pilot/REPORT.md).
059의 완료조건은3곡6벡터 보강·재생불가대조1보류다. 같은12개에서cosine top1 3/5→5/5이나고정정책채움1/5로동일하다.
사후개발비교이며독립100%성능이아니다. [059 결과](059-fresh-reference-audit/REPORT.md) · [059 HANDOFF](059-fresh-reference-audit/HANDOFF.md).
060에서기존24개/3host의보정민감도를분석했다. 원문주후보채움1/12,metadata보조9/13·host분리정밀도9/11(81.8%)이다.
踊り子/odoriko 동일providerID의목록밖해석1건에대해,원본을보존하는정확ID자동연결정책을사용자에게질문했다.
사용자가동일ID규칙을승인했다. 061의새파생해석으로반영하며원본/060결과는보존한다. [060 결과](060-reference-policy-calibration/REPORT.md) · [060 HANDOFF](060-reference-policy-calibration/HANDOFF.md).
020/021은보류하며기존수치/정답·서비스정책은그대로다.
056에서공식Music6곡의고정참조조건을비교했다. 기존cosine정책채움4/8→5/8,재보정6/8·방송분리5/8이나독립95%증거는아니다.
056의 후속으로 준비한057 새 방송의 검수와058 고정 평가도 완료했다. 020/021은 계속 보류한다.
[056 결과](056-music-reference-window-pilot/REPORT.md) · [056 HANDOFF](056-music-reference-window-pilot/HANDOFF.md).
사용자가052의12개를봉인했고원본/검수기록일치를확인했다. 054에서보정결과를별도로기록하며독립성능으로표시하지않는다.
051에서정확이항/독립성·누수게이트를구현했고사후1/1도자동차단했다. 목표95%는아직달성한실측값이아니다.
[051 검증게이트](051-precision-validation-gate/REPORT.md) · [051 HANDOFF](051-precision-validation-gate/HANDOFF.md).
050에서5창전체순위/참조결합을재현했고계산오류는발견되지않았다. 사용자가후속자동채움정밀도95%목표를선택했다.
[050 실패진단](050-retrieval-failure-audit/REPORT.md) · [050 HANDOFF](050-retrieval-failure-audit/HANDOFF.md) ·
[서비스평가설계](050-retrieval-failure-audit/SERVICE_EVALUATION.md).
049 당시 사용자 두곡 의미확인과별도 사후진단/기록/백업을 완료했다. 이후052 새보정12개도봉인했고054에서검증·추론했다. 현재추가청취/재봉인은없다.
원래known1+사후확인2에서 top1 raw/cosine2/3, cosine올바른채움1/3이며 서비스승인은 보류다.
[049 사후 진단](049-confirmed-identity-diagnostic/REPORT.md) · [최신 HANDOFF](049-confirmed-identity-diagnostic/HANDOFF.md) ·
[048 검색 개선 결과](048-review-metadata-search/REPORT.md) ·
[047 최초 결과](047-sealed-positive-pilot/REPORT.md).
046새5창은봉인·최초평가를완료했다. 오타/악센트차이두건은049에서의미확인을별도기록했으며새독립정답으로소급수정하지않았다.
[새검수화면](http://localhost:8768/)은5개/100초다. [사용자작업](046-catalog-positive-review/USER_ACTIONS.md) ·
[046 수집당시 HANDOFF](046-catalog-positive-review/HANDOFF.md). 기존보정용은이미점수를본개발자료로재사용했다.
045는12창봉인·새raw추출·lock뒤test1회·기록/백업까지완료했다. [045 결과](045-raw-blind-pilot/REPORT.md) ·
[후속 HANDOFF](045-raw-blind-pilot/HANDOFF.md). 보정거리겹침으로모두거절했고test known0이므로정확도를확정하지않는다.
[기존 봉인 화면](http://localhost:8766/)은완료이력이다. 기존12창/62개재검수는요구하지않으며소비한test를독립test로재사용하지않는다.
예외8개 판정과400/405곡 개발 비교는 [042 보고](042-review-catalog-diagnostics/REPORT.md), 사용자의 필수/선택 작업은
[USER_ACTIONS.md](042-review-catalog-diagnostics/USER_ACTIONS.md)에 정리한다. 이번6개는독립평가자료가아니다.
사용자의 2026-11-21 요청으로62챕터 전수 입력 게이트를 간편 검수에서 없앴다.
[간편 검수 화면](http://localhost:8765/)은 실제 PANNs 후보83개를 분석해 확인 필요8개·자동 초안2개·곡명 보류73개로 나눈다.
038에서 공식 인라인 영상 재생을 연결했다. 기존127.0.0.1:8765 주소도 localhost로 자동 연결하며 판정 자료는 같은 서버 파일을 쓴다.
039에서 검수 중 온라인 검색과 곡 metadata 추가를 연결했다. 추가 곡은 별도 보존하고 자동 인식 반영 대기로 관리한다.
040은 빈 국가 검색의 미국 대체와 YouTube 음원 metadata 검색·출처 재확인을 연결한다.
041부터YouTube경로는Music에등록된오디오만결과/추가로허용하며일반영상은제외한다.
판정은 버튼으로 자동 저장하고30초 표본9개는 선택 사항이다. 숫자는 초기 분석 분류이며 이후 사람 판정은 화면에 별도 반영한다.
기존036 [상세 화면](http://127.0.0.1:8765/legacy/)·packet·브라우저 저장 키는 보존한다.
공개영상3개는037에서 예측을 사용한 `assisted_review` 자료가 되어 독립 test 정답으로 재사용하지 않는다.
036의62챕터 [기존 양식](../docs/experiments/candidates/review-template.csv)은 당시의 미검수 원본으로 남는다.
034·035의 기록·MLflow Dataset/Trace/Judge/Issue 연결은 완료했고037 자동 분석도 기록했다. 자동값은 사람의 정답이나 전체 정확도가 아니다.
CLEWS는 개발 우선 후보이며 공식 거리·독립 라벨·실제 SEG 성능 검증 뒤020 연결을 결정한다. 033은 완료했고020을 자동으로 시작하지 않는다
([HANDOFF](033-embedding-bakeoff/HANDOFF.md)). 임계값 시작값은 0.6362808346748352이며 독립 평가 전이다. 모델과 무관하게 만들 수 있던 MVP~M4 스펙과 Post-MVP
026(트랙 메모)·027(챕터 줄)·028(썸네일·채널명)·029(영상 플레이어 재생 동기화)는 완료했다. 017(분류기 선택 스파이크)과 018(PANNs 구간 분류기, 목표 미달 — DESIGN.md 3장)은 완료했다. 019(레퍼런스 카탈로그 400곡)도 완료했고, 033은 임베딩 모델을 선택했다. 020 로컬 자동 채움은 완료했고 021은 보류한다. 006(앱 셸)·007(e2e 로그인 세션)·008(로그인 화면)·009(업로드
화면)·010(최근 작업 목록)·011(결과 화면 — 진행 상태와 헤더)·012(트랙 API)·013(트랙 편집 화면)·014(유튜브 댓글
내보내기)·015(구간 분류 파이프라인)·016(정정 기록)·022(설계 원칙 정렬)·023(JWT 비밀키 필수화)·024(진행 표시
정확도)·025(정리 묶음)는 완료. M1(001~005) 완료.

## ML 보류

아래 표에는 모델과 데이터 결정을 마친 항목도 이력으로 남겼다. 017, 018, 019, 033은 완료했고 [020](020-local-recognition/spec.md)은 로컬 실험 범위에서 구현했다. 021의 독립 평가와 Pro 모델은 보류 중이다.

| 번호 | 내용 | 막힌 이유 | 붙는 자리 |
|---|---|---|---|
| 017 | 노래/토크 분류기 선택 스파이크 — **완료(2026-11-15)**: PANNs CNN14 조건부 선택. 스펙은 [017](017-segment-classifier-spike/spec.md) | (해소) | DESIGN.md 3장 결정 기록 |
| 018 | 선택한 분류기(PANNs CNN14)를 `SegmentClassifier`로 구현, 스텁 교체. 후보 규칙·임계값·병합 간격 확정 — **완료(2026-11-16)**: singing만·0.05·병합 10초, 목표 미달(재현율 0.94, 거짓 후보 1.89/h). 스펙은 [018](018-panns-classifier/spec.md) | (해소: 017 완료, PANNs CNN14) | 015의 처리기 자리 |
| 019 | 레퍼런스 카탈로그 범위 — **완료(2026-11-16)**: K-pop 차트 중심 400곡, iTunes Search API 30초 프리뷰, 임베딩·메타데이터만 보관(오디오 미보관). 스펙은 [019](019-reference-catalog/spec.md) | (해소) | REC 도메인 |
| 033 | 020용 임베딩 모델 비교 스파이크 — **완료(2026-11-17)**: CLEWS DVI best 선택, top-1 45/46·top-5 46/46. 스펙은 [033](033-embedding-bakeoff/spec.md), [보고서](033-embedding-bakeoff/REPORT.md) | (모델 결정 해소: CLEWS, 20초/10초. CoverHunter·MOVE는 실행하지 않음) | 020의 모델 선택 |
| 021 | 실데이터 평가셋, 임베딩 모델 개선 | 020 | `pipeline/evaluate.py` |
| Pro 모델 | 유료 Pro 요금제의 곡 인식 모델: 기본(표준)보다 성능이 좋은 모델을 우리가 튜닝해 제공(사용자 결정 2026-12-03). 모델·학습 데이터·서빙 방식 미정 | 모델·데이터 결정 + 결제 | 076 분석 모델 카드의 Pro 선택지(지금은 "준비 중") |

## Post-MVP

[wireframe-analysis.md](../docs/wireframe-analysis.md)의 Post-MVP 항목. 우선순위 높은 후보는 모두 스펙이 됐다: 트랙
메모(W-76)는 [026](026-track-note/spec.md), 챕터 줄(W-75)은 [027](027-chapter-track/spec.md), 썸네일·채널명(W-33·W-51)은
[028](028-video-thumbnail-channel/spec.md), 영상 플레이어 동기화(W-56)는 [029](029-video-player-sync/spec.md).

## 남은 구현 목표 (백로그)

완료한 항목은 결정 이력을 확인할 수 있도록 남겼다. 새 작업을 정의하기 전에 위 현황 표와 출시 안정화 검증에서 같은 범위의 구현이 있는지 확인한다.

| 묶음 | 목표 | 상태 |
|---|---|---|
| 곡 인식 (M4) | **운영 곡 인식** `Recognizer`, 후보 트랙 곡명·아티스트·신뢰도 자동 채움, 결과 화면 신뢰도 표시 | CLEWS 개발 우선 후보(033), 실험기록·검증준비 완료(034). 독립 서비스 평가 필요 |
| 곡 인식 (M4) | **021** 실데이터 평가셋(스파이크 영상 라벨 재사용), 임베딩 모델 개선, 자동 채움 임계값 확정 | ML 보류 (020 다음) |
| 카탈로그 후속 | 다른 언어판(Korean/Japanese/Extended ver.)·커버(`[Cover]`) 트랙 거르기(032 재빌드에서 HoneyWorks 커버 8곡이 아티스트 확장에 섞임), 장르 확장(J-pop·발라드), 차트 주기 갱신 | 후보 |
| 구간 분류 후속 | 토크 위 BGM 거짓 후보(C 영상), 홀드아웃 재현율 0.77 개선, 체크포인트 자동 내려받기 | 개선 후보. Dev의 YouTube 분석 결과는 [출시 안정화 검증](#출시-안정화-검증) 참고 |
| UI·UX | 색 체계 재설계: AI 느낌의 보라·시안을 버리고 스튜디오 팔레트(따뜻한 먹색·앰버)로, 라이트·다크 공통 — [030](030-studio-palette/spec.md) | 완료(2026-11-17) |
| UI·UX | 라이트·다크 수동 전환 버튼과 선택 저장(지금은 OS 설정을 따른다, FR-17). 폰트·레이아웃의 "AI 티" 점검 | 후보 |
| 인증 | 로컬 Google 로그인 완성: 설정 누락·실패 안내와 로컬 설정 가이드 — [031](031-local-google-login/spec.md). 다른 로그인 제공자(카카오·네이버·GitHub)는 요청이 있으면 | 031 완료, Dev에서 Google 로그인 확인 |
| 시안 UI (2026-12-03) | 사용자 시안 `tracksync_UI/_4`(홈)·`_1`(결과)의 구조를 075 테마로 구현. 실측값 없는 통계·"보컬 핑거프린팅"·파형·장르/조성·저작권·MR 분리율·대기열·예상 시간·알림·스트림 모니터는 제외(NFR-10) | 아래 076~082로 나눔 |
| 시안 UI | **076** 홈 화면 개편(_4): 히어로, 제출 카드 + 분석 모델 카드 2단, 붙여넣기 버튼, 작업 목록 표(열 머리·썸네일 길이·결과 보기·총 N건). 081(분석 모델 카드)을 흡수 | 스펙 [076](076-home-redesign/spec.md) 완료(2026-12-04) |
| 시안 UI | **077** 홈 보강(_4 나머지): 서버 배지·내 기록 카드·작업 번호·걸린 시간·안내 줄·전체 작업 기록 화면·아이콘 | 스펙 [077](077-home-extras/spec.md) 완료(2026-12-04) |
| 시안 UI | **078** 결과 화면 2단(_1): 헤더 카드, 왼쪽 플레이어 + 지금 재생 중 카드, 오른쪽 복사 카드·트랙 카드(재생 버튼·길이·신뢰도는 값 있을 때만)·댓글 미리보기, 복사 토스트 | 스펙 [078](078-result-layout/spec.md) 완료(2026-12-04) |
| 시안 UI | **079** 감지 구간 타임라인: 저장된 `segments`(가창·허밍·토크·BGM)로 구간 막대, 클릭 이동, 현재 위치, 실측 음악/토크 비율. 실제 오디오 파형은 오디오를 지우므로(004) 하지 않음 | 스펙 [079](079-segment-timeline/spec.md) 완료(2026-12-04) |
| 시안 UI | **080** 내보내기 형식 선택(`[00:00] 가수 - 제목`·`00:00 제목 / 가수`·Markdown·CSV) + 트랙 검색(제목·아티스트) | 스펙 [080](080-export-format-search/spec.md) 완료(2026-12-04) |
| 시안 UI | **081** 공유 링크: 공유 토큰 발급·취소 API, 로그인 없이 보는 읽기 전용 결과 화면. 공개 범위·만료는 스펙 정의 때 결정 | 스펙 [081](081-share-link/spec.md) 완료(2026-12-05) |
| 시안 UI | ~~(옛 081)~~ 분석 모델 선택 카드 → 076에 합침(2026-12-04 사용자 결정) | 076 |
| 시안 UI 2차 (2026-12-05) | 시안 _1~_4의 나머지 페이지·기능 전부 — 결정은 [UI-ROADMAP-2026-12.md](UI-ROADMAP-2026-12.md) | 아래 082~087 |
| 시안 UI 2차 | **082** 감지 구간 고도화: 실제 음량 파형(처리 중 1초 단위 저장), 트랙 마커, 확대/축소, 막대 디자인 | 스펙 [082](082-segment-waveform/spec.md) 완료(2026-12-05) |
| 시안 UI 2차 | **083** 공통 셸: 상단바 엔진 상태·PRO 업그레이드·알림(앱 안 목록)·프로필 메뉴, 사이드바 메뉴 4개·이번 달 사용량 | 082 다음 |
| 시안 UI 2차 | **084** 요금제 & 멤버십(_2): 가격 + '출시 예정', 실제 기능 비교표, FAQ, 문의 폼(DB 저장) | 083 다음 |
| 시안 UI 2차 | **085** 이메일 가입·로그인(_3): 인증·재설정 메일(SMTP), 같은 이메일 계정 합치기, 로그인 유지, 약관·개인정보 초안 페이지 | 스펙 [085](085-email-auth/spec.md) 완료(2026-12-05) |
| 시안 UI 2차 | **086** 설정(내 YouTube 채널 URL) + 홈 '최근 내 라이브 가져오기'(yt-dlp, 키 불필요) | 스펙 [086](086-recent-lives/spec.md) 완료(2026-12-05) |
| 시안 UI 2차 | **087** 실시간 스트림 모니터: YouTube 라이브, 공개 라이브 + 본인 책임 동의, 최대 8시간·사용자당 1개, 끝나면 일반 작업으로 전환, 알림 연동 | 스펙 [087](087-stream-monitor/spec.md) 완료(2026-12-05) |
| 시안 UI 이후 | 결제(Stripe)·Pro 모델 실제 동작 — Pro 모델(ML 보류) 뒤 | 보류 |
| Post-MVP | 메타데이터 보강(Spotify·MusicBrainz) | 후보 |
| Post-MVP | 멀티유저 서비스: 영상 캐싱, Postgres·Celery | 후보 |
| Post-MVP | 용량 초과 건별 결제 | 결제는 후보, 요금제 화면은 구현됨 |
| Post-MVP | Twitch·치지직 확장(채팅 로그 2차 소스) | 후보 |
| 운영·법무 | Apple 프리뷰 이용 조건 확인, 서비스화 전 YouTube 이용약관과 저작권 검토 | 검토 필요. [Docker 배포 구성](../deploy/README.md)은 구현됨 |
| 성능 | 구간 분류·인식이 붙은 뒤 처리 시간 목표 실측(NFR-07), 성공 지표 측정(후보 적중률·곡명 정확도) | 후보 |

## 옛 번호 매핑

### 출시 안정화 검증

`feature/launch-stabilization`의 옛 작업 번호는 현재 목록의 089~106, 110, 111과 겹친다.
아래 표는 병합 커밋 `419648b` 이전 이력을 찾을 때 쓴다. 같은 번호의 현재 스펙은 그대로 유지한다.
Dev 코드 반영 범위는 [118](118-dev-release-compatibility/spec.md), SQLite 기반 MLflow 배포 설정은 [117](117-tracking-dev-compose/spec.md), [120](120-tracking-dev-activation/spec.md), [121](121-mlflow-job-execution-off/spec.md)을 따른다.

| 옛 작업 | 구현 내용 | 출시 안정화 커밋 | 검증 파일 |
|---|---|---|---|
| `089-T1` | 운영 인증 메일과 STARTTLS | `aba2271` | [check_smtp_compose.sh](../tests/check_smtp_compose.sh) |
| `090-T1` | 이메일 인증 요청 횟수 제한 | `a31e900` | [test_auth_limits_integration.py](../tests/test_auth_limits_integration.py) |
| `091-T1` | 세션 필수 항목과 형식 검증 | `3d33654` | [test_session_validation.py](../tests/test_session_validation.py) |
| `092-T1` | 라이브 조회 중 중복 녹화 방지 | `cca3970` | [test_monitors_api.py](../tests/test_monitors_api.py) |
| `093-T1` | 녹화 준비 실패 복구와 DB 연결 반환 | `12eebdf` | [test_monitor.py](../tests/test_monitor.py) |
| `094-T1` | 초기 서울 단일 VM 예산 계산 | `c5c9ad2` | [check_seoul_budget.sh](../tests/check_seoul_budget.sh) |
| `095-T1` | 서울 인프라와 수동 배포 경로 | `855ac45` | [check_gcp_release.sh](../tests/check_gcp_release.sh) |
| `096-T1` | 배포 전제 조건과 공개 상태 검사 | `96c5d3f` | [check_readiness.sh](../tests/check_readiness.sh) |
| `097-T1` | YouTube 조회 런타임과 실패 진단 | `1ac8dd3` | [check_youtube_runtime.sh](../tests/check_youtube_runtime.sh) |
| `098-T1` | 오디오 조회 실패 시 영상 정보 확인 | `35b9cec` | [test_jobs_youtube.py](../tests/test_jobs_youtube.py) |
| `099-T1` | 격리된 YouTube 진단 이미지 | `67d7659` | [check_probe_image.sh](../tests/check_probe_image.sh) |
| `100-T1` | 업로드 전환 후 재생 링크 선택 | `de09210` | [submit-panel.test.tsx](../frontend/src/components/submit-panel.test.tsx) |
| `101-T1` | 방송 원본의 오디오 트랙 변환 | `b020e9c` | [check_broadcast_audio.sh](../tests/check_broadcast_audio.sh) |
| `102-T1` | 격리 서버의 PANNs 처리량 측정 | `4d74197` | [check_upload_benchmark.sh](../tests/check_upload_benchmark.sh) |
| `103-T1` | 병렬 추론 중 SQLite 쓰기 잠금 방지 | `5c12b7d` | [test_orchestrator.py](../tests/test_orchestrator.py) |
| `104-T1` | 동시 분석 두 건과 공용 대기열 | `0dfd6ae` | [test_analysis_queue.py](../tests/test_analysis_queue.py) |
| `105-T1` | 장시간 입력과 세 번째 작업 대기 측정 | `ea1ac4e` | [check_upload_benchmark.sh](../tests/check_upload_benchmark.sh) |
| `106-T1` | YouTube 조회와 다운로드 오류 분류 | `cb13926` | [test_youtube_download.py](../tests/test_youtube_download.py) |
| `110-T1` | 1초 미만 마지막 구간의 PANNs 처리 | `c32ce33` | [test_segment_panns.py](../tests/test_segment_panns.py) |
| `111-T1` | Dev와 운영의 VM, 도메인, 가동 시간 분리 | `3b7337c`, `b0ac65a`, `b2e3fbd`, `e50b5fb`, `e7ef372` | [check_duckdns.sh](../tests/check_duckdns.sh) |

- 107~109는 모의 라이브, HTTPS, 인증, 메일, 영상 수집을 확인한 당시의 검증 기록 번호다. 모의 라이브에서 646.336초 분량의 청크 두 개를 처리했다.
- 격리 VM에서 짧은 끝 구간을 보정한 뒤 3,600초 입력 한 건은 135.58초, 60초 입력 세 건은 29.93초에 완료됐다. 상태 조회 P95는 각각 11.97ms와 11.07ms였다. 이 수치는 당시 환경의 단일 측정값이다.
- Dev에서 6시간 4분 5초의 YouTube 영상 분석에 16분 42초가 걸렸다. 37개 청크에서 가창 후보 121개를 감지했다. 이 실행에서는 곡명 자동 식별을 꺼 두었다.
- 2026-12-23에 Dev와 운영 디스크 스냅샷 생성까지 확인했다. 2026-12-25에 [Dev MLflow 백업 복원과 SQLite 무결성](../deploy/README.md#백업과-복구)을 검증했다. Dev 비밀번호 재설정, 실제 장시간 라이브 녹화와 운영 배포 승인은 별도 검증이 필요하다.

### 초기 작업 번호

| 옛 번호 | 새 위치 |
|---|---|
| tasks.md Task 1~9 / ING-1~ING-9 | [001 tasks.md](001-ingestion-core/tasks.md) (ID 유지) |
| ING-10 | 002 |
| ING-11 | 003 |
| ING-12 (옛 Task 10) | 004 |
| ING-13 | 005 |
| UI-0.1~0.4 | 006 |
| UI-0.5 | 007 |
| UI-1 | 008 |
| UI-2 (옛 Task 11) | 009 |
| UI-3 | 010 |
| UI-4 (옛 Task 12) | 011 |
| UI-5 | 012, 013 |
| UI-6 | 014 |
| SEG-1~3 | 015 |
| SEG-0, SEG-4 | ML 보류 017, 018 |
| REC-0~3 | ML 보류 019~021, 정정 기록은 016 |
| F-1~F-5 | [000 tasks.md](000-foundation/tasks.md) (ID 유지) |





