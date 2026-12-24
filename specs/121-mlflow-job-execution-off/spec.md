---
id: "121"
title: Dev MLflow 서버 작업 실행 끄기 (117 오버레이에 MLFLOW_SERVER_ENABLE_JOB_EXECUTION=false — 1 GiB 유지)
status: Ready          # 2026-12-24 설계(Claude). 미결 없음. T1(Codex) 대기
milestone: Post-MVP
domains: [ING]
prd: [NFR-04]
depends_on: ["117", "120"]
---

# 121 Dev MLflow 서버 작업 실행 끄기 (PR5 검토 1번)

> 작성 기준: 브랜치 `chore-tracksync-dev-integration`, HEAD `e9213e9`(120 검증 기록 병합). 총괄 배정: PR5 검토 `../qa/.agent-reports/orca-handoff/pr-5-review.md` 1번(높음).
> 정의 출처: 117 contract 2절(오버레이 원문)·3절(`test_overlay_carries_no_secrets_or_tracking_activation`)·spec R8·D4, Dev 배포 기록 `../qa/.agent-reports/orca-handoff/dev-deployment.md` "MLflow 3.18.2".
> 실제 파일(읽기만): `deploy/compose.mlflow.yaml`(23~24행 `environment`), `tests/test_deploy_mlflow_overlay.py`(179~183행), `tests/test_deploy_tracking_overlay.py`(`compose.mlflow.yaml`을 읽기만 함).
> **이 스펙은 YAML 한 줄과 기존 테스트 단언 한 줄만 바꾼다.** 메모리 한도·이미지·명령·포트·볼륨·백엔드 설정은 그대로다. Dev에 배포하지 않고 Docker를 실행하지 않는다.

## 배경

117은 MLflow 환경 변수를 `MLFLOW_DISABLE_TELEMETRY: "true"` 하나로 고정했고(117 R8), 1 GiB 한도의 Dev 정상 상태는 미입증으로 남겼다(117 D4).
Dev 배포 첫 격리 시험에서 1 GiB 한도로 OOM이 났다. 서버 쪽에만 `MLFLOW_SERVER_ENABLE_JOB_EXECUTION=false`를 넣자(서버 자체 작업 실행 비활성, 기록 전송은 그대로) 격리 373~376 MiB,
실제 등록 뒤 395.9 MiB / 1 GiB, 세 컨테이너 healthy·`OOMKilled=false`·재시작 0이었다(dev-deployment.md). 이 값은 서버에서 수동으로만 적용돼 있어 저장소 오버레이로 다시 배포하면 OOM이 재발할 수 있다(PR5 검토 1번).

## 범위와 완료 조건

- 바꾸는 것: `deploy/compose.mlflow.yaml`의 `mlflow.environment`에 키 하나 추가, `tests/test_deploy_mlflow_overlay.py`의 기존 단언 한 줄을 두 키 정확 일치로.
- 완료: T1 커밋 + Claude 검토 통과 + spec-verify(백엔드 VERIFY).
- 바꾸지 않는 것: `mem_limit: 1g`·`cpus`·`pids_limit`, 이미지·명령·포트·볼륨·healthcheck·로그, `deploy/compose.yaml`·`compose.tracking.yaml`·Dockerfile·`Caddyfile`·`README.md`, `src/`·`scripts/`, 다른 테스트.

## 사용자 스토리

- 운영자로서, 저장소 오버레이로 Dev MLflow를 다시 띄워도 서버에서 입증한 메모리 설정이 그대로 들어가 1 GiB 안에서 OOM 없이 돌기를 원한다.

## 요구사항

- R1 (작업 실행 끄기). `mlflow.environment` == `{"MLFLOW_DISABLE_TELEMETRY": "true", "MLFLOW_SERVER_ENABLE_JOB_EXECUTION": "false"}` — 두 값 모두 따옴표 문자열(YAML 불리언 아님).
- R2 (서버 전용). 이 키는 `mlflow` 서비스에만 있다. 백엔드(`compose.yaml`·`compose.tracking.yaml`)에는 넣지 않는다.
- R3 (나머지 보존). 117 계약 2절의 다른 모든 줄(주석·`mem_limit: 1g` 포함)과 117 테스트 여덟 개는 그대로다. 비밀·`${…}` 치환·`SETLISTER_` 없음도 그대로(117 R8의 나머지).

## 수용 기준

| AC | 내용 |
|---|---|
| AC-1 | `tests/test_deploy_mlflow_overlay.py::test_overlay_carries_no_secrets_or_tracking_activation`이 두 키 정확 일치를 요구하고 통과한다. 수정 전 오버레이로는 실패한다(RED). |
| AC-2 | `tests/test_deploy_mlflow_overlay.py`·`tests/test_deploy_tracking_overlay.py` 전체 통과, 백엔드 VERIFY(ruff·format·mypy·pytest 100%) 통과. |

## 범위 밖 (총괄)

| 항목 | 담당 |
|---|---|
| Dev 재배포·1 GiB 장시간 부하 측정(dev-deployment.md "장시간 부하는 미측정") | 총괄·106 C4 |
| PR5 검토의 GCP·SMTP 서버 전용 설정 | 총괄(별도) |
| 089·117 문서·`deploy/README.md`·`specs/README.md` 통합 정리 | 총괄 문서 정리 요청 때 |

## 결정 기록 (2026-12-24 Claude 설계, 총괄 배정 그대로)

- D1 값과 자리: **서버에서 입증한 `MLFLOW_SERVER_ENABLE_JOB_EXECUTION: "false"`를 `mlflow.environment`에, 기존 키 뒤에.** 대안: 메모리 상향 — 117 D4가 근거와 사용자 결정을 요구하고, 입증된 설정으로 1 GiB 안(395.9 MiB)이다.
- D2 테스트: **새 테스트를 만들지 않고 117의 기존 정확 일치 단언을 넓힌다.** 환경 전체를 `==`로 묶어 키 누락·추가·불리언 변환을 모두 잡는다. 테스트 이름은 그대로(여전히 비밀·백엔드 활성화가 없음을 검사).
- D3 117 문서: **117 계약에 대체 주석만 단다.** 117 원문 블록·검증 기록은 역사 증거로 둔다.

## 미결 사항

없음.

## 검증 기록

(spec-verify 뒤 기록)
