---
id: "049"
title: 사용자 확인 곡 정체의 별도 사후 진단
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, FR-16, NFR-10]
depends_on: ["047", "048"]
---

# 049 사용자 확인 곡 정체의 별도 사후 진단

사용자가 “맞아 두개는 해당 노래들이야”라고 답해047의 Noting→Nothing, senorita→Señorita 의미를 확인했다.
원문 질문맥락/답변/기록시각/제안SHA/최초결과SHA를 identity-audit의 새 confirmation 파일에 이미 보존했다.
확인은 최초 결과를 본 뒤 이뤄졌으므로 최초 test를 다시 채점하거나 독립성능으로 교체하지 않는다.

- R1(FR-16): 확인증거·원본·제안의 SHA/실제곡ID/원문을 검증하고 새파일로만 정체 매핑과 사후 진단을 추가한다.
- R2(FR-15,NFR-10): 원래 저장된 전체 순위와 수락 결정을 읽어 정체 해석만 바꾼 진단을 계산한다.
  기존known/사후확인known/여전히목록밖선언을 구분하고 모든 분모·미확정·0분모null을 보존한다.
- R3(NFR-10): 별도 MLflow run/Dataset/recorded_output Trace/Issue에 계보와 post-test 한계를 명시하고
  기존047 primary run/Dataset·046준비Dataset·원본라벨/결과/lock/receipt를 변경하지 않는다.
- R4(FR-16): 원본불변/재실행미변경/변조거절과 E/F백업·Git bundle·검증 근거를 남긴다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 명시적 확인을 읽으면 질문/원문답변/시각/제안·결과SHA가 검증되고 누락/불일치/중복/잘못된곡ID를 거절 | R1 | 합성 I/O/실자료 |
| AC-2 | 저장 순위·수락만 사용하면 원래known과확인known을 분리해 순위/수락/정확수락/거절/분모를 계산하고 재추론0 | R2 | 합성 I/O/실자료 |
| AC-3 | 재실행/변조시 기존진단을 검증해 재사용하거나 거절하고 보호원본199개SHA는 동일 | R1,R4 | 합성 I/O/실자료 |
| AC-4 | MLflow게시시 별도 post-test run/Dataset5/Trace5+readiness/Issue를 만들고 원래run/Dataset내용과준비Dataset은 불변 | R3 | 실제로컬 MLflow I/O |
| AC-5 | 완료시 사후진단·원본수치·한계·E/F SQLite온라인백업/아티팩트/Git bundle을 검증해 보존 | R4 | 실자료/문서 |

미결 사항: 없음.
범위: 기존047/048 HANDOFF의 확인후 절차만 수행한다. 앱API/DB/UI/카탈로그/모델/임계값/020·021은 변경하지 않는다.

## 검증 기록
2026-11-24, 구현전 f0f3a9d..70ada1e의 고정7단계를 통과했다.
ruff check/377files format/mypy67 source files → unit637 passed → integration170 passed →
전체807 passed,7 deselected(2890 Stmts/0 Miss/572 Branch/0 BrPart/100%) →
e2e6 passed,1 skipped,807 deselected. skip은 기본경로 PANNs checkpoint 부재다.
실험 control2함수/11거절·점수값독립·재사용무변경과 실제로컬 MLflow 검증은 별도로 수행했다.

| AC | 실행 근거 | 결과 |
|---|---|---|
| AC-1 | 049-control.py 첫함수/실제confirmation SHA | source/누락/중복/ID·원문/미확인/SHA/부분순위 거절 |
| AC-2 | control 두번째함수/diagnostic.json | 원래known1+확인2 분리·순위·기존수락·분모/null·재추론0 |
| AC-3 | 합성변조/재사용/실제2회실행/원본199SHA | 원본/진단변조거절·같은파일재사용·원본불변 |
| AC-4 | 049-mlflow-check.py/새Dataset5·Trace5+readiness·Issue | 별도post-test·부모run/Issue/Dataset/준비Dataset불변·재실행새run0 |
| AC-5 | 049-backup.py/json,보고서/마감receipt | F2278파일SHA·SQLiteintegrityok/25runs·확인증거/최종Gitbundle |

계약/설계대조: 새로운 모델/도메인/앱API/DB/UI는 추가하지 않고 기존 rank_metrics와 저장순위·결정만 재사용했다.
원래 strict 결과/봉인/정답/임계값/전체순위·수락은 불변이며 후속분모를 최초 독립성능으로 바꾸지 않았다.
소스금지타입/도메인→웹의존/단일구현추상화 추가 없음. source line+branch100%를 유지했다.
브라우저 확인은 UI변경이 없어 대상이 아니다. 실제음악 재청취/전체SEG/운영분포 성능은 확인하지 않았다.
첫 게시 시도는 서식검사 실패 뒤 게시가 진행되어 삭제 없이 별도 보존/중복 표시했고 최종본은 검사 후 게시했다.
최종본 재실행/부모불변을 확인했다. 전체 원문 수치/AC·태스크·결정·한계는 `.agent-reports/049.md`.
자세한 결과는[REPORT.md](REPORT.md), 서비스 검증의 남은 경계는[HANDOFF.md](HANDOFF.md).
