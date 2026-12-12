---
id: "062"
title: 고정 후보의 새 방송 수락 표본 검수 준비
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["061"]
---

061 개발 후보는 관측9/9지만 host 분리9/11이다. 아직 새 후보의 독립 정답이 없다.
prepare_057.timelines는 catalog와 일치하는 공개 제목을 골라 새 정밀도 모집단으로 재사용할 수 없다.
사람 검수 부담을 줄이되 문제 사례만 뽑는 편향을 피하는 고정 프레임·수락 무작위 표본을 준비한다.

- R1(FR-15): 새 점수/정답 전에 061 조건과 선정 규칙을 잠근다. 제외12영상/3host, 사전 정의8host,
  host당 첫 적격1영상, 공개 타임라인 모든 구간에서 catalog와 무관한 최대16개20초 창을 뽑는다.
- R2(FR-15,NFR-01): 동일405곡/810참조·모델·float32/seed33/batch1·cosine·θ를 유지해 새 query만 추론한다.
  GTX1080/480초 이내 재개 단위, 원본 순위/수락/실패/성능·코드SHA를 남기고 임시 오디오는 즉시 정리한다.
- R3(FR-15): 모든 시도 완료 뒤 고정 수락 프레임에서 사전에 명시한 무복원 무작위 표본을 한 번 뽑는다.
  유한 프레임 정밀도95%의 단측95% 검증용 무오류 표본 크기를 계산하고 첫 최대8개를 예측 없는 검수 화면에 제공한다.
  오답/미확정이 나오면 이 무오류 성공 계획은 중단하며 전체 표본 봉인 전 성공을 주장하지 않는다.
- R4(NFR-10): source/모델/참조/정책/표본/수집실패를 MLflow Trace·Issue/검수 전 Dataset·E/F/SQLite/bundle에 보존한다.
  기존 정답/소비한 개발셋은 그대로 두고 새 검수 전 자료를 정답/서비스승인으로 표시하지 않는다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 고정 규칙과 공개 metadata를 주면 제외 host/영상·중복을 거절하고 catalog 제목/점수와 무관한 새 프레임과 SHA를 잠근다 | R1 | 합성 I/O·E2E |
| AC-2 | 고정 프레임을 추론하면 모든 시도/실패·원시벡터/순위/수락과 실행SHA를 남기며 재개/변조거절·임시 오디오0을 확인한다 | R2 | 합성 I/O·E2E |
| AC-3 | 완료된 수락 프레임을 주면 전수에 동일한 추출 기회를 주는 무복원 표본/표본크기를 고정하고 첫8개 이하를 예측 없이 저장·봉인할 수 있다 | R3 | 합성 I/O·E2E·화면 |
| AC-4 | 게시/복원하면 새 검수 전 Dataset과 Trace/Issue·부모/원본/보호 불변·재게시0·E/F/SQLite/bundle을 확인한다 | R4 | E2E native |

미결 사항: 없음. 사람 검수 자체와 후속 평가는 다음 단계다.
범위 밖: 모델학습/새참조/카탈로그확장/임계값재보정/전체 서비스95% 승인/020·021.

## 검증 기록
2026-11-24. ruff/format check/mypy76 통과.
unit816 passed, integration170 passed, 전체986 passed/8 deselected.
3329 Stmts/0 Miss/682 Branch/0 BrPart/100%.
e2e7 passed/1 skipped(기본 PANNs checkpoint 없음)/986 deselected.
실제DBsource행0·8000/3000/8099free 후 격리e2e.
새query 성공47/실패0, 자동수락0, 사람정답0.
수락0이면정밀도정의불가/실제수락검수0이며합성UI8로검증했다.
source metadata는 실제가창자 독립성/전체서비스 대표성을 증명하지 않는다.
UI/API/제품DB/프론트 변경없음. 스크립트제어I/O는pytest986과별도다.

| AC | 실제 실행 증거 | 결과 |
|---|---|---|
| AC-1 | 062-frame-control.py / 실제 discovery8host·prepare | catalog독립, 제외12/3, 중복0, 47창4채널, 재사용/변조거절 |
| AC-2 | 062-inference-control.py / 실제 GTX1080 전체47·sample ranking재현 | 동일cosine/고정threshold·terminal실패/재개/변조·062-replay-control.py·원시벡터/순위·임시audio0 |
| AC-3 | 062-sample-control.py / 062-seal-control.py / 실제sample / Orca합성UI | N1..500 exact최소n·SRS·블라인드8·미검수거절/합성봉인재로드·truthful protocol·light/dark375/1440·console0 |
| AC-4 | publication-check.py / backup.py / close.py | Trace47+요약/Issue·미검수Dataset조건부·부모13/7/9·2157/199SHA불변·재게시0/F/SQLite/bundle |

