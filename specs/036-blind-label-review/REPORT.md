# 036 독립 검수 도구 실행 보고

사용자 목표는 독립 검수→실제 SEG/곡 인식 평가→020 연결이다. 사용자는 직접 청취 검수를 맡겠다고 답했다.
036은 필요한 검수 화면·검증·봉인 도구를 구현했다. 실제 독립 정답·서비스 성능 검증은 아직 완료하지 않았다.

## 실행 확인

- 실제3영상62챕터·400곡 packet 생성. SHA `e7d540472a85176959320d33b38ab2bc910c9fd0705ccd4837167d17a62cec35`.
- 기본 label/target은 미선택이고 모든 챕터 unreviewed다. 원본 영상 ID가 기존 development와 겹치지 않음 확인.
- 사람 검수 시각/가창 경계를 입력받으며 제목·모델 예측으로 라벨을 생성하지 않는다.
- 단위 테스트32개: 완전성·독립 청취 선언·예측 열람·packet 일치·시간 범위·NONE/미확정·불법ID/target 검사.
- 합성2챕터/2곡에서 수동 곡 선택·가창/토크·구간나누기/삭제·완료 표시·초안 다운로드/불러오기/오류/새로고침 복원 확인.
- 실제62개 packet에는 가짜 검수자·정답·reviewed를 쓰지 않았다. 실제 미검수 초안의 봉인을 거절하고 artifact/run 미생성 확인.
- 합성 exported JSON 봉인·같은 내용 재사용·MLflow 입력2개 다운로드 SHA/size 대조 성공.
  `TrackSync/tooling-validation`, experiment2, run `63e8379e2c9241c4be4962f8a38399f8`, synthetic=true, recognition_scored=false.
- 도구는 사람의 검수 선언을 형식 검증한다. 실제 음원을 청취했다는 자동 증거를 생성하지 않는다.

## UI·서버

실제 화면은 http://127.0.0.1:8765/ , packet 폴더 `E:/TrackSync/experiments/review-036`.
Orca 터미널 `term_3c612c61-cbde-4aa1-9115-3de9532a85cb`에서 Python 정적 서버를 포그라운드로 유지한다.
최초5060은 Chromium 제한 포트로 확인해 계약을 먼저8765로 정정했다. 처음 안내한5060 주소는 사용하지 않는다.
합성 확인8766 서버는 테스트 후 종료했다. MLflow5050은 계속 유지했다.
light/dark/375px 화면을 확인했고 합성 페이지 콘솔 error0이다. 스크린샷은 `.agent-reports/036/`에 저장했다.
TrackSync 앱 API/DB/프론트/lock은 변경하지 않았다. 별도 scripts 검수 도구이며 앱 프론트 파이프라인은 재실행하지 않았다.

## 내가 내린 결정과 남은 작업

- model/score/SEG 후보를 숨긴 독립 packet으로 작업한다. 모든 검수는 원본 시각과 연결한다.
- MNGY0OSDY0I=calibration, 나머지 두 영상=test. ‘토크 후보’라는 선정 이유도 실제 label로 사용하지 않는다.
- 구간 불확실/가창곡 미확정은 unresolved로 보존해 후속 평가에서 제외량을 공개한다. NONE으로 대체하지 않는다.
- primary 공식 raw거리/차원수와 legacy L2 cosine 진단을 구분하고, threshold는 calibration에서만 고른다.
- 후속 실제 평가에는 봉인된 사람 라벨과 실제 PANNs 후보가 필요하다. 새 방송의 인식 점수는 아직 조회하지 않았다.
- 020/021의 운영 코드는 변경하지 않았다. PRD 성공 수치 목표 미확정 상태에서 서비스 정확도를 발표하지 않았다.
- 사용자가 JSON을 저장해 경로를 주면 같은 요청의 다음 단계로 평가를 이어간다. 추가 진행 허락을 다시 요구하지 않는다.

## 수용 기준

| AC | 확인 | 결과 |
|---|---|---|
| AC-1 | valid review digest/explicit NONE/uncertain | unit 통과 |
| AC-2 |31가지 누락·편향·범위·target 오류| unit 통과 |
| AC-3 | 실제 packet 생성·SHA·역할·개발 영상 비중복 |62챕터/400곡|
| AC-4 | 합성 UI 직접 조작·JSON export/import·reload·dark/mobile | 통과 |
| AC-5 | 합성 seal/readback·실제 미검수 거절·재등록 방지 | 통과, 실제 라벨 등록 없음 |
| AC-6 | 실제 검수 화면과 docs/experiments.md 후속 게이트 | 확인 |

최종 고정7단계 검증 원문과 커밋은 spec.md 검증 기록과 `.agent-reports/036.md`에 남긴다.

## 최종 검증과 백업

고정7단계 모두 exit0. unit420 passed, integration170 passed, 전체590 passed/5 deselected, E2E4 passed/1 skipped.
라인·브랜치 TOTAL2299문장/누락0/406브랜치/부분0/100%. 포맷272파일·mypy58파일.
F:/TrackSync/experiment-backups/20261118-072415: SQLite integrity ok,11개run,259파일 SHA 일치.
브라우저 localStorage는 백업하지 않았으므로 JSON도 저장해야 한다. E/F 물리적 장애영역 독립성과 타 호스트 복구는 미확인.
| 태스크 | RED / GREEN | 커밋 |
|---|---|---|
| T1 | import 실패 RED → 32 passed GREEN |29a1b76|
| T2 | N/A I/O 실행 → 실제 packet62/400 |c1aa3dc|
| T3 | N/A 브라우저 실행 → 합성 편집/입출력/복구·light/dark/375px |b4c1c4b|
| T4 | N/A I/O 실행 → 합성 seal/MLflow 사본2·실제 미검수 거절 |bd0c7d2|
| T5 | N/A 문서/실행 → 실제 검수 화면·후속 게이트 |c4deb28|
