---
id: "063"
title: 전체 거절 프레임의 최소 진단 검수 준비
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["062"]
---

062 고정 후보는 새47개를 모두 거절했다. 정답이 없어 catalog coverage/거절 오류/가창 여부를 구분할 수 없다.
새 모델/참조/임계값을 바꾸기 전에 사람이 실제로 들은 최소 자료를 확보한다.

- R1(FR-15): 동결47개/4source에서 source마다 최고점 거절1개와 나머지 중seed고정 무작위1개를 고른다.
  총8개를점수순서와분리해섞고 선정사유/원본SHA를잠근다. 새 추론0·새정답0이며 개발진단 역할이다.
- R2(FR-15,NFR-01): 예측/점수/공개곡명hint없는20초 검수packet·동일ID provider alias검색을 준비한다.
  직접가창과재생/BGM·토크·불확실을구분하도록안내하고 저장·봉인·재개를확인한다.
- R3(NFR-10): 검수전Dataset8/Trace8+요약/Issue·부모14run/7Dataset/10Issue·원본/보호199SHA·E/F/SQLite/bundle을보존한다.
  사람봉인전expected labels는비우고진단8개를독립정밀도/운영전체95%추정으로해석하지않는다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 게시된062전체거절47개를주면4source각2개·최고점/무작위가구분되고고정8개/원시벡터/원본SHA를보존하며재사용·변조를검증한다 | R1 | 합성 I/O·E2E |
| AC-2 | 준비packet을열면예측/점수없는iframe·catalog검색/직접가창안내·저장/봉인검증/재개를확인한다 | R2 | 합성 I/O·E2E·화면 |
| AC-3 | 게시/복원하면새검수전Dataset8/expectations0·Trace/Issue·부모/원본/보호불변·재게시0·E/F/SQLite/bundle을확인한다 | R3 | E2E native |

미결 사항: 없음. 실제청취와사람봉인은사용자가한다.
범위 밖: 새모델/오디오추론·학습/참조/카탈로그확장/임계값보정/독립성능추정/020·021/제품UI/API.

## 검증 기록
2026-11-25(KST). ruff/format check/mypy76 통과.
unit816 passed, integration170 passed, 전체986 passed/8 deselected.
3329 Stmts/0 Miss/682 Branch/0 BrPart/100%.
e2e7 passed/1 skipped(기본 PANNs checkpoint 없음)/986 deselected.
실제DBsource행0·8000/3000/8099free 확인 후 격리e2e.
실제 검수packet8·0/8·iframe/직접가창 안내·light/dark375/1440·console0 확인.
새model/query/ref추론/새human labels0,기존8query재사용·405/810/θ보존.
목적성개발진단이며독립정밀도/운영95%평가는아니다.
범위175c73c..c83605d,최종문서commit은에이전트보고서/close receipt.

| AC | 실제 실행 증거 | 결과 |
|---|---|---|
| AC-1 | 063-control.py / 실제prepare·validate | 4source각2·최고거절4/무작위4·중복/수락거절·원시벡터8/원본SHA·재사용/변조거절 |
| AC-2 | 063-control.py / 기존062-seal-control / 실제HTTP·OrcaUI | 예측/점수노출0·직접가창안내·실제0/8·미검수봉인422·iframe/light/dark375/1440·console0 |
| AC-3 | 063-publication-check.py / backup.py / close.py | Dataset8빈정답·Trace8+요약/Issue·부모14/7/10·2437/199SHA불변·재게시0·최초producer artifact보존/F·SQLite/bundle |

