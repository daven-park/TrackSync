---
id: "060"
title: 새 참조의 개발 보정후보와 방송인별 안정성 분석
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["059"]
---

059는정답1위5/5이나고정정책채움1/5였다. 사용자지시에따라새자료검증전에보정후보를검토한다.
054와058은모두소비한자료다. 이번분석은독립평가가아니라명시적개발보정이며원래수치/정답/정책은유지한다.

- R1(FR-15): 059의완료된405곡/810참조와054·058의24개query/원문을고정한다.
  기존054의strict7known/metadata8known을분리하고새058의5known과모든outside/토크를그대로보존한다.
- R2(FR-15): 같은참조로기존query를재순위화하며058의059결과를재현한다.
  모델학습/새임베딩추론/참조교체/새사람정답은0이다.
- R3(FR-15,NFR-10): 기존calibration_frontier의목표정밀도0.95·정답수/오답수/엄격성우선규칙을사용한다.
  주후보는pooled strict24개이며metadata/코호트별후보는민감도진단이다. 사후더좋은뷰로주후보를바꾸지않는다.
- R4(FR-15,NFR-10): 유람3방송을한host그룹으로묶어총3개metadata host그룹holdout을계산한다.
  raw/cosine/margin의단조정책지배사례·순위/고정정책/후보·원문/metadata충돌의영향을저장한다.
  host는metadata대리그룹이며음성독립성·95%통계승인이라고부르지않는다.
- R5(NFR-10): 후보가라벨해석에의존해달라지면해당사례만후속검수대상으로제안한다.
  원문outside를자동변경하지않고서비스승인/020·021반영을하지않는다.
- R6(NFR-01,NFR-10): 새MLflow run/Trace·Issue/기존두정답Dataset연결과E/F·SQLite/bundle을남기고부모를보존한다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 고정된054/058/059를읽으면중복없는24개·동일catalog/참조·원문/기존metadata해석·3host그룹을동결하고변조/재사용을검증한다 | R1 | E2E·합성 I/O |
| AC-2 | 잠근계산식과기존24query로재순위화/보정을실행하면원문과metadata뷰를분리하고주후보우선/그룹분리·빈수락/지배/라벨민감도를재현한다 | R2,R3,R4,R5 | E2E·합성 I/O |
| AC-3 | 결과를게시/백업하면새run·Trace/Issue·새Dataset0와기존11run/7Dataset/7Issue·원본/보호199·재게시0/SQLite/bundle을확인한다 | R6 | E2E native |

미결 사항: 없음.
주후보선정규칙과원래판정을여기서미리정한다. 조건부후속검수제안은새정답이아니며사람의판정이필요하면그작업만준비해요청한다.
UI/API/제품DB/020·021·새모델/카탈로그확장·새미사용test·서비스정책변경은범위밖이다.

## 검증 기록
2026-11-24. 정의/계획/구현 831d757..8419727;최종문서커밋은에이전트보고서에추가한다.
ruff check/format check/mypy76 통과. unit816 passed/integration170 passed.
전체986 passed/8 deselected,3329Stmts/0Miss/682Branch/0BrPart/100%.
e2e7 passed/1 skipped(기본PANNs checkpoint없음)/986 deselected.
e2e전8000/3000/8099free·실제DB source행0,격리테스트. UI/API/제품DB/프론트변경없음·화면검증대상없음.
소비24개/3metadata host·405ID/810행·원문/기존metadata해석동결,새모델/query/참조추론/모델학습0.
059fresh12순위/점수재현오차raw0/cosine0,host train/held누수0·재사용/변조거절.
strict pooled주후보θ0.9096282124519348/채움1/12,
metadata보조θ0.5815728306770325/채움9/13·수락9/9,host분리정밀도9/11(81.8%).
임계값보정은개발자료에서실행했으며원래정답/정책/과거결과는불변,서비스승인/독립평가false.
라벨정책에영향을주는踊り子/odoriko 동일providerID 충돌1개를점수없는제안으로저장했고사용자정책결정을요청했다.
MLflow 543c1803e70d4b8995c28d78544137e5,Trace24+요약/Issue·sourceDataset2/새Dataset0.
부모11run/7Dataset/7Issue·원본2039/보호199불변·재게시추가run/Dataset0.
F 186SHA·SQLiteintegrityok/34전체runs;최종bundle/문서복사SHA는close.py.

| AC | 실행 증거 | 결과 |
|---|---|---|
| AC-1 | 060-prepare-control.py / 실제prepare | 24개중복거절·405ID/810행동일·원문/metadata/3host·SHA/shape/재사용·변조거절 |
| AC-2 | 060-analysis-control.py / 실제evaluate / 060-replay.py | strict주후보고정·빈수락/미확정/뷰·host누수0,원문24불변/fresh059오차0·제안1/예측0·재사용·출력변조거절 |
| AC-3 | publication-check.py / backup.py / close.py | Trace24+요약/Issue·새Dataset0/부모11run7Dataset7Issue·2039/199SHA불변·재게시0/F·SQLite/bundle |
