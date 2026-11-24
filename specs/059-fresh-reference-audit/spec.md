---
id: "059"
title: 새 방송 실패곡의 참조 감사와 고정 구간 보강 비교
status: In Progress
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["058"]
---

058의 정답 채움은1/5이며 Rain Drop은290위, Yours/Fantastic Baby 일부는 top1 저점수였다.
사용자가 원인 조사→참조 보강→새 독립 검증→서비스 반영 순서로 진행하도록 지시했다.
이번 스펙은 첫 두 단계를 담당한다. 새로운 독립 정답이 필요한 후속 검증은 별도 스펙이다.

- R1(FR-15): 058의 봉인/소비 결과·query와 현재405곡/810참조를 읽기 검증하고,
  known4곡의 원래 제공자ID·출처·추출 구간·유한값/차원·실패 순위를 감사한다.
- R2(FR-15): 실패3곡(Rain Drop/Yours/Fantastic Baby)+대조Heartbreaker를 미리 고정하고
  동일 제공자ID의 locale metadata와 공식 YouTube Music ATV/배포 metadata의 제목·주가수·앨범·길이를 확인한다.
  Music 기본명은 제공자 alias와 정확히 일치하며 표시명의 정확한 반복만 별도 기록해 허용한다.
  metadata로 통과한 후보 중 길이차·videoID 순서로 하나를 선택한다. 후보/거절 이유·응답 원문/SHA를 보존한다.
- R3(FR-15): 동일 CLEWS/GTX1080·float32/seed33/batch1로 선택된 곡마다 두20초 구간(duration/3±10,2duration/3±10)만 추론한다.
  동일405ID/810행에서 해당8행만 교체하고 나머지401곡/802행을 바이트 단위로 보존한다.
- R4(FR-15,NFR-10): 058의12query/원문 정답을 재사용해 baseline 순위를 재현하고 고정cosine≥0.6007872819900513의
  정답 채움·정밀도·순위·방송별·outside/토크 수락과 곡별 개선/회귀를 비교한다. threshold 피팅/학습/새query 추론은 없다.
- R5(NFR-01,NFR-10): 모든 결과는 사후 개발 비교로 기록하고, 소비된12개를 새 독립 테스트로 계산하지 않는다.
  새MLflow run/참조Trace·비교Trace/Issue와 코드·입력SHA/E-F·SQLite·bundle을 남기며 기존 기록을 보존한다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 058 고정 결과를 읽으면 원문/순위/소비표시와 원래4곡의 제공자·참조 구간/벡터를 검증하고 입력 변조를 거절한다 | R1 | 합성/실자료 I/O |
| AC-2 | 동일 제공자ID metadata와Music 후보가 주어지면 엄격한 신원/버전 검사를 수행하고 결정적 후보·두 구간을 추론 전에 고정한다 | R2 | 합성/실제 metadata I/O |
| AC-3 | 사전잠금 뒤8참조만 추론하고 cleanup/길이·shape/SHA·재개0 및401곡802행 불변을 검증한다 | R3 | 실제GPU I/O |
| AC-4 | 같은12query로 baseline을 재현하고 고정 정책의 개선/회귀를 모두 저장하며 원문outside·개발 역할·재사용/변조 거절을 유지한다 | R4,R5 | 합성/실자료 I/O |
| AC-5 | 새run/Trace·Issue·F백업을 남기고 기존10run/7Dataset/6Issue·원본/보호199·재게시0/SQLite/bundle을 검증한다 | R5 | native/실자료 I/O |

전송실패 후 별도 완료조건/검증된부분 재사용은 [RECOVERY.md](RECOVERY.md)의 추가 계약을 따른다.

미결 사항: 없음.
선택 곡은058 결과에 근거한 사후 선택이며, 새 음원/구간 선택 규칙은 새 참조 점수를 보기 전에 고정한다.
Music 신원은 metadata 근거이며 직접 청취/동일 녹음의 음성 검증이라고 부르지 않는다.
후보가 적격하지 않으면 해당 곡은 held로 기록하고 임의 버전으로 대체하지 않는다.
UI/API/제품DB/020·021·모델학습·카탈로그 확장·threshold 재피팅·새 사람 정답 생성은 범위 밖이다.

## 검증 기록
미실행.
