---
id: "067"
title: 동일 제공자 ID 공식 Music 접근 복구와 개발 비교
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["066"]
---

066은 Dried Flower 접근 실패로 408곡 비교를 실행하지 못했다. 실패 기록을 보존하는 별도 조건에서,
점수를 보지 않고 발견한 공식 Music b7ewo5CIkM8을 같은 Apple ID1534620183의 원본 single로 검증한다.

- R1(FR-15,NFR-10): Apple locale/title/artist/album/duration와 공식 ATV/public/channel 근거로 새 source를 잠근다.
  불일치면 보류하며 원래 066을 덮어쓰지 않는다. 기존 성공 두 source 행과 NPZ4벡터는 그대로 재사용한다.
- R2(FR-15,NFR-01): 실행 환경 잠금 후 재사용 메타데이터에 원래 SHA/실행/계획 계보를 남긴다.
  새 Music source의 고정 20초 두 창만 GTX1080 float32/seed33/batch1로 추출한다. 실패는 terminal이며 audio를 정리한다.
- R3(FR-15,NFR-10): 전체 성공할 때만 기존 compare_066.compare(newroot)를 사용해 810행 불변의 408곡816행을 만든다.
  봉인8query/θ고정/원문 outside와 파생 membership을 구분한다. 새 모델 호출2와 재사용4를 구분한다.
- R4(NFR-10): MLflow Trace/Issue·Dataset0·원본/부모/보호자료 불변·E/F/SQLite/git bundle과 후속 handoff를 보존한다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 새 metadata를 주면 같은 ID 원본만 자격화하고 기존 두 source 행/NPZ 동일성 및 새 조건 변조 거절을 확인한다 | R1 | 합성 I/O·실제 metadata E2E |
| AC-2 | GPU 실행하면 환경 잠금 후 원래4벡터의 계보를 보존하고 새2벡터/실패와 임시audio0을 확인한다 | R2 | 합성 I/O·GTX1080 E2E |
| AC-3 | 전체 결과를 주면 부분실패 비교 금지 또는 810행 불변/408·816/8query 고정 비교와 개발 게이트 차단을 확인한다 | R3 | 합성 I/O·E2E |
| AC-4 | 게시/복원하면 부모18run/9Dataset/14Issue와 원본/보호199를 보존하고 Trace/Issue·재게시0·백업 SHA를 확인한다 | R4 | native E2E |

미결 사항: 없음. 실제 접근·정체 확인 불가이면 실패를 보존하고 필요한 구체적 자료만 요청한다.
범위 밖: 학습·query재추론·θ보정·020/021·서비스 정책/운영catalog·독립95% 인증.

## 검증 기록
2026-11-25(KST). 정의/계획/구현 bb40202..62cffae; 최종문서commit은에이전트보고서/close receipt.
ruff/format check/mypy76, unit816 passed/integration170 passed.
전체986 passed/8 deselected,3329Stmts/0Miss/682Branch/0BrPart/100%.
e2e7 passed/1 skipped(기본PANNs checkpoint없음)/986 deselected.
실제DBsource0·8000/3000/8099free 확인 후 격리e2e.
UI/API/제품DB/프론트변경없음·새화면검증대상없음. scripts제어I/O는pytest986개coverage와별도다.
408곡816행 완성·기존810행 동일. 봉인8query 고정θ개발 비교: 노래3 중1정확채움(33.3%), 정답순위17/337/1, 비가창0/5오채움, 정밀도1/1은 독립95%근거아님. 새참조추론2/재사용4/query0/학습0/서비스승인false.

| AC | 실제 실행 증거 | 결과 |
|---|---|---|
| AC-1 | 067-prepare-control.py / 실제 metadata | sameID1534620183·4negative controls·기존source2동일·manifest변조거절 |
| AC-2 | 067-reuse-control.py / 067-T2-actual.json / GPU log | 재사용4byte동일·계보변조거절·새추론2성공·3source/임시audio0 |
| AC-3 | 067-comparison-control.py / comparison.json | old810행·8query/원문불변·405재현·408/816·1/3채움·재사용/변조거절·개발gatefalse |
| AC-4 | publication-check / backup / close | Trace3+8+요약/Issue·Dataset0·부모18/9/14·2788/199불변·재게시0·F125SHA/SQLite41run/bundle |

