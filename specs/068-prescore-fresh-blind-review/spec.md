---
id: "068"
title: 새 방송 2개의 점수 산출 전 8구간 블라인드 검수 준비
status: In Progress
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["067"]
---

067은 이미 검수한 개발 자료를 보고 참조를 보강했다. 새 조건을 평가하려면 새 방송의 실제 청취가 필요하다.
062의 같이보기/게임/긴 토크 chapter 혼입을 줄이고, 모델 점수 산출 전 작은 8개 묶음을 만든다.

- R1(FR-15,NFR-10): 067의408/816·모델·θ를 고정하고 기존 모든 평가 영상/가창자를 제외한다.
  새 가창자 리코·리제의 공개 노래방 archive를 고정 검색 순서로 찾고 source/거절 근거를 기록한다.
  원래 조건은 native chapter 부족과 게임 서버 혼입으로 보류됐다. 원본을 보존하고
  [source-recovery-contract.md](source-recovery-contract.md)의 별도 조건(리코·시부키)으로 같은 검수 준비를 이어간다.
- R2(FR-15): 공개 named chapter60~900초 중 토크/같이보기/게임 등을 제외하고 source당4개를 고정 seed로 뽑는다.
  catalog 제목/점수 필터0, query/학습0, 정답 추측0. 실제 가창 여부·가창자 독립성은 청취 전 미확인이다.
- R3(FR-15,NFR-01,NFR-10): 8개20초만 기존 iframe/Music검색/봉인 UI로 제공하고 recognition_scored=false로 봉인한다.
  사람 청취 결과 없이 기대 정답을 만들지 않으며 새 Dataset의 expectation은 비워 둔다.
- R4(NFR-10): MLflow pending Dataset/Trace/Issue·원본/부모 불변·E/F/SQLite/git bundle과 실행 가능한 검수 URL을 남긴다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 고정 조건과 공개 metadata를 주면 새2source·8window의 포함/제외/seed·408참조/모델/θ를 동결하고 변조를 거절한다 | R1,R2 | 합성 I/O·실제 metadata E2E |
| AC-2 | 검수 화면을 열면8개/예측0/iframe/Music검색이 동작하고 격리 라벨의 재시작·봉인에 recognition_scored=false를 기록한다 | R3 | 격리 HTTP E2E·화면 확인 |
| AC-3 | 게시/복원하면 pending8/expectation0·Trace8+요약/Issue·부모19run9Dataset15Issue와 보호199 불변·재게시0/백업을 확인한다 | R4 | native E2E |

미결 사항: 없음. 사람의 실제 청취/봉인에서 멈춘다. 적격 새 방송2개를 못 찾으면 발견 기록을 남기고 보고한다.
범위 밖: 정답 생성·추론·학습·θ조정·자동95%승인·020/021·운영catalog/서비스 정책 변경.

## 검증 기록
미실행.
