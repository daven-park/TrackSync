---
id: "050"
title: 저장 벡터 기반 검색 실패 원인과 검증 준비 진단
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, FR-16, NFR-10]
depends_on: ["047", "049"]
---

# 050 저장 벡터 기반 검색 실패 원인과 검증 준비 진단

049에서 의미확인까지 끝났으나 yours는 raw13위/cosine5위이고 자동채움은1/3이다.
기존자료의 계산·벡터결합·참조metadata 오류를 먼저 배제하고, 원인으로 확정할 수 없는 부분을 구분한다.
모델/임계값을 바꾸거나 같은test를 새독립성능으로 재사용하지 않는다.

- R1(FR-15): 단일query와 raw reference의 거리/단위cosine/곡별최적창을 재계산하고 raw거리를
  norm차이항+방향항으로 분해한다. 이는 기하학 설명이며 norm편향을 오류로 단정하지 않는다.
- R2(FR-16): 047의5개 저장query/405곡810창 및 원래순위를 재검산하고 target 참조part/metadata/기간·벡터결합을 검증한다.
- R3(NFR-10): yours의 상위오답·정답각창·score차이/정책거절·preview범위제한을 기록하고
  확인된사실/미확인오디오내용·preview원곡위치/추가진단가설을 분리한다.
- R4(NFR-10): 운영평가의 전체SEG/영상단위분리·정답독립성·누수금지·분모/보정·사용자가 선택한 정밀도95% 목표와 미충족 조건을 기록한다.
  서비스 목표 수치와 모델/데이터 결정은 자동 승인하지 않는다.
- R5(FR-16): 입력/코드/출력SHA·재실행/변조검사·MLflow별도개발진단·E/F보존으로 기존결과/부모기록을 유지한다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 합성벡터 진단시 거리항의합과직접거리일치·raw/cosine곡별순위·창선택·입력불변을 확인 | R1 | unit |
| AC-2 | 잘못된shape/차원/길이/NaN/빈ID/0norm/미존재expected면 거절 | R1 | unit |
| AC-3 | 실제047 저장벡터로5개 전체순위를 재계산하면 원래IDs/점수가 tolerance내 동일하고target2창과part/SHA가 같음 | R2 | 실자료 I/O |
| AC-4 | 실패보고시 yours 순위/비교창/norm분해/metadata·길이를 기록하고 참조위치·실제음악내용은 미확인으로 남김 | R3,R4 | 실자료/문서 |
| AC-5 | 재실행은같은출력을검증해재사용하며변조거절·기존047/049/보호199SHA·부모MLflow기록불변·E/F증거를확인 | R5 | 합성/실자료 I/O |

미결 사항: 없음.
이 스펙은 진단/후속계획까지만 포함한다. 새모델/훈련/카탈로그확장/임계값튜닝/서비스승인/020·021 구현은 범위밖이다.

## 검증 기록
2026-11-24, 구현전21fcd59..728b1fb의고정7단계를통과했다.
ruff/format/mypy68 source files → unit650 passed → integration170 passed →
전체820 passed,7 deselected(2935 Stmts/0 Miss/580 Branch/0 BrPart/100%) →
e2e6 passed,1 skipped,820 deselected. skip은기본경로PANNs checkpoint부재다.

| AC | 실제근거 | 결과 |
|---|---|---|
| AC-1 | test_geometry_reconstructs_scores_without_mutating_vectors | 거리분해/직접거리/곡별pooling/순위·tie/입력불변 |
| AC-2 | test_geometry_rejects_invalid_inputs 12parameter | 잘못된shape/차원/유한성/길이/ID/0norm/expected거절 |
| AC-3 | 050-control.py/실제diagnostic.json | 5창전체405순위동일·raw0/cosine8.94e-8·target2벡터part일치 |
| AC-4 | 실제geometry/REPORT/SERVICE_EVALUATION/사용자원문95목표 | 확인사실/미확인원인구분·운영평가/통계계획 |
| AC-5 | I/O control/050-publication-check/백업receipt | 무변경재사용/변조거절·부모3run/3Dataset/2Issue동일·F25SHA/SQLiteok·26runs |

새순수모듈45Stmts/8Branch 전부100%,strictmypy통과. 기존도메인/ML코드/봉인/정답/정책은바꾸지않았다.
새추론/오디오다운로드/기존test새독립평가없음. norm분해는설명이며거리우열·오류원인확정근거로과장하지않았다.
앱API/DB/UI변경없어브라우저는대상아님. 실제오디오내용/preview원곡위치/운영분포·전체SEG는미확인이다.
MLflow별도개발진단run b88dbbfabf86473ab8dfd1e90256ff49,recorded창5+summary1/새Dataset0.
F증분백업은049전체artifact/047모델백업과SHA계보로연결했다.
전체원문표/태스크·AC·결정·한계는 `.agent-reports/050.md`,후속경계는[HANDOFF.md](HANDOFF.md).
