---
id: "065"
title: 목록 밖 3곡의 공식 Music·제공자 ID 참조 계획
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["064"]
---

064의가창3개는동결405곡에연결되지않았다. 실제coverage개선전에공식출처/ID/버전을점수와분리해검증한다.
- R1(FR-15): human원문3곡과공식메타데이터검색/lookup응답을보존하고같은providerID가기존405에있는지검사한다.
- R2(FR-15,NFR-10): 공식YouTube Music ATV·유통정보·제목/가수·앨범·길이/공개상태와동일ID locale을검증한다.
  커버/라이브/기악/다른가수는거절하고미확정/재생불가는보류한다. 점수에맞춰출처를고르지않는다.
- R3(FR-15): 검증된새ID만별도최대408곡/816참조조건의사전계획으로고정한다.20초2창을고정하며원래405/810·정답/θ는유지한다.
- R4(NFR-10): metadata/ID연결/보류·추론전계획을MLflow/Trace/Issue·E/F/SQLite/bundle에남긴다.
  새모델/오디오추론/학습/정답생성/운영catalog변경0,후속실험은소비된8개의사후개발역할이다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 원문3곡을주면점수없이공식Music/Apple응답과실패를보존하고ID중복/가수·버전불일치를분리한다 | R1,R2 | 합성 I/O·E2E network |
| AC-2 | 검증metadata를주면동일ID locale·album/duration/ATV·공개성검사와보류를기록하고새ID/고정2창·기존810참조불변/재사용·변조를검증한다 | R2,R3 | 합성 I/O·E2E |
| AC-3 | 게시/복원하면추론0·계획Trace/Issue·부모16run9Dataset12Issue/원본/보호199불변·재게시0/F·SQLite/bundle을확인한다 | R4 | E2E native |

미결 사항: 없음. 출처/곡정체가모호하면후보를보류하며사람판정을추측하지않는다.
범위 밖: 실제embedding추론/모델학습·query/서비스정책/운영catalog·020/021·독립95%검증.

## 검증 기록
2026-11-25(KST). ruff/format check/mypy76 통과.
unit816 passed, integration170 passed, 전체986 passed/8 deselected.
3329 Stmts/0 Miss/682 Branch/0 BrPart/100%.
e2e7 passed/1 skipped(기본 PANNs checkpoint 없음)/986 deselected.
실제DBsource행0·8000/3000/8099free 확인 후 격리e2e.
3곡metadata ready/408곡816행사전계획·audio_access미검증·실제추론0.
새model/query/ref추론/학습/threshold보정0,원문/405곡810기존참조/θ불변.
목적성개발진단이며운영/전체47/독립95%평가가아니다. UI/API/제품DB/프론트변경없음/새화면검증대상없음.
범위638cd62..a2c5db0,최종문서commit은에이전트보고서/close receipt.

| AC | 실제 실행 증거 | 결과 |
|---|---|---|
| AC-1 | 065-discovery-control.py / 실제prepare | 공식Music/Apple3곡metadata응답/request/status/SHA·다른가수/버전/앨범거절 |
| AC-2 | 065-plan-control.py / 실제compare | 동일ID/ATV/앨범/길이·strict2/held1보존·이중언어정확결합3ready·408/816사전계획·810행불변·재사용/변조거절 |
| AC-3 | 065-publication-check.py / backup.py / close.py | 추론0/Dataset0·metadataTrace3+요약/Issue·부모16/9/12·2563/199SHA불변·재게시0/F/SQLite/bundle |

