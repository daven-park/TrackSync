---
id: "066"
title: 고정 Music 3곡 참조 추론과 카탈로그 범위 개발 비교
status: In Progress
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
미실행.
