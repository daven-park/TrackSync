# 059 새 방송 실패곡의 참조 감사와 고정 구간 보강 비교

같은 소비된12개로 비교한 결과, cosine 정답1위는 **3/5 → 5/5**로 개선됐지만
고정 정책의 올바른 자동 채움은 **1/5(20%)로 동일**하다. 새로운 서비스 성능 측정이 아니다.

| 지표 | 058 참조 | 059 완료 조건 |
|---|---:|---:|
| cosine top1 | 3/5(60%) | 5/5(100%) |
| cosine top5 | 4/5(80%) | 5/5(100%) |
| raw top1 | 2/5(40%) | 4/5(80%) |
| raw top5 | 4/5(80%) | 5/5(100%) |
| 올바른 자동 채움 | 1/5(20%) | 1/5(20%) |
| 수락 정밀도 | 1/1(100%) | 1/1(100%) |
| 선언 가창 전체 대비 채움 | 1/8(12.5%) | 1/8(12.5%) |
| 선언 목록 밖 수락 | 0/3 | 0/3 |
| 토크 수락 | 0/4 | 0/4 |

| 구간/정답 | cosine 정답 순위 | 정답 cosine 점수 | 고정 자동 채움 |
|---|---|---|---|
| t50EBm8giwk:0 / Rain Drop | 290 → 1 | 0.094343 → 0.581573 | 거절 |
| t50EBm8giwk:2 / yours | 1 → 1 | 0.364580 → 0.348637 | 거절 |
| U4OU2POzsdA:6 / Fantastic Baby | 1 → 1 | 0.542031 → 0.504787 | 거절 |
| U4OU2POzsdA:8 / Heartbreaker | 1 → 1 | 0.648660 → 0.648660 | 정답 수락 |
| U4OU2POzsdA:10 / Fantastic Baby | 2 → 1 | 0.537384 → 0.600116 | 거절 |

## 근거와 한계

- 원래4곡의8벡터는045 추출parts와 바이트 동일하고 유한값/정상norm이다.
  저장/결합 오류는 발견하지 못했다. 모두30초 프리뷰의[0,20]/[9.9755,29.9755]초로 겹친다.
  프리뷰의 본곡 내 위치는 기록만으로 알 수 없다.
- 실패3곡+정상대조Heartbreaker를 새추론 전에 고정했다. Music 기본명/동일 iTunes trackId US·KR alias,
  주가수·앨범·길이/버전·Music ATV/배포metadata/공개상태를 검사했다.
  Rain Drop의 기본명은 정확히 일치하며 표시명 Rain Drop (Rain Drop)의 정확한 반복만 추가 계약으로 허용했다.
  원문/적용 규칙을 보존했고 직접 청취·동일녹음의 음성 확인이라고 부르지 않았다.
- Music 필터 검색은 네곡 모두빈결과였다. 공개공식음원 페이지에서 후보ID를 발견한 뒤 Music player/추출metadata로 각각 검증했다.
  [Rain Drop](https://music.youtube.com/watch?v=EQzqq0LNlto),
  [Yours](https://music.youtube.com/watch?v=dgZlLjfh6q4),
  [Fantastic Baby](https://music.youtube.com/watch?v=oM4KBLQRCM8).
- 대상곡 선택은058 실패결과에 근거한 사후 선택이다. 새음원/구간 선택은 새query 점수를 보기 전에 끝냈다.
  곡마다본곡1/3·2/3중심20초를 고정하고 모두GTX1080/동일CLEWS/float32/seed33/batch1로 추론했다.
- Heartbreaker 2yOK-KBod6A는metadata는있었으나 Music player UNPLAYABLE이며 전송/재확인도Video unavailable이었다.
  original review-059의부분결과/코드lock/실패를 보존하고 별도review-059-recovered에서held 처리했다.
  다른음원으로 바꾸지 않았다. 따라서이번완료조건은3곡6벡터 교체·대조곡기존참조 유지다.
- 완료6벡터의모델/코드/음원/창·NPZ/SHA를 검증해 새조건에재사용했다. 원래metadata와
  새조건연결/reused표시를 함께 남겼다. 복구의새참조추론0,전체고유새참조6,query재추론/학습/새정답0이다.
- 405ID/810행 유지, 나머지402곡804행 바이트 동일. 원래058 순위/점수 재현 오차 raw0/cosine0.
  원문known5/outside3/talk4를 고쳤거나 metadata로outside를known에연결한 사례는0이다.
- cosine≥0.6007872819900513을 그대로썼다. Fantastic Baby 두번째0.600116도이기준미만이다.
  Yours와Fantastic Baby 첫번째점수하락을 함께 기록했다. 단일조건에서구간·플랫폼·codec이함께바뀌어
  개선원인을구간만으로확정할수없다. 자동채움개선/95%정밀도달성을주장하지않는다.
- 12창/2방송/4개known곡·사후선택·단서표집이다. 이12개는이미소비됐으며 개발비교에만사용한다.
  independent_evaluation/service_approved=false. 정답순위5/5도독립100%매칭율이아니다.

## 추적과 복원

- 현재조건: `E:\TrackSync\experiments\review-059-recovered`. 원래실패시도: `E:/TrackSync/experiments/review-059`.
- 결과 SHA: `ba8aa05da2cd61ef302276d8754f619812039f7acf2f07c2b5be766456405fac`.
- 참조 SHA: `96b578dea5964b4e4d4a4de96d694a94c300cb185b5ad7b4015f5e68e5a39077`.
- [MLflow 새run](http://127.0.0.1:5050/#/experiments/1/runs/c3b23ccdab5a43daa3dca470d6090256) / sourceDataset `d-7618fc64d8a84d4fac4e17985305e3a6`.
  실제추론기록Trace3+보류실패Trace1+비교Trace1/Issue1. 새Dataset/정답0.
- 기존10run/7Dataset/6Issue·원본1077/보호199 불변·실패시도 원문불변·재게시추가run/Dataset0.
  Dataset4테이블의행이정확히동일하다: `{"datasets": {"before": 4, "after": 4}, "evaluation_datasets": {"before": 22, "after": 22}, "evaluation_dataset_records": {"before": 367, "after": 367}, "evaluation_dataset_tags": {"before": 299, "after": 299}}`.
- F: `F:\TrackSync\experiment-backups\20261124-211036-059` / 1301SHA·SQLiteintegrityok/33전체runs.
  058의기존모델/원본계보와연결했다. 실패시도스냅샷은 active root의inputs/discovery/failed-attempt에도있다.
  최종코드bundle/문서·검증로그E-F복사SHA는최종close receipt에기록한다.

다음은새참조조건의보정후보와방송인별안정성을별도개발스펙에서검토한뒤새자료검증을준비하는것이다.
고정정책의이번숫자는바꾸지않는다. UI/API/제품DB/020·021·운영모집단/전체SEG는변경·평가하지않았다.
