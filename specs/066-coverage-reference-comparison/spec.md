---
id: "066"
title: 고정 Music 3곡 참조 추론과 카탈로그 범위 개발 비교
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["065"]
---

065-bilingual에고정한3Music source/6창의실제접근과참조벡터를확인한다.
- R1(FR-15): 기존405/810·모델/θ와source3/2창·064봉인8개를새root에동결한다.
- R2(FR-15,NFR-01): Music URL만표준수집·GTX1080 float32/seed33/batch1으로새6참조벡터를만들고즉시audio를정리한다.
  source당재개가능한480초이내명령/실패terminal·대체0·SHA/환경/latency를기록한다.
- R3(FR-15,NFR-10): 3source전체성공때만기존810행을보존해408곡816행을결합하고기존8query로고정θ사후비교한다.
  일부실패면원래조건을보존하고비교미실행/접근보류를기록한다. 임계값/출처를점수에맞춰바꾸지않는다.
- R4(NFR-10): 원문outside3과확장catalog의providerID기반파생membership을구분하고coverage분모변화를명시한다.
  baseline순위/점수재현·negatives5·서비스게이트차단/추론계보/MLflow/E-F/SQLite/bundle을보존한다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 고정065계획을주면3source/6창·기존810/8query/gold·코드/모델SHA를동결하고재사용/변조를거절한다 | R1 | 합성 I/O·E2E |
| AC-2 | 참조추론하면성공2x1024/norm/latency·실패terminal/대체0·재개/코드불변/임시audio0을확인한다 | R2 | 합성 I/O·실제GTX1080 E2E |
| AC-3 | 추론결과를주면전체성공일때만기존810행불변·408/816·8query고정비교/원문보존/coverage분모를기록하고실패시비교금지한다 | R3,R4 | 합성 I/O·E2E |
| AC-4 | 게시/복원하면새Dataset0·기존gold/pending/부모17run9Dataset13Issue·원본/보호199불변·Trace/Issue/재게시0·E/F/SQLite/bundle을확인한다 | R4 | E2E native |

미결 사항: 없음. 실제source가접근불가이면원본실패를남기고추측대체하지않는다.
범위 밖: 모델학습·query재추론·임계값보정/서비스정책·운영catalog/020/021·독립95%검증.

## 검증 기록
2026-11-25(KST). 정의/계획/구현 d59258e..692c03a; 최종문서commit은에이전트보고서/close receipt.
ruff/format check/mypy76, unit816 passed/integration170 passed.
전체986 passed/8 deselected,3329Stmts/0Miss/682Branch/0BrPart/100%.
e2e7 passed/1 skipped(기본PANNs checkpoint없음)/986 deselected.
실제DBsource0·8000/3000/8099free 확인 후 격리e2e.
UI/API/제품DB/프론트변경없음·새화면검증대상없음. scripts제어I/O는pytest986개coverage와별도다.
실제2source/4벡터성공·DriedFlower Video unavailable 1실패,전체조건미완료. comparison_executed=false/408index미생성/query비교없음·성능null. 새참조모델호출4/query0/학습0/θ보정0·원문보존/서비스승인false.

| AC | 실제 실행 증거 | 결과 |
|---|---|---|
| AC-1 | 066-prepare-control.py | 3source/6창·old810/8query/gold/θ동결·재사용/변조거절 |
| AC-2 | 066-extraction-control.py / 실제GPU3회 | terminal실패·2성공4벡터/1접근실패·원본/decodedSHA·shape/norm/기간·audio0 |
| AC-3 | 066-comparison-control.py / 실제compare·tamper | 결합배열원래행보존·norm거절·실제부분실패비교차단/408index미생성·재사용/변조거절 |
| AC-4 | publication-check/backup/close | Trace3+요약/Issue·Dataset0·부모17/9/13·2740/199불변·재게시0/F·SQLite/bundle |

