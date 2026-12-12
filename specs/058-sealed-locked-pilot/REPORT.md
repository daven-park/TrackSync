# 058 봉인된 새 방송의 잠금 정책 파일럿 평가

사용자가 봉인한 새 12개를 검증하고, 057에서 미리 고정한 조건으로 평가했다.
목록 내 가창 정답 채움은 **1/5(20%)**, 수락 정밀도는 **1/1(100%)**다.
목록 밖 3개와 토크 4개는 모두 거절했다. 1건의 수락으로 서비스 정밀도 95%를 입증할 수 없다.

| 지표 | 결과 | 해석 |
|---|---:|---|
| 목록 내 가창의 정답 채움 | 1/5, 20% | 이 파일럿의 알려진 곡 기준 |
| 모든 선언 가창 대비 정답 채움 | 1/8, 12.5% | 목록 밖 3개도 포함한 분모 |
| 수락 정밀도 | 1/1, 100% | 수락 1건, 통계적 목표 미충족 |
| 목록 밖 수락 | 0/3 | 원문 outside 선언 유지 |
| 비가창 수락 | 0/4 | 토크 4개 |
| cosine top1 / top5 | 3/5(60%) / 4/5(80%) | 수락 정책을 적용하기 전 순위 |
| raw top1 / top5 | 2/5(40%) / 4/5(80%) | 보조 진단이며 raw 수락 정책 없음 |
| 고세구 정답 채움 | 0/2 | 수락 0이므로 정밀도는 정의되지 않음 |
| 아이네 정답 채움 | 1/3 | 수락 1/1 |

| 구간 | 봉인 정답 | cosine 정답 순위 | 최고 점수 | 자동 채움 |
|---|---|---:|---:|---|
| t50EBm8giwk:0 | Rain Drop / IU | 290 | 0.393240 | 거절 |
| t50EBm8giwk:1 | 밤 / 여자친구 | 해당 없음 | 0.307980 | 거절 |
| t50EBm8giwk:2 | yours / 데이먼스 이어 | 1 | 0.364580 | 거절 |
| t50EBm8giwk:3 | 토크 | 해당 없음 | 0.306947 | 거절 |
| t50EBm8giwk:4 | 샹하이 로맨스 / 오렌지캬라멜 | 해당 없음 | 0.442269 | 거절 |
| t50EBm8giwk:5 | how far i'll go / 소향 | 해당 없음 | 0.374956 | 거절 |
| U4OU2POzsdA:6 | Fantastic Baby / BIGBANG | 1 | 0.542031 | 거절 |
| U4OU2POzsdA:7 | 토크 | 해당 없음 | 0.207470 | 거절 |
| U4OU2POzsdA:8 | Heartbreaker / G-DRAGON | 1 | 0.648660 | 정답 수락 |
| U4OU2POzsdA:9 | 토크 | 해당 없음 | 0.236877 | 거절 |
| U4OU2POzsdA:10 | Fantastic Baby / BIGBANG | 2 | 0.565002 | 거절 |
| U4OU2POzsdA:11 | 토크 | 해당 없음 | 0.221239 | 거절 |

## 결과를 해석할 때의 경계

- cosine ≥ 0.6007872819900513, 405곡/810참조, 동일 CLEWS checkpoint/seed33/float32/batch1을 유지했다.
  임계값 재피팅, 정답 수정, 창 재선정, 모델 학습, 새 참조 추론은 모두 0이다.
- Yours와 Fantastic Baby 한 창은 정답이 top1이지만 고정 임계값 미만이다. 다른 Fantastic Baby 창은 정답 2위다.
  Rain Drop의 정답은 cosine 290위/raw 369위다. 따라서 임계값만 낮추면 해결된다는 결론은 낼 수 없다.
  점수 차이의 원인(참조 구간·음원 버전·반주/가창·모델)은 이번 결과만으로 확정하지 않는다.
- known 5창은 서로 다른 4곡이며, 056에서 참조를 교체한 6곡과 겹치지 않는다.
  이 결과는 교체 6곡의 긍정 사례 검증이 아니라 새 host 방송에 같은 조건을 적용한 작은 파일럿이다.
- 2개 방송·단서/균일 혼합 표집, 같은 곡 반복, metadata상 host 분리다.
  probability_sampled=false, independence_attested=false, independent_evaluation=false를 유지했다.
  051 게이트 차단: not_probability_sample, independence_unconfirmed, statistical_target_not_met.
- outside 원문을 제목/alias/예측점수로 known으로 바꾸지 않았다. 직접 청취는 사용자가 했으며 에이전트는 청취했다고 주장하지 않는다.
- 이 12개는 이제 소비된 테스트다. 후속 실험에서 사용하면 개발/진단 자료로 구분하며 새 독립 테스트로 재집계하지 않는다.
  전체 방송의 구간 탐지/가창 경계/서비스 종단 정확도는 평가하지 않았다.

## 추적과 복원

- 원본 packet: `1bf1c5c123edce4044e92f5bf9c440ccb4629609d8adf2ebf4c25afb266a2bf6`
- 원본 seal: `bc15d1f7078b9c9f3fdc4f4f35864f4bcca17901737f44d4a01b762a89e05f14`
- 평가 결과 SHA: `d2f7538f8ab073b6e0f2c17419482331315757ef5066992dc00da1ef98bdc3a0`
- 새 MLflow run: [05f17e46b33c4ff9bd91a5d3e34db99b](http://127.0.0.1:5050/#/experiments/1/runs/05f17e46b33c4ff9bd91a5d3e34db99b)
- 새 정답 Dataset: `d-7618fc64d8a84d4fac4e17985305e3a6` / 12개 원문 expectations, case Trace12+요약1/Issue1.
- [MLflow Traces](http://127.0.0.1:5050/#/experiments/1/traces), [Datasets](http://127.0.0.1:5050/#/experiments/1/datasets).
- 실제 추론 후 게시한 recorded_output이며 Trace 게시 시간이 추론 지연시간은 아니다. 실제 추출 시간은 parts 메타데이터에 있다.
- 기존 9run/6Dataset/5Issue, 원본870/보호199 SHA가 일치한다. 057의 빈 expectations Dataset도 역사 기록으로 유지했다.
  재게시 추가 run/Dataset0. 기존 Dataset 4개 테이블의 원래 모든 행이 유지됐다: `{"datasets": {"before": 4, "after": 4}, "evaluation_datasets": {"before": 21, "after": 22}, "evaluation_dataset_records": {"before": 355, "after": 367}, "evaluation_dataset_tags": {"before": 285, "after": 299}}`.
- E 실험: `E:/TrackSync/experiments/review-058`.
- F 백업: `F:\TrackSync\experiment-backups\20261124-200511-058` / 424 SHA / SQLite integrity ok / 전체 32runs.
  057과 이전 모델/원본 계보 위에 이번 봉인·추론·평가·Dataset/Trace를 증분 보존했다. 최종 코드 bundle/문서는 별도 final-evidence에 둔다.

UI/API/DB스키마, 카탈로그, 모델, 020/021은 변경하지 않았다. 고정 평가 작업의 완료와 서비스 목표 달성은 구분한다.
