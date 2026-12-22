# 089 계약

상태 표시: **확정 후보**(A 단독 결정, 합의 전이라도 바뀔 이유가 적음) / **Draft**(다른 담당과 합의 필요).
앱 API·화면은 바꾸지 않는다. 연구 스크립트(`scripts/track_034.py`·`observe_035.py`·`log_069.py`)와 연구 서버·실험은 건드리지 않는다.

## 1. 모듈 배치 (확정 후보)

새 도메인 패키지 `src/setlister/tracking/`. `setlister.api`·numpy·torch·mlflow를 import하지 않는다(`tests/test_architecture.py`).
HTTP는 이미 의존성에 있는 `httpx`만 쓴다. **새 패키지·락파일 변경 없음.**

| 파일 | 책임 |
|---|---|
| `tracking/config.py` | 환경변수 → `TrackingConfig`, 익명 분석 키 |
| `tracking/payload.py` | DB 읽기 결과 → 파라미터·지표·태그·결측 목록(순수), 금지 필드 차단 |
| `tracking/artifacts.py` | CSV·JSON·SVG·HTML 바이트 생성(순수) |
| `tracking/rest.py` | MLflow REST 호출(`httpx.Client`, 타임아웃), `TrackingTransportError` |
| `tracking/state.py` | `analysis_tracking` 행 추가·단계 시각 기록(커밋하지 않음) — **Draft(DB)** |
| `tracking/sender.py` | 백그라운드 전송 루프(리스·백오프·재개) — **Draft(수명주기)** |
| `tracking/backfill.py` | 소급 등록 CLI(`python -m setlister.tracking.backfill`) |

전송 구현은 둘(REST, 꺼짐)이므로 호출자 쪽에 `RunSink` Protocol을 둔다(CONTRIBUTING 3.1: 구현이 둘 이상).
꺼짐은 sink를 만들지 않는 것으로 표현한다(`TrackingConfig | None`). 테스트용 가짜는 테스트 안에만 둔다.

## 2. 설정 (확정 후보)

| 환경변수 | 기본값 | 규칙 |
|---|---|---|
| `SETLISTER_TRACKING_URI` | 없음 → **추적 꺼짐** | `http://` 또는 `https://`로 시작. 끝 `/` 제거 |
| `SETLISTER_TRACKING_EXPERIMENT` | `TrackSync/service-analysis-dev` | `TrackSync/service-`로 시작해야 함 |
| `SETLISTER_TRACKING_SALT` | 없음 | URI가 있으면 필수, UTF-8 32바이트 이상. 값은 로그·태그·artifact에 쓰지 않음 |
| `SETLISTER_TRACKING_TIMEOUT_SECONDS` | `5` | 0 초과 30 이하 float |
| `SETLISTER_GIT_SHA` | 없음 | 없으면 태그 `unknown` + 결측 `git_sha: not_provided` |

```python
class TrackingConfigError(ValueError): ...


@dataclass(frozen=True)
class TrackingConfig:
    uri: str
    experiment: str
    salt: bytes
    timeout_seconds: float
    git_sha: str | None


def load_tracking_config(environ: Mapping[str, str]) -> TrackingConfig | None: ...


def analysis_key(salt: bytes, source_id: int, created_at: datetime) -> str: ...
```

- `load_tracking_config`: URI가 없거나 빈 문자열이면 `None`. 위 규칙 위반은 `TrackingConfigError`(메시지에 salt 값 금지).
  앱은 이 오류를 잡아 경고 로그 후 추적을 끈다. 앱 시작은 막지 않는다.
- `analysis_key`: `HMAC-SHA256(salt, f"source:{source_id}:{created_at_utc_iso}")` hex 앞 32자.
  `created_at_utc_iso`는 tz 없는 값이면 UTC로 간주한 `YYYY-MM-DDTHH:MM:SS.ffffff+00:00`. 앱 DB에 키를 저장하지 않아도
  실시간 경로와 소급 경로가 같은 키를 얻는다. 같은 id가 재사용돼도 created_at이 달라 충돌하지 않는다.

## 3. Run 스키마 v1 (확정 후보, 지표 이름 중 `coverage.*`는 Draft-D)

Run 하나 = 분석 하나. 실험 `TrackSync/service-analysis-dev`. run_name `analysis-<key 앞 8자>`.

**태그**

| 키 | 값 |
|---|---|
| `tracksync.analysis_key` | 2절 키 (중복 방지 검색 키) |
| `tracksync.schema_version` | `1` |
| `tracksync.run_kind` | `live` \| `backfill` |
| `tracksync.env` | `dev` |
| `tracksync.outcome` | `running` \| `done` \| `partial` \| `failed` |
| `tracksync.analysis_created_at` | `sources.created_at` (ISO UTC) |
| `tracksync.analysis_terminal_at` | live: 종료 커밋 시각 / backfill: `sources.updated_at`이며 태그 `tracksync.terminal_at_source=sources.updated_at` |
| `tracksync.registered_at` | 이 Run을 만든 시각 |
| `tracksync.git_sha` | `SETLISTER_GIT_SHA` 또는 `unknown` |
| `tracksync.platform` | `youtube` \| `upload` \| `unknown` |
| `tracksync.finalized` | 모든 기록·artifact·상태 갱신을 마친 뒤 `true` |

Run 상태: 시작 `RUNNING`, `done`·`partial` → `FINISHED`, `failed` → `FAILED`. 부분 성공은 태그 `outcome=partial`로 구분한다.

**파라미터** (live는 실행 시 코드 상수, backfill은 DB에 남은 것만)

| 키 | live 출처 | backfill |
|---|---|---|
| `classifier.model` | `segments.model` 고유값 `+` 연결 | 같음 |
| `classifier.checkpoint_sha256` | 프로세스당 1회 계산, 실패 시 결측 | 결측 `not_recorded_at_analysis_time` |
| `threshold.singing` / `threshold.speech` | `PANNS_THRESHOLDS` | 결측 (현재 코드값으로 추정하지 않음) |
| `smooth_seconds` | `PANNS_SMOOTH_SECONDS` | 결측 |
| `merge_gap_seconds` / `min_candidate_seconds` | `spans.py` 상수 | 결측 |
| `chunk_seconds` / `chunk_overlap_seconds` | `extract_and_chunk` 기본값 | 결측 |
| `chunk_workers` | `MAX_CHUNK_WORKERS` | 결측 |
| `device` | `cpu` (Dev VM, GPU 없음) | 결측 |
| `recognizer` | `LOCAL_RECOGNIZER` 있으면 `local` 아니면 `none` | 결측 |
| `catalog` | recognizer 있으면 번들 manifest SHA, 없으면 `none` | 결측 |

**지표** (단위는 키 끝 또는 표에 명시, 모두 float. 결측은 키를 쓰지 않고 `summary.json.missing`에 남긴다)

| 키 | 정의 | live | backfill |
|---|---|---|---|
| `media.duration_seconds` | `sources.duration_seconds` | ✓ | ✓ |
| `time.queue_seconds` | 첫 단계 시작 − created_at | ✓ | 결측 |
| `time.download_seconds` / `time.extract_seconds` / `time.segmenting_seconds` / `time.finalize_seconds` | 단계 시작 시각 차 | ✓ | 결측 |
| `time.wall_seconds` | 종료 − 첫 단계 시작 | ✓ | 결측 (updated_at−created_at을 처리 시간으로 쓰지 않음) |
| `time.speed_x` | `media.duration_seconds / time.wall_seconds` (1보다 크면 실시간보다 빠름) | ✓ | 결측 |
| `chunks.total` / `chunks.done` / `chunks.failed` | `chunks` 상태 수 | ✓ | ✓ |
| `chunks.wall_seconds_p50` / `_p95` / `_max` | 메인 프로세스의 제출→결과 시간(풀 대기 포함, 순수 추론 아님) | ✓ | 결측 |
| `recovery.restarts` | 재시작 복구로 다시 돈 횟수 | ✓ | 결측 |
| `chunks.retries` | — | 결측 `not_measured` (`attempt_count`가 늘지 않음) | 결측 |
| `segments.<label>.count` | 병합 뒤 행 수 | ✓ | ✓ |
| `coverage.*` | 9절 D 계약 | ✓ | ✓ |
| `tracks.candidates` | `method=segment`·`kind=song` 행 수(제목 유무 무관) | ✓ | ✓ |
| `tracks.auto_titled` | `method=embedding` 행 수 | ✓ | ✓ |
| `tracks.with_suggestions` / `suggestions.total` | 추천이 1개 이상인 트랙 수 / 추천 행 수 | ✓ | ✓ (현재 시점 값, 태그 `as_of`) |
| `score.singing.count` / `.null_count` / `.min` / `.p50` / `.mean` / `.max` | 후보 트랙 `confidence`(PANNs 가창 점수의 길이 가중 평균). 정확도·확률 아님 | ✓ | ✓ |
| `loudness.values` | 저장된 1초 음량 개수 | ✓ | ✓ |
| `resource.children_cpu_seconds` / `resource.children_max_rss_mib` | `resource.getrusage(RUSAGE_CHILDREN)` 차이(Linux). 다른 OS는 결측 | ✓ | 결측 |

`tracks.*`와 `suggestions.*`는 Run을 쓰는 시점의 DB 값이다. 사용자가 이후 수정하면 달라질 수 있어 `summary.json.as_of`에 시각을 남긴다.

## 4. 추적 상태 테이블 — **Draft (공용 DB 모델, 소유권 결정 필요)**

```python
class TrackingState(StrEnum):
    ACTIVE = "active"  # 분석 진행 중, Run 생성·진행 전송 대상
    TERMINAL_PENDING = "terminal_pending"  # 종료 커밋 완료, 최종 기록 전송 대상
    FINALIZED = "finalized"  # MLflow에 최종 기록 완료


class AnalysisTrackingRecord(Base):
    __tablename__ = "analysis_tracking"

    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), primary_key=True)
    state: Mapped[TrackingState] = mapped_column(_str_enum(TrackingState))
    run_id: Mapped[str | None] = mapped_column(default=None)
    stage_times: Mapped[dict[str, str]] = mapped_column(JSON, default=dict)  # 단계 → ISO UTC
    measurements: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)  # 청크 시간·자원·복구 수
    attempts: Mapped[int] = mapped_column(default=0)
    next_attempt_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    lease_until: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    last_error: Mapped[str | None] = mapped_column(default=None)  # 오류 종류·HTTP 상태만, 200자 이하
```

**원자성 규칙**

1. 작업 시작: `process_youtube_job`의 `DOWNLOADING` 커밋(pipeline.py 202–203)과 `_extract_chunks_and_finish`의 `EXTRACTING_AUDIO`
   커밋(86–87) **직전에** `begin_tracking(session, source)`가 행을 추가(이미 있으면 그대로)하고 단계 시각을 넣는다. 커밋은 기존 코드가 한다.
2. 단계 시각: `SEGMENTING` 커밋(108–109), `finalize_source` 진입에 `record_stage(session, source_id, stage)` — 커밋하지 않음.
3. 종료: `finalize_source`의 `notify_job_finished` 옆(169)과 두 실패 분기(215, 242)에서 `mark_terminal(session, source)`가
   `state=terminal_pending`, `next_attempt_at=now`, 종료 시각을 넣는다. **종료 상태와 같은 커밋**(182, 216, 243)에 들어간다.
4. `remove_source_dir`(183, 217, 244)는 지금처럼 커밋 뒤 바로 돈다. 추적 코드는 그 사이에 네트워크를 부르지 않는다.
5. 추적이 꺼져 있으면 1–3은 아무것도 하지 않는다(행을 만들지 않음).

추적 쓰기가 예외를 내면 분석 커밋까지 실패하는 위험을 막기 위해 1–3은 메모리 객체 갱신만 하고(쿼리 1회 이하), 예외를 삼키지 않는다.
대신 단위 테스트로 "추적 켜짐/꺼짐 모두 기존 종료 상태·알림·음량·오디오 삭제 결과가 같다"를 고정한다.

**전송 규칙 (`sender.py`)**

- 프로세스당 데몬 스레드 1개, 10초 간격. 대상: `state != finalized` 이고 `next_attempt_at <= now`.
- 리스: `UPDATE analysis_tracking SET lease_until=now+120s WHERE source_id=? AND (lease_until IS NULL OR lease_until < now)`의
  영향 행이 1일 때만 진행한다. 여러 프로세스·재시작이 겹쳐도 한 행은 한 전송자만 다룬다.
- Run 얻기: `run_id`가 있으면 사용. 없으면 `runs/search`로 `tags."tracksync.analysis_key" = '<key>'`를 찾고, 없을 때만
  `runs/create`. 찾은 Run이 2개 이상이면 가장 이른 `start_time`을 쓰고 `last_error=duplicate_runs`를 남긴다.
  만든 직후 `run_id`를 커밋한다. 생성과 커밋 사이에 죽어도 다음 시도는 검색으로 같은 Run을 찾는다.
- 종료 전송 순서: `log-batch`(파라미터는 결정적 값이라 재전송해도 같음, 지표는 `timestamp=종료 시각 ms`, `step=0`) →
  artifact PUT(같은 경로 덮어쓰기) → `runs/update`(상태·end_time) → `set-tag tracksync.finalized=true` → DB `state=finalized`.
  중간 실패는 다음 시도에서 처음부터 다시 한다(모두 멱등).
- 실패: `attempts += 1`, `next_attempt_at = now + min(30s × 2^(attempts-1), 3600s)`, 리스 해제. 횟수 제한은 두지 않는다.
- 진행 중(`active`) 행은 Run 생성과 `progress.chunks_done`(step=done 수) 기록만 한다. 실패해도 종료 전송에 영향이 없다.
- 4xx 중 400(`INVALID_PARAMETER_VALUE`)은 페이로드 버그이므로 `last_error`에 남기고 백오프한다(데이터를 바꿔 재시도하지 않음).

## 5. MLflow REST (확정 후보)

기준 `<uri>/api/2.0/mlflow/`, JSON POST. 타임아웃은 연결·읽기 모두 `timeout_seconds`. 리다이렉트 따르지 않음.

| 용도 | 호출 |
|---|---|
| 실험 | `GET experiments/get-by-name?experiment_name=` → 없으면 `POST experiments/create {name}` |
| 중복 검색 | `POST runs/search {experiment_ids:[id], filter:"tags.\"tracksync.analysis_key\" = '<key>'", max_results:2}` |
| 생성 | `POST runs/create {experiment_id, run_name, start_time, tags}` — 응답 `run.info.artifact_uri` 보관 |
| 기록 | `POST runs/log-batch {run_id, metrics, params, tags}` — 요청당 파라미터 ≤100, 태그 ≤100, 지표 ≤1000, 키·값 ≤250자 |
| artifact | `PUT <uri>/api/2.0/mlflow-artifacts/artifacts/<artifact_uri에서 mlflow-artifacts:/ 뒤 경로>/<파일>` |
| 종료 | `POST runs/update {run_id, status, end_time}`, `POST runs/set-tag {run_id, key, value}` |

REST에는 생성 멱등 키가 없다(공식 문서 확인, RESEARCH.md). 그래서 검색 후 생성 + DB의 `run_id` + 리스로 중복을 막는다.

## 6. artifact (확정 후보, 값 정의 중 coverage는 Draft-D)

| 경로 | 형식 | 내용 |
|---|---|---|
| `summary.json` | JSON | `schema_version`, `analysis_key`, `run_kind`, `as_of`, 파라미터·지표, `missing: {name: reason}`, `evaluation`(10절) |
| `config.json` | JSON | 3절 파라미터 + 출처(`code_constant` \| `db` \| `missing`) |
| `segments.csv` | CSV | `start_seconds,end_seconds,label,confidence,model` (병합 뒤) |
| `tracks.csv` | CSV | `prediction_key,start_seconds,end_seconds,kind,method,singing_score,title_present,suggestion_count` — 제목·아티스트·메모 원문 없음 |
| `loudness.json` | JSON | `{"unit":"0-100 per second","values":[…]}` 또는 `null` |
| `singing_score_hist.json` | JSON | 폭 0.01, 0–1 구간 100칸 개수 + `null_count` |
| `plots/waveform.svg` | SVG | 1초 음량 그대로(최대 2000열, 각 열은 그 구간의 최솟값·중앙값·최댓값 띠) |
| `plots/label_timeline.svg` | SVG | 라벨별 띠 4줄, 영상 길이 축 |
| `plots/distributions.svg` | SVG | 가창 점수 히스토그램, 청크 시간 분포 |
| `report.html` | HTML | 위 SVG 인라인 + 요약 표 + 결측 표. 외부 스크립트·폰트·이미지 URL 없음 |

그래프는 표준 라이브러리 문자열로 SVG를 만든다(새 의존성 없음). 모든 artifact는 앱 DB에서 다시 만들 수 있으므로 오디오가
지워진 뒤에도, MLflow가 오래 내려가 있어도 손실되지 않는다.

**금지 필드**: `source_url`, `title`(영상), `channel_name`, `thumbnail_url`, `user_id`, `email`, `note`, 트랙 `title`·`artist` 원문,
토큰·비밀. `payload.py`가 허용 목록으로만 만들고, 테스트가 금지 문자열 부재를 검사한다.

## 7. 소급 등록 CLI (확정 후보)

```text
python -m setlister.tracking.backfill --source-id 1 [--dry-run] [--database sqlite:////srv/tracksync/setlister.db]
```

- DB는 `sqlite:///file:<path>?mode=ro&uri=true`로 연다. 쓰기 시도는 SQLite가 거절한다. `analysis_tracking`도 쓰지 않는다.
- 종료 상태(`done`/`partial`/`failed`)가 아니면 종료 코드 2로 거절한다.
- `--dry-run`: 3절 페이로드와 결측 목록, 만들 artifact 경로·크기를 JSON으로 출력하고 네트워크를 부르지 않는다.
- 실제 등록: 5절 검색으로 같은 키 Run이 있으면 만들지 않고 `{"status":"exists","run_id":…}` 출력. 없으면 생성·기록·종료.
  태그 `run_kind=backfill`, `analysis_created_at`(원래), `registered_at`(지금)을 구분한다.
- 앱 컨테이너 안에서 실행: `dc exec backend python -m setlister.tracking.backfill --source-id 1 --dry-run`.

## 8. Dev Compose 오버레이와 접속 (확정 후보, Dev 미검증)

새 파일 `deploy/compose.mlflow.yaml`. 기존 `deploy/compose.yaml`은 바꾸지 않는다. Dev에서만
`docker compose -p tracksync-dev -f deploy/compose.yaml -f deploy/compose.mlflow.yaml …`로 합친다.

```yaml
x-logging: &logging
  driver: json-file
  options: {max-size: 10m, max-file: "3"}

services:
  mlflow:
    image: ghcr.io/mlflow/mlflow:v3.18.2@sha256:<T에서 docker buildx imagetools inspect로 고정>
    command:
      - mlflow
      - server
      - --host=0.0.0.0
      - --port=5000
      - --workers=1
      - --backend-store-uri=sqlite:////mlflow/mlflow.db
      - --artifacts-destination=/mlflow/artifacts
      - --serve-artifacts
      - --allowed-hosts=mlflow:5000,127.0.0.1:5000,localhost:15000,127.0.0.1:15000
      - --cors-allowed-origins=http://localhost:15000,http://127.0.0.1:15000
    environment:
      MLFLOW_DISABLE_TELEMETRY: "true"
    ports: ["127.0.0.1:15000:5000"]
    volumes:
      - {type: bind, source: "${TRACKSYNC_STATE_DIR:?set TRACKSYNC_STATE_DIR}/mlflow", target: /mlflow,
         bind: {create_host_path: false}}
    mem_limit: 1g
    cpus: 1.0
    pids_limit: 256
    healthcheck:
      test: [CMD, python, -c, "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/version', timeout=3).close()"]
      interval: 15s
      timeout: 5s
      retries: 8
      start_period: 30s
    restart: unless-stopped
    logging: *logging

  backend:
    environment:
      SETLISTER_TRACKING_URI: http://mlflow:5000
      SETLISTER_TRACKING_SALT: ${SETLISTER_TRACKING_SALT:?set SETLISTER_TRACKING_SALT}
      SETLISTER_GIT_SHA: ${TRACKSYNC_GIT_SHA:-}
```

- 백엔드에 `depends_on: mlflow`를 **두지 않는다**. MLflow가 안 떠도 백엔드·분석은 시작한다.
- 버전: 연구 환경 3.18.0과 같은 마이너의 최신 패치 `v3.18.2`. 3.19.0은 2026-12-21 공개라 안정화 관찰 기간이 없다(Q4).
- 이미지 사용자·쓰기 권한, `/version` 응답, 기본 이미지의 SQLite 지원은 T(Compose) VERIFY에서 `docker run --rm`으로 확인한다.
- 상태 디렉터리: `sudo install -d -m 0750 "$TRACKSYNC_STATE_DIR/mlflow" "$TRACKSYNC_STATE_DIR/mlflow/artifacts"`(소유자는 이미지 UID 확인 뒤).
- 관리 UI 접속(운영자 PC, IAP 경유 SSH 포트 포워딩. VM loopback에만 열려 있으므로 `start-iap-tunnel`이 아니라 SSH `-L`을 쓴다):

```bash
gcloud compute ssh tracksync-test --project tracksync-516502 --zone asia-northeast3-a \
  --tunnel-through-iap -- -N -L 127.0.0.1:15000:127.0.0.1:15000
# 브라우저: http://localhost:15000
```

  필요 권한 `roles/iap.tunnelResourceAccessor`와 SSH 로그인 권한, 방화벽은 tcp:22를 `35.235.240.0/20`에서만 허용.
  로컬 포트 15000은 allowed-hosts와 묶여 있으므로 바꾸면 오버레이도 바꾼다.
- 백업: `sqlite3 "$TRACKSYNC_STATE_DIR/mlflow/mlflow.db" ".backup '<dest>/mlflow-<ts>.db'"` + `tar -C … mlflow/artifacts`.
  앱 백업(`deploy/README.md`)과 별도 파일로 둔다.

## 9. 구간 집계 계약 — **Draft (D 소유, A는 기록만)**

입력: 병합 뒤 구간(영상 초), 영상 길이 `D = sources.duration_seconds`, 청크 상태·범위, 분류기 이름.
모든 값의 단위는 **초**(float), 비율은 0–1 float. 화면 % 변환·반올림은 B/C가 한다.

| 이름 | 정의 |
|---|---|
| `raw_seconds[L]` | 라벨 L 행의 `end−start` 합(자르지 않음) |
| `clipped_seconds[L]` | 각 행을 `[0, D]`로 자른 길이의 합 |
| `out_of_range_seconds[L]` | `raw − clipped` |
| `union_seconds[L]` | 잘라낸 L 구간들의 합집합 길이 |
| `covered_seconds` | 모든 라벨 합집합 길이 |
| `overlap_seconds` | 2개 이상 라벨이 동시에 있는 시간 |
| `double_count_seconds` | `Σ_L union_seconds[L] − covered_seconds` |
| `unprocessed_seconds` | 실패 청크 범위 합집합 − 성공 청크 범위 합집합 |
| `unclassified_seconds` | `D − len(covered ∪ unprocessed)` (처리됐지만 어떤 라벨도 없는 시간) |
| `share_of_duration[L]` | `union_seconds[L] / D` |

- 분모는 항상 영상 길이 `D`다. 라벨 합계를 분모로 쓰지 않는다. 라벨이 겹치므로 `Σ share`는 1이 아닐 수 있고 억지로 맞추지 않는다.
- 불변식: `|covered ∪ unprocessed| + unclassified = D`(허용 오차 1e-6), `Σ union ≥ covered`.
  병합 간격 10초가 실패 청크의 짧은 틈을 건너 이을 수 있으므로 `covered`와 `unprocessed`는 겹칠 수 있다(그 겹침도 별도 값 `covered_unprocessed_seconds`로 남긴다).
- **null과 0**: `D`가 없거나 0 이하 → 비율과 `clipped`·`unclassified` 계열은 `null`(이유 `no_duration`).
  분류기가 `stub`이면 라벨 시간은 `null`(이유 `classifier_stub`). PANNs가 돌았고 찾은 것이 없으면 `0`.
- MLflow 지표 키: `coverage.<L>.raw_seconds`, `.union_seconds`, `.share_of_duration`, `coverage.covered_seconds`,
  `coverage.overlap_seconds`, `coverage.double_count_seconds`, `coverage.unprocessed_seconds`, `coverage.unclassified_seconds`.
  null은 키를 쓰지 않고 `missing`에 이유를 남긴다.
- B/C 표시 의미: "가창 감지 N%" = `share_of_duration[singing]` × 100. "영상 중 이 라벨이 하나라도 감지된 시간의 비율"이며
  정확도·신뢰도가 아니다. 현재 프론트 `segmentShares`(`frontend/src/lib/segments.ts` 44–56)는 라벨 `raw` 합을 분모로 쓰므로 이 정의와 다르다.
- 분석 1 기준값(핸드오프, 재조회 필요): raw 가창 14,390·대화 9,027·BGM 4,549·허밍 2, 합 27,968 > D 21,845.
  `Σraw − D = Σout_of_range + Σ(clipped − union) + double_count − unclassified − |unprocessed − covered|`이므로
  차이 6,123초는 여러 항의 합이며 그 자체로 중복 시간이 아니다.
- 계산 함수 위치·이름은 D가 정한다. A는 `payload.py`에서 그 함수를 호출만 한다(제안: `segmentation/coverage.py`의 `segment_coverage(...)`).

## 10. 평가 기록과 정답 부재 — **Draft (E와 합의)**

```python
class RevisionKind(StrEnum):
    NONE = "none"
    UPDATED = "updated"
    DELETED = "deleted"
    CONFIRMED_SUGGESTION = "confirmed_suggestion"


class VerifiedStatus(StrEnum):
    ABSENT = "absent"  # 검증 정답 없음 (기본)
    VERIFIED_SONG = "verified_song"  # 검증된 곡 song_id 있음
    VERIFIED_NONE = "verified_none"  # 검증 결과 곡이 아님


class PredictionRow(BaseModel):  # frozen, extra forbid
    prediction_key: str  # sha256(f"{analysis_key}:{start:.3f}:{end:.3f}") hex 앞 16자
    start_seconds: float
    end_seconds: float | None
    singing_score: float | None
    suggested_song_ids: list[str]  # 순위 순, 없으면 []
    auto_song_id: str | None  # 자동 채움(method=embedding)일 때만


class RevisionRow(BaseModel):
    prediction_key: str | None  # 연결 실패면 None
    kind: RevisionKind
    confirmed_song_id: str | None  # 지금 DB로는 항상 None — 아래 한계
    at: datetime


class VerifiedLabel(BaseModel):
    prediction_key: str
    status: VerifiedStatus
    song_id: str | None
    evidence_ref: str | None  # 검수 기록 참조. ABSENT면 None


class EvaluableMetric(BaseModel):
    status: Literal["evaluated", "not_evaluable"]
    value: float | None
    numerator: int | None
    denominator: int
    reason: Literal["no_verified_labels", "empty_denominator"] | None
```

- **예측**: 종료 시점 후보 트랙과 추천. `tracks.csv`의 `prediction_key`로 고정한다.
- **사용자 수정**: `track_corrections`. 연결은 `before_json.method == "segment"`이고 `start_time`·`end_time`이 예측과 1e-3초 안에서
  같은 경우. 여러 개거나 없으면 `prediction_key=None`, 개수를 `evaluation.unlinked_revisions`로 센다.
  사용자 수정은 **정답이 아니다**. `user_revision_rate`(수정된 예측 / 예측)와 `user_agreement`(확정한 추천이 1위였던 비율)는
  별도 이름으로만 쓰고 accuracy·precision이라고 부르지 않는다.
- **검증 정답**: 서비스 DB에는 아직 없다 → 모든 행 `ABSENT`. 연구 MLflow의 gold Dataset을 서비스 정답으로 가져오지 않는다.
- 정확도 계열(`top1_accuracy`, `accepted_precision`, `correct_song_recall`, `none_rejection`)은 `VERIFIED_*`만 분모에 넣는다.
  검증 정답이 0건이면 `status=not_evaluable, value=null, reason=no_verified_labels`. 분모가 0이면 `empty_denominator`.
- **현재 DB 한계(E 결정 필요)**: 추천 확정(`confirm_track_suggestion`, service.py 164–197)은 고른 `song_id`를 남기지 않는다.
  후보 재생성(231–251)은 추천을 지우고 수정 기록의 `track_id`를 비운다. 정확한 연결에는 수정 기록에 `prediction_key`·`song_id`를
  남기는 변경이 필요하다(DB 모델, E 또는 총괄 소유). 089는 그 전까지 시간 일치 연결과 `unlinked_revisions`로만 기록한다.

## 11. 소유권 후보 (이번 단계 편집 없음)

| 파일 | 필요한 변경 | 제안 소유 |
|---|---|---|
| `src/setlister/db/models.py` | `TrackingState`, `AnalysisTrackingRecord` 추가 | 총괄 지정 필요 (A 제안) |
| `src/setlister/api/main.py` | lifespan에서 설정 읽기·전송 스레드 시작 | 총괄 지정 필요 (A 제안) |
| `src/setlister/ingest/pipeline.py` | 4절 1–3의 호출 4–6줄 | A (배정됨) |
| `src/setlister/ingest/orchestrator.py` | 청크 제출→결과 시간 수집 | A 제안 |
| `src/setlister/ingest/resume.py` | 복구 횟수 +1 | A 제안 |
| `tests/test_architecture.py` | `DOMAIN_PACKAGES`에 `tracking` 추가 | 총괄 지정 필요 |
| `docs/erd.md`, `docs/prd.md` | 새 테이블, 운영 관측 FR | 공용 문서, 총괄 조율 |
| `deploy/compose.mlflow.yaml`, `deploy/README.md` MLflow 절 | 새 오버레이·운영 절차 | A |
| 의존성·락파일 | 변경 없음 (`httpx` 기존) | — |

## 미결 사항

| # | 질문 | 추천안 | 결정 주체 |
|---|---|---|---|
| Q1 | PRD에 운영 관측 FR이 없다. 새 FR(예: FR-19 "분석 실행 기록")을 추가할까 | 추가 | 사용자·총괄 |
| Q2 | 추적 지속 상태를 앱 DB 새 테이블로 둘까 (대안: 파일 outbox, 무상태 재조정 — RESEARCH.md 3절) | 새 테이블 `analysis_tracking` | 총괄(DB 소유) |
| Q3 | 9절 분모·null 규칙과 B/C 표시 의미 | 영상 길이 분모, 합집합, 9절대로 | D·B·C |
| Q4 | 이미지 버전 | `v3.18.2` digest 고정 (3.19.0 보류) | 사용자 |
| Q5 | 영상 제목·채널명·사용자 입력 곡명을 artifact에서 뺄까 | 뺀다(`title_present`만) | 사용자 |
| Q6 | 수정 기록에 `prediction_key`·확정 `song_id`를 남기는 DB 변경 | E 스펙에서 추가 | E·총괄 |
| Q7 | lifespan·`test_architecture.py`·`models.py` 편집 소유 | A에 위임 | 총괄 |
