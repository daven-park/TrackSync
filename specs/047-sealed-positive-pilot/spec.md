---
id: "047"
title: 봉인된 새 양성 후보의 고정 조건 독립 평가
status: In Progress
milestone: M4
domains: [REC]
prd: [FR-15, FR-16, NFR-04, NFR-10]
depends_on: ["045", "046"]
---

# 047 봉인된 새 양성 후보의 고정 조건 독립 평가

046의새test5개가봉인됐다. 새정답내용은열지않았다. 045보정용6개는이미본자료로그역할만재사용한다.
모델/405곡/raw제곱유클리드·cosine/보정gap거절규칙을유지해새자료에서검색순위와자동수락을구분한다.

- R1(FR-16,NFR-10): 새봉인/packet/원본선언을bytes/SHA로보존하고test정답은새조건잠금전파싱하지않는다.
  045보정용라벨/그원래packet은따로참조하며정답packet SHA를재작성하지않는다. 045test라벨/결과는재사용하지않는다.
- R2(FR-15,NFR-10): 동일405곡raw reference/model/checkpoint/전처리를재사용검증하고보정용6개만재계산해새lock을만든다.
  기존공식raw거리/동일raw L2cosine·과거cosine threshold0.6362808346748352·gap규칙을바꾸지않는다.
  이미보정거리가겹쳐reject_all이었다는것을숨기거나새test를보고규칙을바꾸지않는다.
- R3(NFR-04): 기존045추출기를재사용해새test5창만GPU추출하고raw/norm·source/decoded SHA·실패/실제시간을보존하고오디오를즉시삭제한다.
- R4(FR-15,NFR-10): 새lock/모든query·입력SHA검증후새test를1회평가하고재실행은같은결과를재사용한다.
  whole20s선언·엄격고정카탈로그매핑·미확정제외·known순위/수락/오수락분모를구분하고0분모는null로남긴다.
- R5(NFR-10): 새MLflow run/Dataset/recorded_output Trace·계보·전체순위/실패·E/F백업과소표본/표본편향한계를기록한다.
  서비스승인·모델훈련·020/021·연속SEG전체정확도는이번스펙의결론으로만들지않는다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 봉인/재사용입력동결시 원래packet·405곡·model/raw/calibration SHA가같고test는opaque로보존하며변조를거절 | R1,R2 | 실자료/합성 I/O |
| AC-2 | 보정6개만읽으면기존결과와같은rank/거절규칙을새조건/코드SHA로잠그고test미파싱을확인 | R2 | 실자료/합성 I/O |
| AC-3 | lock뒤GPU추출시새5창raw/norm·출처·길이·시간·실패·오디오삭제를검증 | R3 | 실제GPU I/O |
| AC-4 | 새test평가시잠금/미완전입력/변조를거절하고1회결과·전체순위·분모·제외를기록하며재실행미채점 | R4 | 실자료/합성 I/O |
| AC-5 | 게시/보존시새human-declared Dataset5개와recorded_output·기존cal계보/준비Dataset불변·E/F SHA·후속필요조건이명확 | R5 | 실자료/문서 |

미결 사항: 없음.
다른모델/거리선택·임계값탐색·새참조추가·서비스품질합격기준은범위밖이다.
두정책의운영점은이번보정gap기준/과거cosine기준으로비대칭이므로수락결과로거리우열을주장하지않는다.

## 검증 기록
미실행.
