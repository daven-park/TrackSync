---
id: "054"
title: 봉인된 새 보정자료의 고정 참조 비교
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, FR-16, NFR-01, NFR-04, NFR-10]
depends_on: ["051", "052", "053"]
---

사용자가 052의 새 12개를 직접 검수하고 봉인했다. 단일 검수자, 전체 범위, 원래 packet과
append-only 기록의 일치를 읽기 전용으로 확인했다. 선언은 catalog ID 7개, 목록 밖 2개, 말소리 3개다.
이 자료는 전부 calibration이며 독립 test가 아니다. 95%는 향후 독립 평가 목표다.

- R1(FR-16): 봉인과 원래 기록을 검증하고 원본 라벨을 변경하지 않은 별도 실험 입력으로 동결한다.
- R2(FR-15): raw/normalized cosine의 점수 방향별 전체 threshold 후보와 채움·오류를 비교한다.
  보정 관측 정밀도 목표95%를 만족하는 비어 있지 않은 후보 중 올바른 채움을 최대화하되 배포하지 않는다.
- R3(NFR-04): 기존 CLEWS checkpoint/공식 adapter/405곡·810벡터를 유지하고 GTX1080에서 새 12창만 추론한다.
  짧은 임시 오디오는 처리 직후 삭제하고 다운로드·디코드·입력/벡터 SHA·실패·패키지/시간을 남긴다.
- R4(NFR-10): 이전 raw 보수규칙/기존 cosine 임계값을 baseline으로 유지하고 새 보정 후보를 구분한다.
  영상별 지표·원래 선언·전체 순위·미확정·분모와051 거절 근거를 보존한다.
  추론 전 발견한 제공자 제목·가수 완전일치 연결은 원래 엄격 해석과 별도 계보로 동결한다.
- R5(NFR-01,NFR-10): 새 MLflow calibration Dataset/기록 Trace·제한 Issue와 E/F 복원 자료를 만들되
  기존 준비 Dataset의 빈 정답, 과거 primary/모델/참조/정답/조건을 덮어쓰지 않는다.

| AC | Given / When / Then | R | 티어 |
|---|---|---|---|
| AC-1 | 합성 점수로 방향/동점/오답/음성종류·미확정/빈자료·목표를 비교하면 canonical 오류집계와 보수적 선택이 일치하고 항상서비스승인false | R2 | unit |
| AC-2 | 봉인 입력 준비시 전체검수/단일검수자/packet·로그·봉인SHA/405참조를 확인하고 변조는 거절하며 재사용은 불변 | R1,R3 | 합성/실자료 I/O |
| AC-2a | 추론 전 동결 제공자의 제목·가수 완전일치만 유일한ID로 별도 연결하고 원본/엄격 해석은 유지, 모호함·유사어·다른가수·버전은 승격하지 않음 | R1,R4 | unit·합성/실자료 I/O |
| AC-3 | 추론은 보정 역할·사전입력잠금/코드SHA를 확인한 12창에만 실행, 참조재추론0·실패/재개/임시오디오삭제를 기록 | R3 | 합성 I/O·실제GPU |
| AC-4 | 전체순위·baseline·보정 frontier/후보·영상별·051게이트가 재현되고 role calibration 때문에 독립합격은 차단 | R2,R4 | 합성/실자료 I/O |
| AC-5 | 새 sealed calibration Dataset12/기록Trace와 제한Issue·부모불변/재게시중복0·E/F hash·SQLite/bundle 확인 | R5 | 실제native I/O |

미결 사항: 없음.
서비스 수락정책 변경/020·021 구현, checkpoint·catalog·참조 확대, 새 독립 test 소비는 범위 밖이다.
결과가 나빠도 라벨·구간·임계값 후보 규칙을 유리하게 다시 만들지 않는다. 052 자료로95%를 증명하지 않는다.

## 검증 기록
2026-11-24. 정의/계획/구현 범위9a953a6..2ff4c54, 최종검증문서커밋은보고서에별도추가.
ruffcheck/formatcheck/mypy72 통과. unit761 passed, integration170 passed,
전체931 passed/8 deselected,3171Stmts/0Miss/628Branch/0BrPart/100%.
e2e7 passed/1 skipped(실오디오 선택실행)/931 deselected. e2e전8000/3000/8099비어있음·실제DBsource행0.
새UI/API/DB변경없어브라우저/프론트검증대상아님. 실제오디오곡명확정은사용자봉인선언이며에이전트직접청취증명은못함.
합성unit/I/O와실제모델실험을분리했다. 엄격타입·도메인의존/계약일치. 모델/참조/원래라벨/서비스정책불변.
원래known7과추론전완전일치provider연결known8을구분했다. 두거리top1 6/8·단일threshold채움4/8,독립95%미입증.
GPU12추출/참조재추론0/임시오디오0·실패0,재사용parts24불변·추가load0·scoring재실행false.
nativeDataset12/Trace12+readiness1/Issue1,부모5run/4Dataset/2Issue와준비빈expectations12불변.
F230SHA·SQLiteok28전체run·원본source-review봉인보존;최종bundle/source/보고E/F는close.py검증.

| AC | 테스트/증거 | 결과 |
|---|---|---|
| AC-1 | test_frontier_preserves_errors_and_ties / test_frontier_handles_missing_evidence_and_validation | unit20 passed |
| AC-2 | 054-prepare-control.py / 실제prepare·재사용·source63 SHA | 합성6검사/실제봉인12·모델·참조불변 |
| AC-2a | test_exact_provider_mapping_preserves_declarations / test_provider_mapping_rejects_foreign_ids / identity-control·실자료 | unit11 passed/합성4/추론전정확연결1·원본불변 |
| AC-3 | run-control.py / 실제GPU4명령/추출·재사용검증 | 실제12/12·실패0·참조추론0·19.993초·dtype/shape/norm/decodedSHA12·임시오디오삭제·parts24불변 |
| AC-4 | evaluate-control.py / 실제compare+재사용/051Gate | strict7·metadata8/두거리top1 6/8·채움4/8/순위·frontier전체/동일자료Gate차단·scoring재실행false |
| AC-5 | publication-check.py / backup.py / close.py | 새Dataset12/Trace12+1·Issue·부모5run/4Dataset/2Issue·보호199/source63불변/재게시0/230SHA·SQLiteok28전체run |
