# 049 이후

두 곡 의미 확인은 완료됐으며 추가 청취/62개 전수검수/재봉인/MLflow 수동 입력은 필요하지 않다.
원래047 수치는 당시 고정한 엄격 매핑 기준의 최초 결과이며 현재 사후 진단과 함께 보존한다.

## 완료한 것

- 사람의 원문 답변을 append-only confirmation에 연결했고 원래 봉인/정답/순위/수락/결과를 바꾸지 않았다.
- 같은 저장 결과에서 원래known1/사후확인2/여전히목록밖선언2를 분리했다.
- 별도 MLflow run/Dataset/Trace/Issue와 F백업을 만들었고 원래 run/Issue/Dataset/준비Dataset은 불변이다.
- 검색 표기 내성과 명시적곡ID 선택은048에서 이미 개선했다.

## 남은 서비스 품질 문제와 다음 경계

- 확인곡3개에서 top1은 raw/cosine 모두2/3이다. yours는 raw13위/cosine5위다.
- 기존cosine 자동채움1/3, raw0/3이다. cosine 수락1/1을 서비스100%라 표현하지 않는다.
- 실제SEG 전체 평가/자연스러운 운영분포/다른퍼포머/독립 가창 경계·정체 라벨과 충분한 보정자료가 부족하다.
- 020/021은 ML보류다. 새 모델/학습데이터/카탈로그/임계값/품질합격 기준은 이번 확인만으로 결정하지 않는다.
- 소비한045/047 test는 개발/회귀 진단에만 쓸 수 있다. 새 독립자료로 재명명하거나 가장 좋은 수치로 대체하지 않는다.
- 후속을 정한다면 먼저 yours의 참조버전/프리뷰와 실패원인을 기존자료의 개발진단으로 살펴보고,
  운영목표와독립평가/보정자료의확보조건을 새스펙으로 정한다. 곡명이나 임계값을 정답에 맞추는 변경은 하지 않는다.

## 읽기 전용 재확인

```powershell
. ./.agent-reports/033-env.ps1
uv run python scripts/audit_049.py
& .venv-gpu/Scripts/python.exe scripts/log_049.py
```

두 명령은 입력/출력/부모SHA를 검증해 기존 결과/게시를 재사용한다. 새 추론/재채점/추가run을 만들지 않는다.
root/MLflow/백업 정보는 REPORT.md 및 E:/TrackSync/experiments/review-049/mlflow-receipt.json에 있다.
