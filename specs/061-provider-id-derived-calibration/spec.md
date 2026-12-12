---
id: "061"
title: 승인된 제공자 ID 규칙의 파생 보정과 검증 조건 고정
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["060"]
---

사용자가“같은 id면 같은 곡이니까 동일한거야”라고동일ID규칙을승인했다.
060의원문우선분석/기존판정은보존하고이규칙을적용한새파생해석을주기준으로검토한다.

- R1(FR-15): 사용자결정과060의24개/동결catalog·provider metadata를검증한다.
  제공자namespace 안의동일trackID와유일한완전제목/가수alias로확인된목록밖선언만catalog-known으로연결한다.
  모든대상에같은규칙을적용하고불일치ID·모호·다른버전/가수·미확정은추측하지않는다.
- R2(FR-15,NFR-10): 원문span/strict·기존metadata/과거결과·catalog·참조·숫자점수/순위는보존한다.
  파생identity와그에따른정답순위/분모만새root에기록한다. 새사람정답/모델학습/오디오추론은0이다.
- R3(FR-15,NFR-10): 기존목표관측정밀도95%·frontier우선규칙을새파생24개에적용하고
  3metadata-host분리/원래060재현·고정정책·보정후보를구분해저장한다.
- R4(FR-15,NFR-10): 선택후보의참조/모델plan·cosine/20초·threshold/개발source를새검증조건에동결한다.
  경험적보정/라벨해석선택을독립성능/서비스95%승인으로표시하지않으며새방송검증은후속스펙이다.
- R5(NFR-01,NFR-10): 새MLflow run/파생identity·보정Trace/Issue와sourceDataset계보·E/F/SQLite/bundle을남긴다.
  기존12run/7Dataset/8Issue·원본/보호199·재게시0을확인한다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 승인결정/동결제공자자료를주면동일ID의유일한alias만파생연결하고ID불일치/모호/버전·다른가수는거절하거나원문을유지하며원본24를바꾸지않는다 | R1,R2 | 합성 I/O·E2E |
| AC-2 | 파생24개를보정하면060원래뷰를재현하고주기준을명시하며host누수0·새검증조건/receipt·재사용/변조거절을확인한다 | R3,R4 | 합성 I/O·E2E |
| AC-3 | 기록/백업하면새Dataset0·부모12/7/8/원본/보호SHA·Trace/Issue·재게시0/F·SQLite/bundle을확인한다 | R5 | E2E native |

미결 사항: 없음. 라벨정책결정은E:/TrackSync/experiments/decisions/061-catalog-membership-policy-accepted.json에별도보존했다.
020/021·제품UI/API/DB·새모델/카탈로그확장·새독립test/서비스정책적용은범위밖이다.

## 검증 기록
2026-11-24. ruff/format check/mypy76 통과.
unit816 passed, integration170 passed, 전체986 passed/8 deselected.
3329 Stmts/0 Miss/682 Branch/0 BrPart/100%.
e2e7 passed/1 skipped(기본 PANNs checkpoint 없음)/986 deselected.
실제 DB source행0, 8000/3000/8099 free 확인 후 격리 e2e를 실행했다.
UI/API/제품 DB/프론트 변경 없음. 별도 화면 검증 대상 없음.
개발 파생 결과와 서비스 승인을 구분했다. 새 모델/query/참조 추론·새 사람 정답은 모두0.
task 구현 범위 b42dd80..6be81f9, 최종 검증 문서 커밋은 에이전트 보고서/close receipt에 기록한다.

| AC | 실행 증거 | 결과 |
|---|---|---|
| AC-1 | 061-derive-control.py / 실제 derive | 동일 ID·다른 ID 거절, 모호/버전/가수 거절, 모델 오답과 독립 연결, 5개 중 1개 연결, 원문/순위 불변, 재사용/변조 거절 |
| AC-2 | 061-evaluation-control.py / 실제 evaluate | 060 원래 결과 재현, 파생 주후보, host 누수 0, 후보/배제목록 잠금, 원문/점수 불변, 재사용/변조 거절 |
| AC-3 | 061-publication-check.py / backup.py / close.py | Trace24+요약/Issue, 새 Dataset0, 부모12/7/8·원본2126/보호199 불변, 재게시0, F/SQLite/bundle |

