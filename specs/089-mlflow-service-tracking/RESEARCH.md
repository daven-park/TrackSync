# 089 설계 조사 기록

조사일 2026-12-22, HEAD `9d066fbbc4e8d1fcd07220c77a544a9f455d6b22`. Dev VM·실제 DB·비밀은 열람하지 않았다.
수치 중 "핸드오프"는 이전 세션 관측값이며 Dev 검증 때 다시 조회한다.

## 1. 외부 출처 (공식 문서)

| 사실 | 출처 |
|---|---|
| 공식 Compose 예시는 MLflow + PostgreSQL + RustFS(S3), 모든 포트 `127.0.0.1` 바인딩, 인증 없이 시작. SQLite 예시는 아님 | https://mlflow.org/docs/latest/self-hosting/docker-compose/ |
| `mlflow server` 기본 `127.0.0.1:5000`·`sqlite:///mlflow.db`. 컨테이너는 `--host 0.0.0.0` 필요 | https://mlflow.org/docs/latest/self-hosting/architecture/tracking-server/ |
| "Specify `--artifacts-destination` option and do not set `--default-artifact-root`" — 프록시 모드면 클라이언트가 저장소 자격 증명 불필요(`mlflow-artifacts:/`) | 같은 문서 |
| `/version` 엔드포인트로 서버 버전 확인(`/health`는 문서에서 확인 못 함 → healthcheck는 `/version`) | 같은 문서 |
| `--allowed-hosts`/`MLFLOW_SERVER_ALLOWED_HOSTS` 기본: localhost·사설 IP·`*.svc.cluster.local`. `--cors-allowed-origins` 기본 `localhost:*`. 형식 예 `"mlflow.internal:5000,localhost:*"` | https://mlflow.org/docs/latest/self-hosting/security/network/ |
| 보안 미들웨어는 FastAPI(uvicorn) 서버에서만, 3.5.0+ 기본. `--gunicorn-opts`·`--waitress-opts`를 쓰면 사라짐 | 같은 문서 |
| `--workers`(`MLFLOW_WORKERS`) 기본 4, `--serve-artifacts` 기본 True, `--dev`는 Windows 미지원 | https://mlflow.org/docs/latest/api_reference/cli.html |
| REST: `runs/create`(experiment_id, run_name, start_time ms, tags), `runs/update`(status, end_time), RunStatus `RUNNING/SCHEDULED/FINISHED/FAILED/KILLED`, `runs/search` 필터 `tags."key" = 'v'`, `log-batch` 지표 1000·파라미터 100·태그 100, 키·값 250자. **생성 멱등 키 없음** | https://mlflow.org/docs/latest/api_reference/rest-api.html (문서 3.19.0) |
| artifact 업로드 `PUT /api/2.0/mlflow-artifacts/artifacts/<path>` | 같은 문서 |
| `mlflow-skinny`: "without SQL storage, server, UI, or data science dependencies", 원격 추적 서버로 기록 가능 | https://pypi.org/project/mlflow-skinny/ |
| 최신 3.19.0(2026-12-21), 3.18.0(2026-11-03) 존재 — PyPI 요약값, 원문 대조 필요 | https://pypi.org/project/mlflow/ |
| 공식 이미지 `ghcr.io/mlflow/mlflow`, 태그 `vX.Y.Z`·`vX.Y.Z-full`, `v3.18.2`·`v3.19.0` 확인 | https://github.com/mlflow/mlflow/pkgs/container/mlflow |
| IAP: `gcloud compute ssh … --tunnel-through-iap`. `start-iap-tunnel`은 VM `nic0` 내부 IP로 연결(loopback 아님). 방화벽 원본 `35.235.240.0/20`. 권한 `roles/iap.tunnelResourceAccessor`. 유휴 1시간 끊김 | https://docs.cloud.google.com/iap/docs/using-tcp-forwarding |
| `mem_limit`은 컨테이너 속성, `deploy.resources.limits.memory`와 같아야 함. 구현하지 않는 런타임은 `deploy`를 무시할 수 있음 | https://docs.docker.com/reference/compose-file/services/ , …/deploy/ |

확인하지 못한 것: 기본 이미지(`-full` 아님)의 실행 UID와 SQLite 드라이버 포함 여부, `/health` 존재, MLflow 서버 유휴 메모리. Compose 태스크 VERIFY와 Dev 검증에서 측정한다.

## 2. 클라이언트 비교 (SDK / skinny / REST)

| 기준 | `mlflow` 전체 | `mlflow-skinny` | REST(`httpx`, 이미 의존성) |
|---|---|---|---|
| 새 의존성·이미지 | 큼(pandas·numpy·sqlalchemy·flask 등) — API/ingest의 "ML 라이브러리 없이 import" 원칙과 충돌 | 중간(protobuf·opentelemetry·gitpython 등) | **없음** |
| 락파일 변경 | 필요(공용) | 필요(공용) | 불필요 |
| 타임아웃·재시도 제어 | 전역 env(`MLFLOW_HTTP_REQUEST_*`), 내부 재시도로 호출이 길게 막힐 수 있음 | 같음 | 호출마다 명시 |
| 전역 상태 | fluent API는 활성 run 전역 상태 — 백그라운드 스레드와 맞지 않음(`MlflowClient`로 회피 가능) | 같음 | 없음 |
| 타입 | 스텁 없음 → mypy override·경계 검증 필요 | 같음 | pydantic로 응답 검증 |
| 필요한 기능 | 전부 | 전부 | 8개 엔드포인트(contract 5절)로 충분 |
| 단점 | 무거움 | 여전히 무거움 | 엔드포인트 경로·한도를 직접 지켜야 함, 버전 변경 추적 필요 |

**추천: REST.** 필요한 호출이 적고, 새 의존성이 없고, 타임아웃을 호출 단위로 보장할 수 있다. 연구 스크립트는 지금처럼 GPU 환경의 SDK를 쓴다.

## 3. 지속 상태와 원자성 비교

목표: (a) 종료 기록 요청이 분석 종료와 함께 남거나 함께 없어야 한다, (b) 재시작·동시 전송에도 Run이 하나, (c) MLflow 장애가 분석을 막지 않음.

| 방식 | (a) 원자성 | (b) 중복 방지 | (c) 격리 | 비용 |
|---|---|---|---|---|
| **앱 DB 새 테이블**(`analysis_tracking`, 종료 커밋과 같은 트랜잭션) | ✓ 같은 SQLite 트랜잭션 | 리스 UPDATE + `run_id` + 검색 후 생성 | ✓ 네트워크는 별도 스레드 | 새 테이블 1개(공용 DB 모델), `create_all`로 기존 DB에도 생성 |
| 파일 outbox(`tmp`→`fsync`→`os.replace`) | ✗ 커밋과 파일 쓰기 사이 크래시 시 유실·유령 | 파일 잠금 필요 | ✓ | DB 변경 없음, 시작 시 재조정 코드 별도 |
| 무상태 재조정(종료 소스를 MLflow 검색으로 대조) | 부분 — 종료는 DB에서 파생되나 진행·단계 시각은 잃음 | 검색 후 생성만 | ✓ | 시작마다 전체 이력 검색, 단계 시간 측정 불가 |

**추천: 앱 DB 새 테이블.** 단계 시각·청크 시간 같은 실시간 측정값도 같은 행에 남길 수 있어, 재시작 뒤에도 측정값이 사라지지 않는다.
MLflow REST에 멱등 키가 없으므로 "검색 후 생성"과 "생성 즉시 run_id 커밋"을 둘 다 둔다. 두 단계 사이에 죽어도 다음 시도의 검색이 같은 Run을 찾는다.
남는 위험: 검색과 생성 사이에 다른 프로세스가 같은 키로 생성 → 리스가 막는다. 리스가 만료될 만큼(120초) 한 요청이 걸리면 이론상 2개가 생길 수 있고,
이때는 가장 이른 Run을 쓰고 `duplicate_runs`로 표시한다(타임아웃 5초 × 호출 수 < 120초).

## 4. 연구 기록과 서비스 기록의 분리

| | 연구(034·035·069) | 서비스(089) |
|---|---|---|
| 서버 | Windows 로컬 `http://127.0.0.1:5050` | Dev VM 컨테이너 `http://mlflow:5000` |
| 저장소 | `E:/TrackSync/experiments` (+F: 백업) | `/srv/tracksync-state/mlflow/` |
| 실험 | `TrackSync/recognition-validation` | `TrackSync/service-analysis-dev` |
| 클라이언트 | GPU 환경의 MLflow 3.18.0 SDK, `scripts/` | 앱 내 REST(`src/setlister/tracking/`) |
| Dataset·Trace·Issue·Judge | 사용 | 사용하지 않음(Run·지표·artifact만) |

서버·저장소가 물리적으로 다르므로 서비스 코드가 연구 기록을 바꿀 경로가 없다. 추가로 클라이언트가 실험 이름 접두사(`TrackSync/service-`)를 강제한다.
연구 쪽 보호 확인: Dev 검증 전후에 연구 서버를 건드리지 않는다. "기존 연구 run 수 불변"은 연구 서버를 사용자가 열 때만 확인 가능하며, 089는 접근하지 않는다.

## 5. 리소스 권장 (Dev VM 4 vCPU, 8 GB, 데이터 디스크 60 GB — 핸드오프 기준)

| 구성 | 권장 | 근거 |
|---|---|---|
| MLflow worker | 1 | 요청원이 백엔드 1개·운영자 UI뿐. 기본 4는 메모리 낭비 |
| 메모리 | `mem_limit: 1g` | 핸드오프 요구. PANNs 작업자 2개(각각 torch + 330 MB 체크포인트)와 공존 |
| CPU | `cpus: 1.0` | 분석(작업자 2개, OMP 2)과 경쟁 제한 |
| 저장 | Run당 약 1–2 MB 추정(음량 21,846값 JSON ≈ 0.1 MB, SVG·HTML 수백 KB) | Dev 검증에서 실측해 기록 |
| 로그 | json-file 10 MB × 3 | 기존 compose와 같음 |

측정 항목(AC-17): `docker stats` 피크 메모리·CPU, `du -sk mlflow/`, 분석 1건 wall time 차이(추적 켬/끔).

## 6. 관측한 코드 위치

| 위치 | 관측 |
|---|---|
| `src/setlister/ingest/pipeline.py` 65 | `MAX_CHUNK_WORKERS = 2` |
| 同 76–112 | `_extract_chunks_and_finish`: `EXTRACTING_AUDIO` 커밋 86–87, `SEGMENTING` 커밋 108–109 |
| 同 151–183 | `finalize_source`: 알림 169, 음량 175–181, 단일 커밋 182, 오디오 삭제 183 |
| 同 196–218, 227–245 | 실패 분기: 상태·알림 커밋 뒤 오디오 삭제 |
| `src/setlister/ingest/orchestrator.py` 239–259 | `process_chunks`: 결과 순서대로 상태 지정, 마지막에 커밋. 시간 측정 없음 |
| `src/setlister/ingest/resume.py` 307–377 | 복구: `SEGMENTING`만 재처리, 업로드는 재시작, 나머지 실패 |
| `src/setlister/ingest/ffmpeg.py` 46–47 | 청크 600초, 겹침 15초 |
| `src/setlister/ingest/loudness.py` 39–46 | 겹침은 다음 청크에 배정해 1초 음량 이어 붙임 |
| `src/setlister/segmentation/panns.py` 23, 31–32 | `panns@1`, singing 0.05, speech 0.1, 평활 1초 |
| `src/setlister/segmentation/spans.py` 17–18, 54–69, 72–86 | 병합 10초·최소 30초, 길이 가중 confidence, 같은 라벨만 병합(다른 라벨 겹침 유지) |
| `src/setlister/segmentation/store.py` 155–177 | 병합 결과가 청크 행을 대체(`chunk_index=None`) |
| `src/setlister/db/models.py` 131–134, 145, 202–208, 241–259 | 시각 2개뿐, `attempt_count` 미사용, 음량 JSON, 수정 기록 |
| `src/setlister/tracklist/service.py` 164–197, 200–221, 231–251 | 추천 확정은 song_id 미기록, 삭제·재생성 시 `track_id` NULL |
| `src/setlister/api/main.py` 32–46 | lifespan: JWT 확인 → create_all → 복구 2개 |
| `frontend/src/lib/segments.ts` 44–56 | `segmentShares` 분모 = 라벨 raw 합 |
| `deploy/compose.yaml` 1–82 | backend·frontend·proxy, json-file 10m×3, `unless-stopped`, 상태 bind `create_host_path: false` |
| `tests/test_architecture.py` 21–22, 59–63 | 새 패키지는 `DOMAIN_PACKAGES`에 추가해야 통과 |
| `scripts/track_034.py` 62–79, `scripts/log_069.py` 68·101 | 연구 SDK 경로·주소·실험 이름 하드코딩 |
