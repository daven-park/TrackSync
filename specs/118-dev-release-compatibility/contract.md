# 118 계약 — Dev 릴리스 e7ef372 호환 반영

이 계약은 **새 설계가 아니다.** Dev에 이미 배포된 동작(2절)을 받아들이고, 그 원본을 어떻게 넣고(1·3·4절) 무엇으로 증명하는지(5·6절) 고정한다.

## 1. 입력

| 항목 | 경로 (워크트리 `dev-integration` 기준) |
| --- | --- |
| Dev 원본 17개 | `../qa/.agent-reports/orca-handoff/dev-release-source/<저장소 경로>` |
| 해시 목록 | `../qa/.agent-reports/orca-handoff/dev-source.sha256` (`<sha256>  <저장소 경로>`, 328줄 중 17줄 사용) |
| 호환성 보고서 | `../tracksync-integration/.agent-reports/dev-compat.md` |

- 원본은 **LF**다. 복사는 바이트 복사(`cp` 또는 `Copy-Item`)만 쓴다 — 편집기 저장·`ruff format`·`prettier`로 원본을 다시 쓰지 않는다.
- 원본 디렉터리에 없는 파일(특히 `deploy/**`)은 가져오지 않는다.

## 2. 받아들이는 외부 동작 (Dev와 같음)

### 2.1 인증 요청 제한 (`api/auth_limits.py`, `routers/email_auth.py`)

| 경로 | 라우트 이름 | 분당 한도 (클라이언트 IP × 라우트) |
| --- | --- | --- |
| `POST /auth/signup` | `signup` | 5 |
| `POST /auth/verify/resend` | `resend_verification` | 5 |
| `POST /auth/login` | `login` | 10 |
| `POST /auth/password/forgot` | `forgot_password` | 5 |
| `POST /auth/password/reset` | `reset_password` | 10 |

- 창은 `monotonic() // 60`. 창이 바뀌면 전체 카운터를 비운다. 한도에 닿으면 `429 {"detail":"too many requests"}` + `Retry-After: ceil(60 - now % 60)`.
- 키가 `MAX_KEYS`(10000)개 찼으면 **새 키**의 첫 요청도 429. `request.client`가 없으면 키 호스트는 `"unknown"`.
- 의존성은 본문 검증보다 먼저 돈다 — 422가 될 요청도 한도를 쓴다.
- 클라이언트 IP는 ASGI 서버가 해석한 값이다(프록시 헤더 해석은 Dev 런처 몫, spec D8).

### 2.2 세션 토큰 (`api/auth.py` `decode_session_token`)

`sub`·`exp` 필수. `exp`가 `int`가 아니거나, `sub`가 정수 문자열이 아니거나, 정규 표기가 아니거나(`"01"`), `0 < id < 2**63` 밖이면 `401 {"detail":"invalid or expired session"}`.

### 2.3 메일 (`api/mailer.py`)

STARTTLS가 켜져 있으면 `smtp.starttls(context=<ssl.SSLContext>)`(기본 컨텍스트).

### 2.4 YouTube 진단 (`ingest/youtube.py`·`size_check.py`·`live.py`·`youtube_metadata.py`)

- 다운로드 argv: `["yt-dlp", "-f", "bestaudio", "-o", <template>, "--", url]`, `timeout=300`. 타임아웃 → `TransientError("yt-dlp failed to download: timeout")`, `OSError` → `RuntimeError("yt-dlp failed to download: runtime")`, 비정상 종료 → `"yt-dlp failed to download: <범주>"`(범주 `network`만 `TransientError`).
- `failure_category(stderr)` 범주: `rate`·`access`·`unavailable`·`format`·`network`·`runtime`·`unknown`(앞에서부터 첫 일치, `bytes`·`None` 허용).
- 결과 파일은 `.part`·`.ytdl`·빈 파일을 뺀다. 없으면 `RuntimeError("yt-dlp reported success but no output file found")`.
- **로그·예외 문구에 stderr 원문과 URL을 넣지 않는다**(서명된 미디어 URL 노출 방지). `report_failure(stage, stderr)`는 `"YouTube <stage>: <범주>"` 경고 한 줄.
- `probe_youtube`: 비정상 종료 시 `report_failure("lookup", …)`, 타임아웃·`OSError`는 각각 경고 후 기존 예외 문구. `probe_live`: `OSError`도 `LiveProbeError("could not read the stream")`, 비정상 종료 시 `report_failure("live", …)`.
- `lookup_title(source_url)`: `SETLISTER_YOUTUBE_API_KEY` 없으면 `None`. 있으면 YouTube Data API `videos`(키는 헤더 `X-Goog-Api-Key`, 3초). HTTP 오류·검증 실패(제목 1~200자)·id 불일치는 `None`.

### 2.5 작업 제출 (`routers/jobs.py`)

- `POST /jobs/youtube` 조회 실패: `lookup_title`이 제목을 주면 `422 {"detail":{"code":"audio_unavailable","title":<제목>}}`, 아니면 기존 문자열 detail.
- 두 제출 경로는 `background_tasks.add_task(enqueue, run_*_job, …)`로 공유 풀에 넣고, 응답 전에 `db.close()`.

### 2.6 공유 분석 큐 (`ingest/analysis_queue.py`)

`analyses = ThreadPoolExecutor(max_workers=2, thread_name_prefix="analysis")`. HTTP 제출(`enqueue`), 녹화 종료 분석(`monitor.finish_monitor`), 기동 복구(`resume._reprocess_in_background`)가 이 풀을 함께 쓴다. API 워커 하나 전제.

### 2.7 모니터 (`routers/monitors.py`, `ingest/monitor.py`)

- 시작: 녹화 중 확인 → 라이브 탐색(네트워크) → `INSERT … SELECT … WHERE NOT EXISTS(녹화 중)` `RETURNING`. 반환이 없으면 409 `"a monitor is already recording"`.
- 실행: 녹화 폴더 mkdir `OSError` → 모니터 `INTERRUPTED`·소스 `FAILED`·완료 알림·커밋 후 종료(측정기 없음). 폴링마다 커밋, 녹화 중 `expire_on_commit=False`, 종료 처리 전에 `True`로 복원.

### 2.8 청크 기록·PANNs

- `process_chunks`: 실행기를 모두 끝낸 뒤 **제출 순서대로** 상태·구간을 기록하고 마지막에 한 번 커밋.
- PANNs: 30초 창의 마지막 조각이 1초(32 kHz 샘플) 미만이면 0으로 채워 추론한다.

### 2.9 업로드 화면 (`frontend/src/components/submit-panel.tsx`)

YouTube 제출이 422(`audio_unavailable` 또는 문자열 `"could not read the YouTube video"`·`"YouTube video lookup timed out"`)이면 "파일 업로드로 계속" 뒤에 "결과에 YouTube 다시보기 연결" 체크박스(기본 꺼짐)를 보이고, 켜면 업로드 폼에 `youtubeUrl`을 붙인다. 탭을 바꾸면 연결이 풀린다.

## 3. `monitor.py` 병합본 (Dev 원본 → 후보, 이 차이만)

결과 파일: LF sha256 `c1f3a1a0a4996e980e5ddc89d7d7993ded838b80b2433faee5a9eec3bce9ca4a`, blob `08ef429c317ee053ff056dc47391b8c31ffeb0b7`. 설계 중 `ruff format --diff`·`ruff check` 통과 확인.

```diff
--- dev/src/setlister/ingest/monitor.py
+++ merged/src/setlister/ingest/monitor.py
@@ -75,6 +75,8 @@
     monitor: StreamMonitorRecord,
     reason: MonitorStopReason,
     processor: ChunkProcessor,
+    *,
+    timer_factory: Callable[[], pipeline.AnalysisTimer | None] | None = None,
 ) -> None:
     monitor.stop_reason = reason
     monitor.ended_at = datetime.datetime.now(datetime.UTC)
@@ -89,10 +91,21 @@
     source_id = source.id
     source.status = SourceStatus.QUEUED
     session.commit()
+    timer = None if timer_factory is None else timer_factory()
     try:
-        analyses.submit(
-            pipeline.process_upload_job, session, source_id, recording, processor=processor
-        ).result()
+        if timer is None:
+            analyses.submit(
+                pipeline.process_upload_job, session, source_id, recording, processor=processor
+            ).result()
+        else:
+            analyses.submit(
+                pipeline.process_upload_job,
+                session,
+                source_id,
+                recording,
+                processor=processor,
+                timer=timer,
+            ).result()
     except Exception:
         logger.exception("Could not analyse the recording for source %s", source.id)
 
@@ -169,7 +182,12 @@
             session.rollback()
             reason = MonitorStopReason.INTERRUPTED
         session.expire_on_commit = True
-        finish_monitor(session, source, monitor, reason, processor)
+        if pipeline.ANALYSIS_HOOKS is None:
+            finish_monitor(session, source, monitor, reason, processor)
+        else:
+            finish_monitor(
+                session, source, monitor, reason, processor, timer_factory=pipeline.fresh_analysis_timer
+            )
 
 
 def recover_monitors(session: Session) -> list[int]:
```

- 후보의 `from collections.abc import Callable`(이미 있음)를 쓴다 — Dev 원본에도 그 import가 남아 있다(`Callable`을 다른 곳에서 씀). 병합 뒤 `ruff check`가 미사용·누락 import를 보고하면 멈추고 보고한다.
- `pipeline.process_upload_job`은 호출 시점에 속성으로 찾는다(기존 `monkeypatch.setattr(pipeline, "process_upload_job", …)` 테스트 유지).
- 만드는 법: Dev 원본을 바이트 복사한 뒤 위 차이를 적용한다(`git apply` 또는 같은 편집). 결과 blob이 위 값과 다르면 커밋하지 않는다.

## 4. 바이트 대조 표

`sha256`은 Dev 원본(LF) = `dev-source.sha256`의 값, `blob`은 `git hash-object` 값. 태스크 열은 들어가는 커밋.

| 경로 | sha256 | blob | 태스크 |
| --- | --- | --- | --- |
| src/setlister/api/auth.py | f1c971974c64f0c209bcb1e9b205e94497adb394ac182127b1297f515f3210d9 | 3b89b2c00d20401074eef5759472e62db2fdcc9f | T1 |
| src/setlister/api/auth_limits.py | b1137b2be1f17ecd8bd46ce239a8f602d9bd61b71b79aecb61918df24b13b2a6 | b764f2f6214d92d082a007f3ae33bda5959fecf5 | T1 |
| src/setlister/api/mailer.py | 1ee4a6a0108c7a24b52b61eae8bb1a05d9e37e1ecb68563414976bb31e456013 | b0abe394453a875ac54eda00262adfbcdf6ba354 | T1 |
| src/setlister/api/routers/email_auth.py | 1edf741f8896c00a623302f9ec5ad0d094a71c3ede39c95b30a53c5b31ed2361 | 1894568dde437a080e9ffd4f550a22437a2c796f | T1 |
| src/setlister/ingest/youtube.py | af647d6c600122e2ad3dbd8b81df759645b24a564127e3b06c4569534f8ae6e8 | 459c9661f6c7a643d9d4ec7cc19fb20d07bf990b | T2 |
| src/setlister/ingest/youtube_metadata.py | f9dd193b9be5eb70890b92e05457102cf43a0cc84438bf65d1f359b0bfaf0492 | 02150338b9160c0db2fa85c58490931344026bbe | T2 |
| src/setlister/ingest/size_check.py | ced7d3f405de765efc03c0643efe7e4abd18da3e0ad99a95e8d49adc6b5c430f | 32581df5eb3f472ba86a743db1b973c5cb4bb633 | T2 |
| src/setlister/ingest/live.py | fb29fa6e180deae0b2a998274ba82d2ed851ab182a203e3863e47b50b7ebb13e | 25b903be2686ed0f9adbcbc0e7531de1805c5c2a | T2 |
| src/setlister/ingest/orchestrator.py | 2fb71adf02250f8d510c2b3d9e9121adffae5bcd09fc9b1b6bc4903fd22e7f6d | 743f793782882756be9525c3cc70823fcceec9bf | T3 |
| src/setlister/segmentation/panns.py | 2df1654e3db578b8f64a34e6ff0d679c133593bbcab8aa5fe4f61edf7d3ef045 | 6ac377d621477c306fcc1994961b65ba8fb9b890 | T4 |
| src/setlister/api/routers/monitors.py | fba3de83bd9aeed220d40584320a9acc1eea44387660758d83ba58182463fde5 | ded2838b310faa54281b54437c5d7d8ab7a229e6 | T5 |
| src/setlister/ingest/analysis_queue.py | c6d2f2dd2f65b832c0625f43895f03da51f8e396edc47df222cefe8dec58ad14 | 4f790dcdce870b211e4d7145b71433d7b9565a44 | T6 |
| src/setlister/api/routers/jobs.py | c9a0e287c147d9b6dc61af2d351fa99251a83f36198b35635485619b15927e2f | 6894270c0bc8ee5e5048e0ad464640811acfb467 | T6 |
| src/setlister/ingest/resume.py | f79ec3402c53aafc61bfa35a8517fa428eaa1853a6b0f9592aaf0627e4f9a05a | bc50dac19838a19812444438a3e940934b1f2fe2 | T6 |
| src/setlister/ingest/monitor.py (병합, 3절) | c1f3a1a0a4996e980e5ddc89d7d7993ded838b80b2433faee5a9eec3bce9ca4a | 08ef429c317ee053ff056dc47391b8c31ffeb0b7 | T6 |
| frontend/src/components/submit-panel.tsx | 36d1f58e8c51eb6208c60712666f3eb883af37159e571d505b9c4432dc8e7cf0 | 8e8a41974e97184ef0a61b0505276a1660d3af9a | T7 |
| frontend/src/components/submit-panel.test.tsx | 49e973923b1a4efdb9ce39725a4e87e6ef820dfd18df2509d6ee7cc5e75b0ccb | 461b6e46eb8ce6ecb6ead55367912cff3dc7acc5 | T7 |

참고: `monitor.py`의 Dev 원본 자체는 sha256 `76fe885d…`, blob `6b8b1d6c…`이다(병합 전 대조용, 커밋되지 않음).

검증(태스크 VERIFY·spec-verify, Git Bash):

```bash
git ls-tree HEAD <경로…>                      # blob 열이 표와 같다
for f in <경로…>; do printf '%s  %s\n' "$(git show HEAD:$f | sha256sum | cut -c1-64)" "$f"; done
```

## 5. 테스트 변경 (이것뿐)

### 5.1 `tests/conftest.py` autouse 픽스처 두 개 (T1, T2)

- T1 `auth_limits_reset(monkeypatch)`: 함수 안에서 `from setlister.api import auth_limits`를 import하고 `monkeypatch.setattr(auth_limits, "_counts", {})`·`monkeypatch.setattr(auth_limits, "_window", -1)`.
- T2 `youtube_api_key_absent(monkeypatch)`: `monkeypatch.delenv("SETLISTER_YOUTUBE_API_KEY", raising=False)`.
- 둘 다 기존 `tracking_disabled`처럼 한 줄 docstring으로 이유를 적는다. 기존 픽스처·티어 훅은 바꾸지 않는다.

### 5.2 `tests/test_mailer.py` (T1)

`smtp.starttls.assert_called_once_with()` → `smtp.starttls.assert_called_once()` 뒤 `isinstance(smtp.starttls.call_args.kwargs["context"], ssl.SSLContext)`와 `call_args.args == ()`를 단언. 다른 단언은 그대로.

### 5.3 `as_completed` 패치 제거 (T3) — 116 T3 병합 뒤 위치

| 파일 | 줄(T3 병합 뒤) |
| --- | --- |
| tests/live_tracking_fixtures.py | 162 |
| tests/test_analysis_hooks_finished.py | 169 |
| tests/test_analysis_hooks_isolation.py | 37 |
| tests/test_analysis_hooks_progress.py | 37 |
| tests/test_analysis_timing.py | 156 |
| tests/test_analysis_timing_pre_merge.py | 32 |
| tests/test_live_tracking_open.py | 31 |

- 패치만 지운다(`with` 블록이면 들여쓰기를 한 단계 줄이고, 여러 패치를 묶은 `with (…)`면 그 항목만 뺀다). 기대값·순서 단언은 바꾸지 않는다 — Dev가 제출 순서를 코드로 보장한다.
- 남은 `patch` import·`iter` 사용이 없어지면 import도 지운다(ruff).

### 5.4 새 테스트 (태스크별, tasks.md에 이름 고정)

새 테스트는 Dev 파일을 바꾸지 않고 **공개 함수·라우트·모듈 속성 패치**로만 분기를 덮는다. 네트워크·서브프로세스·실제 `data/`·`.env`·`time.sleep` 없음. 시간은 `monkeypatch.setattr(auth_limits, "monotonic", …)`, HTTP는 `monkeypatch.setattr(youtube_metadata.httpx, "get", …)`, 서브프로세스는 `subprocess.run`·`Popen` 패치.

## 6. 통합 스모크 (T6 테스트 + spec-verify)

`tests/test_dev_release_smoke.py`(integration, `TestClient(main.app)`, 메모리 DB, `tmp_path` DATA_ROOT):

1. 인증된 검증 사용자가 `POST /jobs/video`(작은 바이트 파일)를 보내면 202, `run_upload_job` 대역이 **이름이 `analysis`로 시작하는 스레드에서** `(source_id, upload_path)`·`processor=`로 한 번 불린다.
2. `POST /jobs/youtube`에서 `probe_youtube`가 `YoutubeProbeError`, `lookup_title`이 `"지난 공연"`을 주면 422 `{"detail":{"code":"audio_unavailable","title":"지난 공연"}}`, 작업 행이 생기지 않는다.
3. 같은 클라이언트가 `/auth/login`을 11번 보내면 11번째가 429이고 `Retry-After`가 1~60 정수다.

spec-verify는 이 파일과 함께 고정 test-pipeline 전체, 4절 대조, `rg -n "orchestrator.as_completed" tests` 0건, `rg -n "^(<<<<<<<|=======|>>>>>>>)" src/setlister/ingest/monitor.py` 0건, `git diff --stat <118 설계 커밋>..HEAD -- deploy scripts pyproject.toml uv.lock frontend/package.json frontend/pnpm-lock.yaml` 비어 있음을 확인한다.

## 7. 금지

Dev·서버 접근, `.env` 읽기·생성, 실제 데이터·모델, 네트워크, 설치·`uv sync`·`pnpm install`, 의존성 추가, `deploy/**`·`scripts/**` 변경, Dev 파일(4절 16개) 편집, `monitor.py`의 3절 밖 변경, 커버리지 제외·`pragma`·`skip`·`xfail`·임계값 변경.

- **설치 금지의 범위(T7)**: 금지는 구현 워커에게 적용된다. T7 전에 총괄이 바뀌지 않은 `frontend/pnpm-lock.yaml`과 맞는 로컬 오프라인 frozen 캐시로만 `frontend/node_modules`를 채우는 것은 이 금지의 예외다(외부 트래픽 0, lockfile·`package.json` 무변경). 그 밖의 설치는 누구도 하지 않는다.
- **서버 금지의 범위**: 테스트하는 동안 Playwright `webServer`가 띄우는 로컬 격리 합성 E2E 서비스(`localhost:8000`·`:3000`, `e2e/e2e-env.ts` 전용 DB·데이터 폴더·테스트 비밀값·`stub` 분류기)는 필수이고 허용된다(`ad0fdb9` 검증과 같음). Dev·외부 네트워크는 계속 금지다.
