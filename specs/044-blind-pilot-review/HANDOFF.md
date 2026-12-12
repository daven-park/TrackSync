# 044 완료 후 이어가기

044는 수집 준비 완료다. 실제 청취 정답이 없으면 추가 성능 수치를 만들거나020/021을 시작하지 않는다.
사용자는 가능한 후속 작업은 모두 자율 진행하고 실제 청취/제품 결정이 필요한 때만 요청하도록 승인했다.

## 현재 상태

- 화면 http://localhost:8766/, root E:/TrackSync/experiments/review-044.
- packet SHA `7b28a0ec5b7b05386f0207e700dc4341cd338e74a6ad7e0db75c2cc248ee5cba`.
- 2E5P68G2Qd4 calibration6개, Vo_S64wox3U test6개, 각20초, frozen reference405곡.
- 모델 추론/공식 raw 인덱스 재추출/운영 반영 없음. 기존037의8개 assisted 판정은 별도 보존한다.
- 실제 청취가 없으면 USER_ACTIONS만 요청한다. 재검수62개/73개 또는 MLflow 수동 입력을 요구하지 않는다.

## 후속 에이전트의 첫 명령

```powershell
. ./.agent-reports/033-env.ps1
uv run python scripts/status_044.py
```

**전체 /api/state·/api/export·reviews.jsonl·봉인된 전체 review.json을 도구 출력으로 읽지 않는다.**
status 명령은 내용 없이 split별 저장 수·봉인 여부만 표시하며, 이미 봉인된 경우 별도 splits 파일을 만든다.
모든 입력/봉인이 완료돼도 test-review.json과 test 정답/통계를 먼저 열지 않는다.

## 청취 완료 후 자동으로 할 일

1. 045를 SDD로 정의한다. 044의 calibration-review.json만 열어 누락·미확정·음성 종류·405곡 범위를 검증한다.
2. 공식 CLEWS raw `sum((q-r)^2)/dim` primary / legacy cosine secondary를 사전 고정한다.
   기존 정규화 캐시로 raw를 복원하지 않는다. 새 추출은 raw 벡터/norm·checkpoint/코드·오디오 SHA를 남기고 오디오는 삭제한다.
3. calibration으로만 거리·임계값·구간 대응/거절 규칙·측정 분모를 정한다. 표본 부족이면 부족한 이유와 최소 추가 청취를 제시한다.
4. configuration lock와 입력/코드 SHA를 기록한 뒤 test를1회 평가한다. test를 보고 바꾸면 새 독립 test가 필요하다.
5. 전체 SEG의 미검출/오합침·경계 품질은 별도의 연속 청취 라벨이 있어야 한다. 이12개로 방송 전체 성능을 만들지 않는다.
6. 실제 결과·처리 비용·미확정/제외 수·원본/백업을 보고한 뒤020 서비스 연결을 판단한다. 사용자만 정할 품질/제품 결정은 근거를 갖춰 요청한다.

새 labels Dataset은 봉인된 사람 선언 자료로 별도 생성한다. 준비 Dataset의 빈 expectations를 자동 예측으로 채우지 않는다.
미확정은 NONE/토크로 바꾸지 않는다. MLflow의 준비 Trace는 추론 Trace나 실제 추론 시간으로 표현하지 않는다.
