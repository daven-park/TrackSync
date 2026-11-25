---
id: "064"
title: 봉인된 거절 사례의 카탈로그·음성 유형 진단
status: In Progress
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["063"]
---

사용자가063의8개를봉인했다. 062의47개모두거절을정확도100%로해석하지않고,
사람판정으로catalog coverage/비가창/검색실패를분리한다.

- R1(FR-15,NFR-10): packet·seal·latest review·attestation을검증하고원문과벡터/조건/모든062점수를새root에고정한다.
- R2(FR-15): 원문strict와승인된동일providerID의정확alias파생해석을구분하고,
  고정θ/전체순위를사람정답에대조해known/outside/토크/BGM·미확정과수락/거절을분리한다.
  known0·수락0의정밀도/곡검색정확도를100%로표시하지않는다.
- R3(NFR-10): 새human-gold Dataset8/recorded진단Trace8+요약/Issue·원본pendingDataset/부모15run8Dataset11Issue·E/F/SQLite/bundle을보존한다.
  목적성개발진단이며독립정밀도/전체47분포추정으로표시하지않는다. 새모델추론/학습/참조추론/임계값보정0이다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 사람봉인을주면같은packet/내용/attestation·시간순서를검증하고누락/변조/불완전·예측노출을거절하며원본을고정한다 | R1 | 합성 I/O·E2E |
| AC-2 | 저장점수와봉인정답을대조하면원문보존/동일ID규칙·known0/수락0null·음성유형/선정역할별조건부거절·보정없음/서비스게이트차단·재사용/변조를검증한다 | R2 | 합성 I/O·E2E |
| AC-3 | 게시/복원하면새goldDataset8·원래pending빈정답·Trace/Issue·부모/원본/보호199불변·재게시0·E/F/SQLite/bundle을확인한다 | R3 | E2E native |

미결 사항: 없음. 새catalog확장/모델/자료선정개선은별도후속스펙이다.
범위 밖: 새오디오/모델추론·학습·참조·임계값보정·020/021·제품UI/API/DB·독립95%승인.

## 검증 기록
미실행.
