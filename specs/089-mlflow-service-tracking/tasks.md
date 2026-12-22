# 089 태스크

규칙: 태스크 하나 = 한 문장 동작 하나 = 테스트 함수 1~2개 = 소스 파일 1~2개 = 커밋 하나 (CONTRIBUTING.md 5.1).

이 스펙의 태스크는 **T1** 하나다. 새 기능 모듈 `src/setlister/tracking/config.py`와 아키텍처 테스트 등록만 바꾸며, 로컬 합성 입력만으로 검증한다.
T2 이후 초안은 맨 아래 "후속 연동 태스크"에 원문 그대로 보존했다. 그 절의 항목은 이 스펙의 태스크가 아니며 인계하지 않는다
(spec.md "후속 연동" X1~X8에서 별도 스펙·관문으로 확정한 뒤 다시 배정한다). 구현 위임은 총괄이 따로 배정한다.

## 공통

- VERIFY(백엔드): `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` — 라인·브랜치 100%.
- 새 패키지 `src/setlister/tracking/`은 `setlister.api`·numpy·torch·mlflow를 import하지 않는다. HTTP는 `httpx`만.
- 테스트는 실제 MLflow·네트워크·`data/`를 쓰지 않는다. REST 테스트는 `httpx.MockTransport`(unit) 또는 테스트 안에서
  띄우는 `http.server` 스레드(integration, 포트 0으로 임의 할당 — 고정 포트 금지).
- 비밀(salt) 값은 테스트에서도 고정 더미(`b"x" * 32`)만 쓰고 어떤 출력에도 나오지 않는지 검사한다.
- 새 의존성 없음. `pyproject.toml`·`uv.lock`을 바꾸지 않는다.

## 수용 기준 → 태스크

| AC | 태스크 |
|---|---|
| AC-1, AC-2, AC-2a | T1 |

## 태스크

### T1 환경변수에서 추적 설정을 읽고 URI가 없으면 꺼진다
- 담당: Codex
- 관문: **확정(2026-12-22 총괄 검토), 이 범위 미결 없음.** 다른 태스크·공용 결정과 독립이다.
- AC: AC-1, AC-2, AC-2a
- 테스트: unit — tests/test_tracking_config.py::test_tracking_is_disabled_without_uri, tests/test_tracking_config.py::test_valid_tracking_config_is_parsed, tests/test_tracking_config.py::test_invalid_tracking_config_is_rejected, tests/test_architecture.py::test_every_domain_package_is_covered_by_the_layering_guards
- 수정 파일: src/setlister/tracking/__init__.py, src/setlister/tracking/config.py
- 메모:
  - 기준은 contract.md **2절 전체**(표·꺼짐·URI 규칙 1–7·오류 메시지·코드 블록). 값·문구는 그대로 복사한다. `analysis_key`는 후속 연동 X1-Key라 만들지 않는다.
  - 테스트 함수가 3개인 이유: 꺼짐 / 정상 파싱 / 거절이 서로 다른 동작이다. 거절은 `pytest.mark.parametrize` 한 함수로 묶는다.
  - `test_tracking_is_disabled_without_uri`: `{}`와 `{"SETLISTER_TRACKING_URI": ""}` → `None`. URI가 없을 때 `SETLISTER_TRACKING_SALT="short"`,
    `SETLISTER_TRACKING_TIMEOUT_SECONDS="abc"`가 있어도 `None`(꺼짐이면 다른 변수를 검증하지 않음).
  - `test_valid_tracking_config_is_parsed`: URI `http://mlflow:5000/` + salt `"x" * 32` → `uri == "http://mlflow:5000"`,
    `experiment == "TrackSync/service-analysis-dev"`, `timeout_seconds == 5.0`, `git_sha is None`, `salt == b"x" * 32`, `"x" * 32 not in repr(config)`.
    추가로 `https://mlflow.internal`, `http://127.0.0.1:15000`, timeout `"30"`, git sha `"abc1234"`, 실험 `TrackSync/service-x`가 통과.
  - `test_invalid_tracking_config_is_rejected`(parametrize, 각 경우 `TrackingConfigError`): URI ` ` (공백만), `ftp://mlflow:5000`, `HTTP://mlflow:5000`,
    `http://`, `http://:5000`, `http://user:pw@mlflow:5000`, `http://@mlflow:5000`, `http://mlflow:`, `http://mlflow:abc`, `http://mlflow:0`,
    `http://mlflow:70000`, `http://mlflow:5000/api`, `http://mlflow:5000?x=1`, `http://mlflow:5000#a`, `http://mlf low:5000`,
    회귀(2026-12-22 검토 보완) `http://mlflow:5000?`, `http://mlflow:5000#`, `"http://mlflow:5000"`(DEL 포함 호스트);
    salt 없음, salt 31바이트; 실험 `TrackSync/recognition-validation`, `TrackSync/service-`, ` TrackSync/service-x`;
    timeout `0`, `-1`, `30.5`, `nan`, `inf`, `abc`; git sha `XYZ`, `abc12`(6자), 41자 hex.
    각 경우 `str(error)`에 salt 문자열과 URI 원문(`user:pw` 포함)이 없고 `error.__cause__ is None`.
    회귀 3건은 문구를 정확히 비교한다: `?`·`#` 두 건은 `SETLISTER_TRACKING_URI cannot have a non-root path, query, or fragment`,
    DEL 건은 `SETLISTER_TRACKING_URI must not contain whitespace or control characters`. 세 건 모두 메시지에 URI 원문과 ``가 없다.
  - 검토 보완(`--fix`) 범위: `src/setlister/tracking/config.py`의 URI 검사(규칙 1에 `ord == 0x7f`, 규칙 6에 원문 `?`·`#` 검사)와
    `tests/test_tracking_config.py`의 `test_invalid_tracking_config_is_rejected` parametrize 회귀 3건·정확 문구 단언만 바꾼다.
    `test_valid_tracking_config_is_parsed`의 정상 URI 3건은 그대로 통과해야 한다. 새 함수·새 파일·다른 규칙 변경 없음. 커밋 제목 `fix(tracking): reject empty query/fragment markers and DEL in tracking URI`.
  - 공통 정상값은 테스트 안의 dict 상수(URI `http://mlflow:5000`, salt `"x" * 32`)에서 한 키만 바꿔 만든다. 실제 환경변수·`.env`를 읽지 않는다.
  - `tests/test_architecture.py`는 `DOMAIN_PACKAGES` 튜플에 `"tracking"`만 추가한다(다른 줄 변경 금지). 새 패키지가 생기면 기존
    `test_every_domain_package_is_covered_by_the_layering_guards`가 깨지므로 이 태스크에서 함께 고친다(A 소유로 배정됨).
  - 표준 라이브러리만(`dataclasses`, `math`, `re`, `urllib.parse`, `collections.abc.Mapping`). `Any`·맨 컬렉션·`# type: ignore` 금지.
  - 이 태스크는 앱 어디에서도 설정을 호출하지 않는다. 기능 모듈 밖 제품 로직(`ingest/`, `api/`, `db/`)을 바꾸지 않는다.
- VERIFY: `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q` (라인·브랜치 100%)
- 커밋: feat(tracking): read service tracking config from the environment
- [x] RED  - [x] GREEN  - [x] VERIFY  - [x] COMMIT  (`141b3d4`, 검토 보완 `6b002fe`; Claude 독립 VERIFY 1241 passed·100%, E2E 7 passed·1 skipped(PANNs 체크포인트 없음))

## 후속 연동 태스크 (이 스펙 범위 밖 — 원문 보존, 인계 금지)

아래는 643282b 시점의 분해 초안이다. 번호·AC는 spec.md "후속 수용 기준 초안"을 가리키며, 후속 스펙에서 다시 확정한다.

### 후속 AC → 태스크 초안

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T1 |
| AC-2a | T1 |
| AC-3 | T2 |
| AC-4 | T3 |
| AC-5 | T5 |
| AC-6 | T4 |
| AC-7 | T9 |
| AC-8 | T10 |
| AC-9 | T11 |
| AC-10 | T6 |
| AC-11 | T6 |
| AC-12 | T7, T8 |
| AC-13 | T12 |
| AC-14 | T13 |
| AC-15 | T14 |
| AC-16 | T15 |
| AC-17 | T16 |
| AC-18 | T17 |

#### 후속-T2 salt와 분석 id·생성 시각으로 익명 분석 키를 만든다
- 담당: Codex
- AC: AC-3
- 테스트: unit — tests/test_tracking_config.py::test_analysis_key_is_stable_and_salted
- 수정 파일: src/setlister/tracking/config.py
- 메모: contract.md 2절 `analysis_key`. HMAC-SHA256(`hmac`, `hashlib`), 입력 `f"source:{source_id}:{iso}"`, tz 없는 datetime은 UTC로 간주해
  `datetime.isoformat(timespec="microseconds")`(`+00:00`). 결과 hex 앞 32자. salt 32바이트 미만이면 `TrackingConfigError`.
  같은 입력 → 같은 값, salt/created_at/source_id 하나만 달라도 다른 값을 각각 검사한다.
- 커밋: feat(tracking): derive an anonymous analysis key
- (후속 연동 — 이 스펙에서 인계하지 않음)

#### 후속-T3 허용 목록으로만 기록 태그·파라미터를 만들어 금지 필드를 막는다
- 담당: Codex
- AC: AC-4
- 테스트: unit — tests/test_tracking_payload.py::test_payload_never_contains_forbidden_fields
- 수정 파일: src/setlister/tracking/payload.py
- 메모: contract.md 3절 태그 표와 6절 금지 필드. 입력은 DB 레코드가 아닌 순수 값 객체(`AnalysisFacts`, frozen pydantic)로 받는다.
  테스트는 URL·이메일·영상 제목·채널명·메모·트랙 제목 문자열을 넣고 결과(태그·파라미터 dict와 `json.dumps`)에 그 문자열이 없음을 검사한다.
  값 250자 초과는 `ValueError`. 제외 목록은 확정(원음·URL·제목·채널명·사용자 입력 곡명·메모·비밀). 세부 태그 목록은 3절 확정 뒤 메모에 옮긴다.
- 커밋: feat(tracking): build run tags and params from an allow-list
- (후속 연동 — 이 스펙에서 인계하지 않음)

#### 후속-T4 REST 호출이 타임아웃 안에 `TrackingTransportError`로 끝난다
- 담당: Codex
- AC: AC-6
- 테스트: integration — tests/test_tracking_rest.py::test_unresponsive_server_times_out
- 수정 파일: src/setlister/tracking/rest.py
- 메모: contract.md 5절. `httpx.Client(timeout=config.timeout_seconds, follow_redirects=False)`. 연결 오류·타임아웃·5xx·잘못된 JSON은
  `TrackingTransportError`(응답 본문을 메시지에 넣지 않음, 상태 코드·엔드포인트 이름만). 테스트 서버는 응답 전에 대기하는
  `http.server` 스레드(포트 0), 타임아웃 0.2초로 1초 안에 끝나는지 본다. 백오프 계산은 T10.
- 커밋: feat(tracking): call the MLflow REST API with a bounded timeout
- (후속 연동 — 이 스펙에서 인계하지 않음)

#### 후속-T5 분석 키로 기존 Run을 찾고 없을 때만 만든다
- 담당: Codex
- AC: AC-5
- 테스트: integration — tests/test_tracking_rest.py::test_get_or_create_run_reuses_existing_run
- 수정 파일: src/setlister/tracking/rest.py
- 메모: `experiments/get-by-name`→없으면 `experiments/create`, `runs/search` 필터 `tags."tracksync.analysis_key" = '<key>'`·`max_results=2`,
  없을 때만 `runs/create`. 2개 이상이면 `start_time`이 가장 이른 것. 가짜 서버가 받은 요청 경로 목록으로 `runs/create` 호출 수(0 또는 1)를 검사한다.
- 커밋: feat(tracking): reuse the run of an analysis key
- (후속 연동 — 이 스펙에서 인계하지 않음)

#### 후속-T6 끝난 분석의 사실로 파라미터·지표·결측 목록을 만든다
- 담당: Codex
- 차단: D 092 `segmentation/coverage.py` 통합, contract.md 3절 확정, panns 상수 위치
- AC: AC-10, AC-11
- 테스트: unit — tests/test_tracking_payload.py::test_live_params_use_code_constants, tests/test_tracking_payload.py::test_unmeasured_values_are_missing_not_zero
- 수정 파일: src/setlister/tracking/payload.py
- 메모: 상수는 import해서 쓴다(`PANNS_MODEL`·`PANNS_THRESHOLDS`·`PANNS_SMOOTH_SECONDS` — panns.py는 numpy를 import하므로 **상수만 옮길지 D/총괄과 결정**,
  `MERGE_GAP_SECONDS`·`MIN_CANDIDATE_SECONDS`, `MAX_CHUNK_WORKERS`). `chunks.retries`는 항상 missing `not_measured`. backfill 모드는 3절 표대로 결측.
- 커밋: feat(tracking): summarize an analysis into params, metrics and missing values
- (후속 연동 — 이 스펙에서 인계하지 않음)

#### 후속-T7 구간·트랙·음량으로 CSV·JSON artifact를 만든다
- 담당: Codex
- AC: AC-12
- 테스트: unit — tests/test_tracking_artifacts.py::test_tabular_artifacts_follow_contract_columns
- 수정 파일: src/setlister/tracking/artifacts.py
- 메모: contract.md 6절 `segments.csv`·`tracks.csv`·`loudness.json`·`seg_singing_score_hist.json`(092 `score_histogram` 결과 직렬화)의 열·키 그대로. `csv` 표준 모듈, 줄바꿈 `\n`.
  `prediction_key`는 10절 정의. 바이트(`bytes`)를 반환하고 파일을 쓰지 않는다.
- 커밋: feat(tracking): render tabular run artifacts
- (후속 연동 — 이 스펙에서 인계하지 않음)

#### 후속-T8 SVG 그래프와 외부 자원 없는 HTML 리포트를 만든다
- 담당: Codex
- AC: AC-12
- 테스트: unit — tests/test_tracking_artifacts.py::test_report_is_self_contained
- 수정 파일: src/setlister/tracking/artifacts.py
- 메모: 6절 `plots/*.svg`, `report.html`. 표준 라이브러리 문자열만. HTML에 `http://`·`https://`·`<script` 없음, 결측 표 포함을 검사한다.
  `xml.etree.ElementTree.fromstring`으로 각 SVG가 파싱되는지 확인.
- 커밋: feat(tracking): render svg plots and a self-contained report
- (후속 연동 — 이 스펙에서 인계하지 않음)

#### 후속-T9 분석 종료 커밋에 추적 상태가 함께 남는다
- 담당: Codex
- 차단: Q2(A 단일 편집, 스키마·SQLite 마이그레이션 검토 관문)
- AC: AC-7
- 테스트: integration — tests/test_tracking_state.py::test_terminal_commit_marks_tracking_pending
- 수정 파일: src/setlister/db/models.py, src/setlister/tracking/state.py (+ 연결은 T9b로 분리: src/setlister/ingest/pipeline.py)
- 메모: contract.md 4절 원자성 규칙 1–5. `finalize_source` 커밋에서 예외를 일으키면 추적 행도 없음을 함께 검사한다.
- 커밋: feat(tracking): record tracking state with the job's terminal commit
- (후속 연동 — 이 스펙에서 인계하지 않음)

#### 후속-T10 전송 실패는 백오프로 미루고 오디오 삭제를 막지 않는다
- 담당: Codex
- 차단: T9
- AC: AC-8
- 테스트: integration — tests/test_tracking_sender.py::test_failed_send_backs_off_and_audio_is_removed
- 수정 파일: src/setlister/tracking/sender.py
- 메모: 4절 전송 규칙(30초×2^(n−1), 최대 3600초, 리스 120초). 시계는 인자로 주입. 오디오 디렉터리 삭제는 기존 `remove_source_dir` 결과로 확인.
- 커밋: feat(tracking): retry failed sends with backoff
- (후속 연동 — 이 스펙에서 인계하지 않음)

#### 후속-T11 재시작·동시 전송에도 Run은 하나다 (lifespan 연결 포함)
- 담당: Codex
- 차단: T10, 추적 수명주기 조율 관문(`api/main.py`, A)
- AC: AC-9
- 테스트: integration — tests/test_tracking_sender.py::test_concurrent_senders_create_one_run
- 수정 파일: src/setlister/tracking/sender.py, src/setlister/api/main.py
- 메모: 스레드 2개가 같은 행을 동시에 처리 → 가짜 서버의 `runs/create` 1회, `runs/update` 상태 1종. lifespan은 설정 오류를 잡아 경고 후 끈다.
- 커밋: feat(tracking): send tracking records from a background thread
- (후속 연동 — 이 스펙에서 인계하지 않음)

#### 후속-T12 소급 CLI의 dry-run은 읽기 전용 DB로 요약만 출력한다
- 담당: Codex
- 차단: T6
- AC: AC-13
- 테스트: integration — tests/test_tracking_backfill.py::test_dry_run_reads_only_and_sends_nothing
- 수정 파일: src/setlister/tracking/backfill.py
- 메모: 7절. 임시 SQLite에 시드 → `mode=ro` URI로 열기 → 쓰기 시도가 실패함도 검사. 네트워크 호출 0(전송 객체를 주입해 호출 수 확인).
- 커밋: feat(tracking): preview a backfill from a read-only database
- (후속 연동 — 이 스펙에서 인계하지 않음)

#### 후속-T13 이미 등록한 분석은 다시 소급해도 새 Run이 없다
- 담당: Codex
- 차단: T5, T12
- AC: AC-14
- 테스트: integration — tests/test_tracking_backfill.py::test_backfill_twice_reuses_run
- 수정 파일: src/setlister/tracking/backfill.py
- 메모: 출력 `{"status":"exists","run_id":…}`. 태그 `run_kind=backfill`, `analysis_created_at`≠`registered_at`.
- 커밋: feat(tracking): register past analyses without duplicates
- (후속 연동 — 이 스펙에서 인계하지 않음)

#### 후속-T14 검증 정답이 없으면 정확도 계열은 평가 불가다
- 담당: Codex
- 차단: Q6·Q8(E 093 인식 모드, 수정 연결 메타데이터 — A·E 조율)
- AC: AC-15
- 테스트: unit — tests/test_tracking_evaluation.py::test_metrics_are_not_evaluable_without_verified_labels
- 수정 파일: src/setlister/tracking/evaluation.py
- 메모: 10절 DTO 그대로. 사용자 수정 2건·검증 0건 → `status="not_evaluable"`, `reason="no_verified_labels"`, `value=None`; `user_revision_rate`는 계산됨. 시간 일치는 `candidate_by_time`, 모호하면 `unresolved`이며 둘 다 평가에 들어가지 않음.
- 커밋: feat(tracking): separate predictions, user revisions and verified labels
- (후속 연동 — 이 스펙에서 인계하지 않음)

#### 후속-T15 Dev 오버레이가 고정 이미지·loopback·명시 Host로 MLflow를 띄운다
- 담당: Codex
- 차단: Q4
- AC: AC-16
- 테스트: integration — tests/test_deploy_mlflow_overlay.py::test_overlay_pins_image_and_binds_loopback
- 수정 파일: deploy/compose.mlflow.yaml
- 메모: 8절 YAML. 테스트는 `docker` 없이 파일을 파싱(`pyyaml`은 `uv.lock`에 pre-commit의 전이 의존성으로만 있고 직접 선언이 없다 —
  직접 의존으로 올릴지 총괄 결정, 아니면 정규식 검사)해
  `@sha256:` 포함, 포트 `127.0.0.1:`로 시작, allowed-hosts·cors에 `*` 없음, `mem_limit: 1g`, `--workers=1`, backend에 `depends_on` 없음을 검사.
  digest는 Claude가 `docker buildx imagetools inspect ghcr.io/mlflow/mlflow:v3.18.2`로 확인해 메모에 적은 뒤 인계한다.
- 커밋: feat(deploy): add the dev MLflow compose overlay
- (후속 연동 — 이 스펙에서 인계하지 않음)

#### 후속-T16 Dev 장애·재시작·동시 부하 검증
- 담당: Claude(총괄 배포 조율 뒤)
- AC: AC-17
- 메모: 컨테이너 재생성(`up -d --force-recreate mlflow`) 뒤 Run 유지, MLflow 정지 중 분석 → 오디오 삭제·재기동 뒤 1회 전송,
  백엔드 SIGKILL 재시작, 동시 분석 2건, `docker stats`·`du` 기록. 연구 서버는 접근하지 않는다.
- (후속 연동 — 이 스펙에서 실행하지 않음)

#### 후속-T17 분석 1 소급 등록과 DB 대조
- 담당: Claude(승인된 Dev 배포 뒤)
- AC: AC-18
- 메모: dry-run → 등록 → UI(IAP 터널)·REST `runs/get` 값과 앱 DB 읽기 결과(구간 179/401/281/2, 후보 121, 음량 21,846 등, 재조회값) 대조.
- (후속 연동 — 이 스펙에서 실행하지 않음)
