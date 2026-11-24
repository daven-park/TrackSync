---
id: "058"
title: 봉인된 새 방송의 잠금 정책 파일럿 평가
status: In Progress
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["051", "057"]
---

사용자가057의새12개검수를완료했다. 원래packet/봉인/append-only기록을읽기확인했으며
known5/outside3/talk4다. 057의참조·모델·cosine정책을고정한채평가한다.

- R1(FR-15): 단일검수자·12창·직접청취/예측미열람·원문봉인/기록일치를검증하고새root에입력을동결한다.
- R2(FR-15): GTX1080/동일checkpoint·float32/seed33/batch1/동일405ID·810참조로새query12개만추론한다.
  잠금은추론전에끝내고임시오디오를삭제한다. 모델학습·참조교체·창재선정은없다.
- R3(FR-15,NFR-10): cosine≥0.6007872819900513의고정수락/정밀도·정답채움·순위/방송별·라벨별실패를평가한다.
  원문목록밖선언은그대로outside로세고,미확정은제외/별도집계한다. test재보정/새정답생성은없다.
- R4(NFR-01,NFR-10): raw순위는보조진단만하고고정정책결과와구분한다. 051통계/독립성게이트·소규모/단서표집한계를보존한다.
- R5(NFR-10): 새실행·봉인정답Dataset·Trace/Issue·입력/코드SHA·E/F/SQLite/bundle을남기고이전기록을보존한다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 057봉인을검증하면원문/append기록과일치하는12개·원래잠긴정책/참조만새root에동결하고미봉인/변조를거절한다 | R1 | 합성/실자료 I/O |
| AC-2 | 고정점수의합성자료에서outside/미확정/오답/무수락을숨기지않고고정정책/그룹지표·051게이트를재현한다 | R3,R4 | 합성 I/O·기존unit확인 |
| AC-3 | 잠금뒤에12query만GTX1080에서추론하고길이/shape/SHA·cleanup·재개불변을검증해고정정책을적용한다 | R2,R3 | 실제GPU/음원 I/O |
| AC-4 | 새정답Dataset/run/Trace·Issue와소비표시를별도로남기고부모불변/재게시0·F SHA/SQLite/bundle을확인한다 | R5 | native/실자료 I/O |

미결 사항: 없음.
057의metadata host분리/단서표집·2source군집은운영확률표본이나음성독립성확정이아니다.
confidence gate의probability_sampled/independence_attested를true로바꾸거나12창으로95%서비스승인을하지않는다.
UI/API/DB스키마·020/021·모델/카탈로그/threshold변경은범위밖이다.

## 검증 기록
미실행.
