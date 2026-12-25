# 121 계약

2·3절이 T1의 기준이다(값·키·순서를 그대로 복사한다). 이 계약은 117 contract 2절의 `environment` 블록과 3절의 `test_overlay_carries_no_secrets_or_tracking_activation` 마지막 단언만 **대체**한다.
117의 나머지와 089·120 계약은 바뀌지 않는다.

## 1. 파일

| 파일 | 변경 | 태스크 |
|---|---|---|
| `deploy/compose.mlflow.yaml` | `environment`에 한 줄 추가 | T1 |
| `tests/test_deploy_mlflow_overlay.py` | 기존 단언 한 줄 교체 | T1 |

## 2. 오버레이 — 바뀌는 블록만 (들여쓰기 그대로)

117 contract 2절의

```yaml
    environment:
      MLFLOW_DISABLE_TELEMETRY: "true"
```

을 아래로 바꾼다. 다른 줄(머리 주석 두 줄, `mem_limit: 1g` 포함)은 한 글자도 바꾸지 않는다.

```yaml
    environment:
      MLFLOW_DISABLE_TELEMETRY: "true"
      MLFLOW_SERVER_ENABLE_JOB_EXECUTION: "false"
```

## 3. 테스트 — 바뀌는 단언만

`test_overlay_carries_no_secrets_or_tracking_activation`의 마지막 줄

```python
    assert _mlflow()["environment"] == {"MLFLOW_DISABLE_TELEMETRY": "true"}
```

을 아래로 바꾼다. 테스트 이름·앞 두 단언·다른 테스트·상수·`Service` 타입은 그대로다.

```python
    assert _mlflow()["environment"] == {
        "MLFLOW_DISABLE_TELEMETRY": "true",
        "MLFLOW_SERVER_ENABLE_JOB_EXECUTION": "false",
    }
```

(`ruff format`이 한 줄로 합치면 그 결과를 따른다 — 값은 같다.)

RED: 오버레이를 고치기 전 이 테스트 하나만 실패(`AssertionError`, 키 누락). GREEN: 2절 적용 뒤 통과.
