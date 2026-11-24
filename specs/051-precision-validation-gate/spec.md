---
id: "051"
title: 정밀도95%의 불확실성과 독립성 검증 게이트
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, FR-16, NFR-10]
depends_on: ["049", "050"]
---

# 051 정밀도95%의 불확실성과 독립성 검증 게이트

사용자가자동채움정밀도95%를목표로선택했다. 049의수락1/1은사후·소비된자료라새독립검증근거가아니다.
점추정만으로합격시키지않고정확이항단측검정과정답독립성/영상분리/조건잠금/표본계획을함께검사한다.

- R1(FR-15,NFR-10): 목표p0=0.95,신뢰수준0.95(alpha0.05)의고정표본단측정확이항검정을구현한다.
  정답/오답/미확정은수락표본의개별case에서계산하고표본0/미확정/확률오류를처리한다.
- R2(FR-16): test역할/소비여부/보정·개발영상중복/조건잠금/블라인드봉인/확률표집·독립성·고정표본·provenance선언을검사한다.
  조건미충족은차단이유를모두반환하며선언검사가실제청취/독립성의증명이라고표현하지않는다.
- R3(NFR-10): 049의기존수락자료로차단시연을별도저장하고1/1·95%라는숫자로통과하지못함을검증한다.
- R4(FR-16): 재사용/변조/입력SHA·검증결과/후속절차와백업을보존한다. 원래평가와봉인은유지한다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 정확이항 tail을계산하면직접조합식과일치하고59/59와58/58경계·오류있는표본·잘못된카운트/확률을처리 | R1 | unit |
| AC-2 | 수락case를집계하면정답/오답/미확정·분모가맞고잘못된case ID/라벨·catalog ID를거절/차단 | R1,R2 | unit |
| AC-3 | 독립test전제중하나라도빠지거나소비·영상중복·미봉인·샘플0·불확실성미달이면차단하고좋은숫자만으로pass하지않음 | R2 | unit |
| AC-4 | 실제049를입력하면1/1이지만사후/소비/블라인드·표집/독립성및통계조건으로차단하고재사용무변경·변조거절 | R3,R4 | 실제/합성 I/O |
| AC-5 | 완료시원본/095목표·방법·코드/입력·출력SHA와F백업·후속새보정자료준비조건을보존 | R4 | 실자료/문서 |

미결 사항: 없음.
모델/참조/수락threshold/020·021·배포는변경하지않는다. 정밀도게이트가통과해도service_approved는항상false다.
전체SEG/채움률/운영품질의종합승인은별도다. 새독립정답을만들거나원래test를재명명하지않는다.

## 검증 기록
2026-11-24, 구현전b007cc3..7bd9645의고정7단계를통과했다.
ruff/format/mypy69 source files → unit698 passed → integration170 passed →
전체868 passed,7 deselected(3051Stmts/0Miss/602Branch/0BrPart/100%) → e2e6 passed,1 skipped,868 deselected.
skip은기본경로PANNs checkpoint부재다.

| AC | 실제근거 | 결과 |
|---|---|---|
| AC-1 | exact_binomial_tail unit17parameter | 직접조합식일치·경계/오류입력·0표본/오류희소 |
| AC-2 | precision_gate unit31parameter | case분자/분모/미확정·정체ID/중복검증 |
| AC-3 | 같은31parameter | 사후·소비·영상중복/반복창·각선언미충족·좋은숫자도차단 |
| AC-4 | 051-control.py/실제gate.json | 사후1/1차단·0수락차단·입출력변조거절·재사용무변경 |
| AC-5 | 051-backup.py/json/최종마감 | F4SHA·원본199불변·목표·원문/코드/입력·출력계보/Gitbundle |

새순수모듈116Stmts/22Branch 전부100%,strictmypy통과. 기존모델/임계값/정답/MLflow기록은바꾸지않았다.
통계가정과선언검증의한계를명시했고precision_gate_passed와service_approved를분리했다.
앱API/DB/UI변경없어브라우저검증은대상아니다. 실제청취/독립성/전체SEG/운영분포는증명하지않았다.
새추론/새test평가/새라벨0회. 전체원문표와태스크/AC/결정/한계는 `.agent-reports/051.md`.
결과는[REPORT.md](REPORT.md),다음준비작업은[HANDOFF.md](HANDOFF.md).
