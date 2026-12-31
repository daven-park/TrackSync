---
id: "123"
title: Dev 곡명 추천 활성화 (CLEWS 추론 패키지화 · 의존성 · 추천 점수 저장·표시 · 분석 시점 기록 · Dev 오버레이)
status: Done
milestone: Post-MVP
domains: [REC, TRK]
prd: [FR-15, FR-16, NFR-10]
depends_on: ["070", "093", "095", "100", "102", "109", "111", "116", "122"]
---

# 123 — Dev 곡명 추천 활성화

담당 E(설계 Claude, 구현 Codex, Dev 운영 Claude). 브랜치 `feature/song-suggestions`, 기준 `c25e62a`(122 Done).

122는 앱 설정으로 켠 로컬 서버에서만 곡명 추천(Top 3)을 저장한다. Dev 이미지에는 추론 코드(연구 `scripts/`)·의존성·번들이 없어
켜도 `load_failed`가 된다. 123은 이 차이를 메워 **Dev(`test` 대상)에서 실제 방송으로 CLEWS 추천을 시험**할 수 있게 한다.
함께 사용자가 추천을 고를 때 참고하도록 **추천 점수(cosine)를 저장·표시**하고, 분석마다 **추천 모드·런타임 상태를 MLflow에 기록**한다(095 관문 3).

## 사용자 결정 (2026-12-26)

- 사용권(095 관문 1): CLEWS 체크포인트와 iTunes 프리뷰 파생 레퍼런스 벡터를 **Dev 비공개 테스트 한정**으로 사용 확인. 운영 활성화 전 다시 검토한다.
- 추론 코드: 연구 scripts를 이미지에 복사하지 않고 **필요한 부분만 `setlister.recognition`으로 패키지화**한다.
- 번들 반입: **GCS 비공개 버킷 경유**.
- 분석 시점 MLflow 기록: **123에 포함**.
- 추천 점수 저장·표시(A): **123에 포함**. "확신 낮음" 기준은 연구 임계값 `0.5815728306770325`를 표시용으로만 쓰고 Dev 데이터로 다시 정한다.
- 순서: 추천을 Dev에 붙여 시험한 뒤 임계값 숨김(B)·"목록에 없음"(C)·카탈로그 확장(D)·STT 가사 비교를 정한다.

## 요구사항

- R1 (FR-15). 서비스 추론 경로는 `scripts/`를 import하지 않는다. 번들 검증·CLEWS 임베딩·순위기는 `setlister.recognition`에 있고, 같은 번들·같은 입력에서 연구 경로와 같은 Top 3·점수를 낸다.
- R2 (NFR-10). Dev 이미지에 CLEWS 실행 의존성(nnAudio·einops·omegaconf, 버전 고정)이 있다. 기본 설정(OFF)의 동작은 바뀌지 않는다.
- R3 (FR-16). 추천마다 점수가 저장되고 타임라인 API로 나간다. 점수가 기준 미만이면 `lowConfidence`가 참이다. 점수가 없는 과거 추천은 점수 없이 그대로 보인다. 기존 Dev DB는 지우지 않고 앱 시작 때 칸만 더한다.
- R4 (FR-16). 결과 화면 추천 목록이 점수와 "확신 낮음"을 보여 준다. 확정 동작은 그대로다.
- R5 (NFR-10). 실시간 MLflow 분석 Run에 추천 모드·런타임 상태·RecognitionStats가 102 `RecognitionFacts`로 실린다. 기록이 실패해도 작업 끝 상태·오디오 삭제는 그대로다.
- R6 (NFR-10). Dev 릴리스는 상태 디스크에 검증된 번들이 있을 때만 추천 오버레이를 붙인다. 운영(`production`)은 붙이지 않는다. 번들 설치는 SHA 8개를 확인한 뒤 원자적으로 게시한다.
- R7 (NFR-10). Dev VM(4 vCPU·8GB)에서 모델 로드·창당 추론·PANNs 동시 최대 메모리·finalize 지연을 실측하고 기준(contract 7절)을 넘을 때만 켠다(095 관문 2).

## 수용 기준

| ID | Given / When / Then | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | `pyproject.toml` `ml` 그룹이 세 패키지를 정확한 버전으로 고정하고(기본 그룹은 그대로), `backend.Dockerfile`이 이미지 빌드 중 세 패키지 import를 확인한다. 설치된 버전이 고정값과 같다. | R2 | unit |
| AC-2 | `setlister.recognition.bundle.verify_bundle`이 연구 함수와 같은 규칙(해시 불일치·누락·`code/` 아래 추가 파일 거절)으로 동작하고, `scripts/recognition_bundle.py`는 같은 객체를 다시 내보낸다. 기존 `tests/test_recognition_bundle.py`는 그대로 통과한다. | R1 | unit |
| AC-3 | 작은 가짜 Sony 모델 코드·체크포인트로 만든 `tmp_path` 번들에서 `load_suggest_ranker`가 `SongRanker`를 돌려주고, `rank`가 점수 내림차순 3개(`RankedSong`)를 돌려준다. 길이가 맞지 않는 창·0/비유한 벡터는 `[]`다. `service.py`에 `SCRIPTS_DIR`·`sys.path` 조작이 없다. | R1 | unit |
| AC-4 | (실측, Claude) 실제 `clews-069` 번들과 같은 20초 입력에서 패키지 경로와 연구 경로(`scripts/local_recognition.py` CPU)의 Top 3 곡 ID가 같고 점수 차이가 `1e-5` 이하다. | R1 | 실제 파일 검증 |
| AC-5 | 칸이 없는 옛 `track_song_suggestions` 테이블이 있는 SQLite로 앱이 시작하면 `score REAL NULL` 칸이 생기고 기존 행은 보존(score NULL)된다. 두 번째 시작은 아무것도 바꾸지 않는다. | R3 | integration |
| AC-6 | 가짜 순위기가 점수 `[0.9, 0.7, 0.5]`를 주면 저장된 추천 rank 1..3의 score가 그 값이고, `GET /timeline/{job_id}`의 `suggestions[]`에 `score`·`lowConfidence`(0.5만 참)가 나간다. score NULL 행은 `score: null`·`lowConfidence: false`다. | R3 | unit, integration |
| AC-7 | 결과 화면 추천 항목이 `score`가 있으면 `점수 0.72`를, `lowConfidence`면 `확신 낮음` 표시와 흐린 글자를 보인다. 점수가 없으면 둘 다 없다. 라디오·확정 동작과 접근 이름은 그대로다. | R4 | unit(frontend) |
| AC-8 | 런타임 없음·관문 거절·`ready`(가짜 순위기)·준비 실패 각각에서 실시간 `AnalysisFacts.recognition`이 contract 5절 표대로다(`off`+후보 수 / `off`+runtime 상태 / `suggest`+통계·모델·`catalog_sha256` / `off`+`load_failed`). 측정기가 없거나 기록이 실패해도 작업은 `done`이다. | R5 | unit |
| AC-9 | `release-compose.sh test`는 `$TRACKSYNC_STATE_DIR/recognition/clews-069`가 디렉터리일 때만 추천 오버레이를 붙이고, 붙으면 backend 환경 변수 4개와 읽기 전용 번들 마운트가 있다. `production`은 디렉터리가 있어도 붙지 않는다. 설치 스크립트는 SHA가 하나라도 다르면 게시하지 않는다. | R6 | `tests/check_recognition_release.sh` |
| AC-10 | (실측, Claude) Dev VM에서 contract 7절 항목을 재고 기준을 넘으면 켠다. 실제 YouTube 분석 1건에서 후보마다 Top 3와 점수가 보이고 확정되며, MLflow Run에 `recognition.mode=suggest`가 남는다. 오버레이 제거(롤백) 뒤 추천이 꺼진다. | R7 | Dev 실측 |

## 범위 밖

- 운영(`production`, e2-micro) 활성화. 임계값으로 추천 숨김(B), "목록에 없음"(C), 카탈로그 확장·번들 재생성(D), STT 가사 결합, AUTOFILL.
- 연구 경로(`scripts/local_recognition.py` autofill·review, `raw_045_adapter.py` GPU)의 동작 변경. 서비스 경로 전환에 필요한 위임만 한다.
- 소급 등록(113·119)의 recognition 채우기 — 과거 분석은 계속 `recognition=None`이다.
- VM 서비스 계정·Terraform 변경. 번들을 VM에 옮기는 마지막 구간은 T11에서 사용자와 정한다(아래 결정 기록).

미결 사항: 없음. (T11의 GCS→VM 전송 방식은 운영 단계의 승인 항목이며 코드·계약에 영향이 없다.)

### 결정 기록

- **점수 칸은 기존 테이블에 더한다.** 마이그레이션 도구가 없어 새 칸은 `create_all`로 생기지 않는다(erd.md 머리말). Dev DB는 실데이터라 지울 수 없으므로,
  앱 시작 때 지정한 nullable 칸만 `ALTER TABLE ... ADD COLUMN`으로 더하는 작은 함수(`db/upgrade.py`)를 둔다. 별도 점수 테이블은 추천을 지우는 경로가 4곳이라 고아 행 위험이 커서 택하지 않았다.
- **"확신 낮음" 판정은 서버에서 한다.** 임계값 상수가 `recognition.bundle.THRESHOLD` 한 곳에 있게 하려고 API가 `lowConfidence`를 계산한다. 점수 표기는 확률로 오해하지 않도록 백분율이 아니라 소수 둘째 자리(`점수 0.72`)다.
- **오버레이는 번들 디렉터리가 있을 때만 붙는다.** 번들 게시가 운영자의 켜기 의사 표시이고, 끄기(롤백)는 디렉터리 이름을 바꾸고 다시 릴리스하는 것이다.
- **VM에는 서비스 계정이 없다**(`deploy/gcp/main.tf` 인스턴스에 `service_account` 블록 없음). GCS에서 VM으로 받으려면 운영자가 서명 URL을 만들거나 계정을 붙여야 한다.
  설치 스크립트는 출처와 무관하게 "이미 받아 둔 스테이징 디렉터리"를 검증·게시만 한다.
- 로컬 번들 `E:/TrackSync/runtime/recognition/bundles/clews-069`에는 과거 실행이 남긴 `code/**/__pycache__/*.pyc` 3개가 있어 `verify_bundle`이 거절한다(2026-12-26 확인).
  업로드는 `FILE_HASHES`의 8개 파일만 스테이징해서 올린다. 원본 디렉터리는 고치지 않는다. 컨테이너에서는 번들이 읽기 전용이고 로더가 바이트코드를 쓰지 않는다.

## 구현 기록

2026-12-26 밤, 기준 `c25e62a`. Codex `gpt-6.1-sol` medium, 태스크마다 Claude 검토·전체 VERIFY.

| T | 담당 | 커밋 | 검토 |
|---|---|---|---|
| T1 의존성(ml 그룹) | Claude | `dddb378` | RED 3 failed → GREEN. 처음 설계한 별도 그룹은 아키텍처 테스트와 충돌해 `ml` 그룹으로 바꿈(`d0b8bd1`) |
| T2 번들 규칙 | Codex | `773cab9` | STOPPED 1회(스크립트 테스트가 `FILE_HASHES`만 교체 → 래퍼 계약 `f36ba3a`), 간헐 실패 1회 |
| T3 CLEWS 순위기 | Codex | `151a761` | STOPPED 2회(연구 `load_suggest_ranker` 테스트 → 연구 경로 보존 `a006c2c` / recognition→pipeline 금지·API numpy 지연 → `6658e67`) |
| T4 점수 칸 | Codex | `073dcaf` | 고친 것 없음 |
| T5 점수 저장·API | Codex | `1dc8a24` | STOPPED 1회(mypy `prop-decorator` → 검증 필드 `f647b63`) |
| T6 화면 | Codex | `0eed9c4` | STOPPED 1회(이 워크트리에 프런트 의존성 없음 → Claude가 잠금 그대로 설치) |
| T7 분석 기록 | Codex | `8fa03e6` | STOPPED 1회(live_facts import 정확 일치 테스트 → 세 모듈 추가만 허용 `916390c`) |
| T8 오버레이·설치 | Codex | `7ac8fe7` | STOPPED 1회(기존 `check_sqlite_release.sh`가 Windows에서 `mkdir -m` 실패 — 기존 한계, 새 검사는 우회) |
| T9 배포 문서 | Claude | 이 커밋 | — |
| T10 실제 번들 대조 | Claude | (기록만) | 통과, 아래 |

## 검증 기록 (로컬, T11·T12 전)

2026-12-26, `7ac8fe7`. Windows 10, Python 3.12, Node 22.24.0, pnpm 10.30.1(corepack).

| 단계 | 결과 |
|---|---|
| `ruff check .` / `ruff format --check .` / `mypy` | 통과 / 936 files / 127 source files 이상 없음 |
| `pytest -q`(100% 게이트) | 2999 passed, 5 skipped, 13 deselected. `TOTAL 8929 0 1994 0 100%` |
| `pytest -m e2e` | 12 passed, 1 skipped(PANNs 체크포인트 없음) |
| 프런트 `pnpm lint`·`typecheck`·`test` | 통과, 88 files·488 tests, 커버리지 100% |
| 프런트 Playwright | 49 passed, 1 failed `e2e/stream-monitor.spec.ts:18`. **develop `c7948fc`에서도 같은 실패**(임시 워크트리 재현) — 123과 무관한 기존 실패 |
| `tests/check_recognition_release.sh` | recognition release checks passed |
| `tests/check_sqlite_release.sh` | Windows Git Bash에서 `mkdir -m 0700` 권한 오류(기존 한계, Linux에서 확인 필요) |
| Docker 이미지 빌드 | 로컬 데몬 꺼짐 — Dev 릴리스 빌드(T12)에서 확인 |

T10 실제 번들 대조(AC-4): `E:/TrackSync/runtime/recognition/bundles/clews-069`, CPU, 패키지 `ClewsSongRanker` vs 연구 `BundleSongRanker(load_embed(cpu))`.

| 입력 | Top 3 | 점수 | 차이 |
|---|---|---|---|
| 합성 사인 20초 | s005, it1634772813, s002 | 0.2236, 0.2219, 0.2110 | 0 |
| 합성 백색소음 | it378048661, s003, it1622167332 | 0.1999, 0.1993, 0.1800 | 0 |
| 069 클립 `00065088…` | it1446781787, it1828371022, it1546592580 | 0.9245, 0.4923, 0.4891 | 0 |
| 069 클립 `2c3df58e…` | it1646236925, it1608281417, s003 | 0.4662, 0.4299, 0.4292 | 0 |

로드 2.1~5.6초, 첫 창 9.5초(워밍업), 이후 창 0.7~1.0초(i7-7700). 원본 `.agent-reports/123-equivalence/run.log`.

계약 대조 요약: 1~8절 항목을 diff와 대조해 일치. 설계를 바꾼 곳은 위 구현 기록의 docs 커밋 6개이며 모두 contract에 반영했다.
추가 발견: 로컬 번들 `code/**/__pycache__` 3개가 `verify_bundle`을 실패시킨다(업로드는 8개 파일만 스테이징).

남은 것: AC-10(T11 GCS·VM 반입, T12 Dev 실측·활성화·스모크·롤백). 사용자 승인 뒤 진행한다. [HANDOFF.md](HANDOFF.md).

## 검증 기록 (2027-01-01, 마무리)

- AC-1~AC-9: 2026-12-26 로컬 검증(위 표)과 이후 CI(develop `abeedcb`이 들어간 PR #20 CI 실행 52996547050(커밋 `13e4e83`): 백엔드 단위·통합·e2e 통과, `Required test coverage of 100% reached. Total coverage: 100.00%`; 프런트엔드 `Test Files 92 passed (92)`, `All files 100 | 100 | 100 | 100`, build, Playwright `56 passed`.).
- AC-10(T11·T12): clews-069 번들을 VM에 반입·설치, Dev 오버레이로 켰다. 첫 실분석 12-26 `05bdb86`: 런타임 `ready`, catalog `6d0174a1`(069), 추천 357건 저장, 결과 화면에 후보별 Top 3·점수 표시·확정 동작.
- 이후 목록은 127 → 129 → 140으로 바뀌었고 같은 경로가 매 분석에서 동작했다. Dev MLflow 기록(최근순): 12-31 `67fc329` catalog `5d0f45ea` ready 추천 258 · 12-30 `e551ff8` `29ab684a` ready 129 · 12-30 `c6d3e5a` `29ab684a` ready 45 · 12-29 `0b34ac9` `29ab684a` ready 339 · 12-26 `05bdb86` `6d0174a1` ready 357.
- 롤백(2027-01-01 Dev 실측): 진행 중 분석 0건 확인 뒤 `/srv/tracksync-state/recognition`의 번들 4개를 `.off`로 바꾸고 `67fc329` 재릴리스 → 백엔드에 인식 설정(`SETLISTER_RECOGNITION_*`) 없음, healthy, `/health` 200. 되돌려 재릴리스 → `clews-140`·`suggest`, healthy. 운영은 계속 OFF.
- 위 Playwright `stream-monitor.spec.ts:18` 기존 실패는 이후 develop에서 고쳐져 CI 56개 모두 통과.

| AC | 결과 |
|---|---|
| AC-1~AC-9 | 통과 |
| AC-10 | 통과(Dev 실분석·롤백 실측) |
