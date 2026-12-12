# 033 곡 인식 임베딩 모델 비교 — 완료 보고

2026-11-17, Windows GPU 인계 작업. **CLEWS DVI best, 창 20초·간격 10초** 선택.
`spec.md`는 Done이며 020·021은 시작하지 않았다. 전체 결과는 [results.json](../../data/spike-033/results.json),
설계 근거는 [DESIGN.md](../../DESIGN.md#곡-인식-임베딩-모델)에 있다.

## 단계별 결과

1. 스펙 정의 확인: 033 In Progress·의존 019/032 Done·미결 사항 없음. numpy·pydantic DTO 경계를 계약에 명시했다.
2. 태스크 확인: T1·T2 완료분을 인계받고 T3–T11을 수행했다. Windows 선행 검증 실패를 T2a·T6a–T6c로 정의해 고쳤다.
3. 구현: 순수 채점 모듈·실행 스크립트·재개 캐시·전체 비교 결과·모델 결정 문서를 태스크별로 커밋했다.
4. 검증: 고정 순서 백엔드·프론트 전체 통과, AC-1–11 통과. 검증 커밋 `2b1ff83` 이후 보고서 작성 직전 `git status --porcelain=v1`은 빈 출력이었다.

## 모델 결정

| 모델 | top-1 | top-5 | MRR | AUC | 임계값 | 채움 비율 | 쿼리 초/분 | 인덱스 초 | 장치 | 창/간격(초) |
|---|---|---|---|---|---|---|---|---|---|---|
| chroma@0 | 0.1522 (7/46) | 0.2609 (12/46) | 0.2080 | 0.9780 | 0.999470353 | 0.2857 | 1.366 | 312.61 | cpu | 20.00/10 |
| discogs-vinet | 0.3913 (18/46) | 0.5435 (25/46) | 0.4948 | 0.7436 | 0.681155801 | 0.0556 | 0.847 | 110.22 | cuda | 185.76/10 |
| cqtnet | 0.6957 (32/46) | 0.8913 (41/46) | 0.7732 | 0.8912 | 0.407185256 | 0.7500 | 0.402 | 123.54 | cuda | 150.00/10 |
| clews | 0.9783 (45/46) | 1.0000 (46/46) | 0.9891 | 0.9974 | 0.636280835 | 1.0000 | 0.469 | 111.16 | cuda | 20.00/10 |

`chosen = {"model": "clews", "run": "w20h10", "reason": "R9: chroma@0 대비 top-1 +0.15 이상인 후보 중 최고 top-1; 0.05 미만 차이는 분당 처리 시간이 짧은 후보 선택", "threshold": 0.6362808346748352}`

CLEWS의 top-1은 기준선보다 +0.8261, CQTNet보다 +0.2826이다. R9의 +0.15 조건을 넘고 후보 간 차이가 0.05 이상이므로
속도 동률 규칙은 쓰지 않았다. CQTNet은 더 빠르지만 정확도에서, VINet도 정확도에서 탈락했다. 재측정은 하지 않았다(`runs` 1개).
임계값 **0.6362808346748352**는 020의 시작값이며 선택 조건은 아니다.
R7 채움 비율 1.0은 올바른 1위 45개 중 45개다. 전체 46 SONG의 재현율이나 운영 정밀도 보장이 아니다.
거절 지표는 양성 45개·음성 52개(6 NONE+46 leave-one-out)를 사용했다.

CLEWS 세부 top-1: A 18/19·B 6/6·D 21/21, MR 38/39·live 7/7, plain 40/40·modified 5/6.
유일한 오답은 `Daniel Caesar - Best Part | 휘파람 + 지흔브 리믹스`로 정답 2위였다.
Epikase Orchestra 기악 편곡 3곡은 어떤 모델에서도 1위가 아니었다.

## 실행 환경·설치 결정

- Windows 10 19045, 실제 **NVIDIA GeForce GTX 1080 8GB**, 드라이버 582.28. 기존 1080 Ti 11GB 가정을 정정했다.
- Python 3.12.10·uv 0.9.18·ffmpeg 8.0.1, Node 22.12.0·pnpm 10.30.1.
- 기본 검증 환경은 frozen dev·ml 동기화, 별도 `.venv-gpu`는 torch/torchaudio **2.7.1+cu126**·CUDA 12.6.
  실제 sm_61 지원·CUDA 행렬곱·합성곱의 CPU 결과 대조·STFT·NumPy 왕복을 확인했다. 세 신경망 모두 CUDA FP32·창 하나씩, CPU 전환 없음.
- CLEWS 최대 CUDA 할당/예약 **1,023,947,264 / 1,216,348,160 bytes** (976.5/1160MiB, 드라이버·컨텍스트 제외).
- 사용자 허용에 따라 `E:\TrackSync\sponge-033`에 venv·모델·오디오·벡터·uv/pnpm/Playwright/임시 캐시를 배치했다.
  `.venv`·`.venv-gpu`와 데이터 캐시 경로는 junction이다. 프론트 node_modules는 Turbopack의 드라이브 경계 제약 때문에 C:에 설치하고 pnpm store만 E:에 뒀다.
  종료 전 여유 C: 약 6.8GiB·E: 약 543.3GiB로 중단 기준 이상이었다.
- 기존 Corepack의 서명 오류는 E:에 pnpm 10.30.1을 별도 설치해 해결했다. pyproject.toml·uv.lock은 변경하지 않았다.
- Sony ZIP에서 DVI best·공식 YAML·LICENSE만 재개 가능한 범위 요청으로 받아 크기·ZIP CRC·SHA-256을 검증했다.
  VINet 공식 ISMIR2024 코드 `3029d61c6f8e6ef9991acd2f0e4743e748134d9a`,
  Sony 코드 `517de18676e08799b51c6597a0f2af61f7a70799`를 사용했다. 체크포인트·설정 해시는 results.json에 있다.
- 공식 OmegaConf로 `1e-6`을 숫자로 읽었다. VINet의 오디오 I/O만 ffmpeg/soundfile로 대체하고 공식 CQT·패딩·다운샘플을 유지했다.
  모델별 공식 창(VINet 약 185.76초, CQTNet 150초, CLEWS 20초)은 측정 전에 정했다.
- 시간은 항목별 디코드·추론·벡터 저장을 포함하며 인덱스는 프리뷰 다운로드도 포함한다.
  VOD 다운로드·모델 준비·URL 메타데이터 조회는 제외했다. 분할 실행 초기 처리까지 포함한 실측이며 운영 성능 보장은 아니다.
- 세 영상 원본 오디오는 전체 평가 뒤 삭제했다(info.json 유지). 프리뷰·챕터 WAV도 남지 않았다.
  카탈로그 400곡·032의 stream ID 41개·정답표 53행은 유지했다. git에 오디오·벡터·체크포인트를 추가하지 않았다.

GPU venv 패키지 스냅샷(results의 `extraPackages`, 모델 전용 의존 포함):

```text
Authlib==1.8.0
Jinja2==3.1.6
MarkupSafe==3.0.3
PyJWT==2.13.0
PyYAML==6.0.3
SQLAlchemy==2.0.52
annotated-doc==0.0.5
annotated-types==0.8.0
antlr4-python3-runtime==4.9.3
anyio==4.14.2
certifi==2026.7.22
cffi==2.1.1
charset-normalizer==3.5.2
click==8.4.2
cloudpickle==3.1.2
colorama==0.4.6
cryptography==50.0.1
decorator==5.3.1
einops==0.8.0
fastapi==0.141.1
filelock==4.2.4
fsspec==2026.9.0
greenlet==3.5.5
h11==0.16.0
httpcore==1.0.9
httptools==0.8.0
httpx==0.28.1
idna==3.18
itsdangerous==2.2.0
joblib==1.6.0
joserfc==1.7.5
lazy-loader==0.6
librosa==1.0.0
llvmlite==0.50.0
mpmath==1.3.0
msgpack==1.2.4
narwhals==2.28.0
networkx==3.7
nnAudio==0.3.3
numba==0.68.1
numpy==2.5.2
omegaconf==2.3.0
packaging==26.3
platformdirs==4.14.5
pooch==1.9.0
pycparser==3.0
pydantic==2.13.4
pydantic_core==2.46.4
python-dotenv==1.2.3
python-multipart==0.0.32
requests==2.34.2
scikit-learn==1.9.1
scipy==1.18.1
setlister==0.1.0
setuptools==78.1.0
soundfile==0.14.0
soxr==1.1.0
starlette==1.6.0
sympy==1.14.0
threadpoolctl==3.8.0
torch==2.7.1+cu126
torchaudio==2.7.1+cu126
typing-inspection==0.4.4
typing_extensions==4.16.0
urllib3==2.8.0
uvicorn==0.52.3
watchfiles==1.2.0
websockets==17.0.1
yt-dlp==2026.8.19
```

## 태스크별 RED / GREEN / 커밋

| 태스크 | RED | GREEN / 검증 | 커밋 |
|---|---|---|---|
| T1 | 인계 전 완료 | 본인 artistId만 유지, 최종 unit 재통과 | ac8de68 |
| T2 | N/A 데이터 | 400곡 재빌드·정답 불변, Mac 완료분 인계 | 92c68eb |
| T2a | Windows 경로 비교 실패 | POSIX 표기 정규화, 구조 검사 통과 | 1cdd808 |
| T3 | 미구현 import 실패 | CSV 종류·끝 정렬·잘못된 창 인자 통과 | 8060324 |
| T4 | 미구현 import 실패 | 최고 청크·동점 ID·순위·빈 값 통과 | 6199d29 |
| T5 | N/A 가드; torch import를 넣어 실패 확인 후 제거 | 의존 경계 가드 통과 | d5fa837 |
| T6 | 미구현 import 실패 | AUC·동점·임계값·없음·leave-one-out 통과 | f64c680 |
| T6a | Windows 서버 시작 전 ConnectTimeout 실패 | 준비 폴링 timeout 재시도·실 HTTP 통과 | ef95415 |
| T6b | Windows 경로·클립보드 CRLF 실패 | 경로·개행 의미 정규화, E2E 통과 | ad63b39 |
| T6c | 가짜 YouTube id의 플레이어 콘솔 오류 | 썸네일 픽스처 sourceUrl=null, E2E 통과 | c07d65d |
| T7 | N/A 스크립트 | chroma 캐시·재개·정규화·임시 WAV 삭제 | 5ebabaf |
| T8 | N/A 스크립트 | VINet·CQTNet 실제 CUDA 프리뷰·norm 1 | 4f847ac |
| T9 | N/A 스크립트 | CLEWS 가중치 CRC·크기, CUDA 스모크·VRAM | 8abac01 |
| T10 | N/A 실험 | 4×400곡·52챕터, R9·채점 스모크·전체 커버리지 | 285339c |
| T11 | N/A 문서 | DESIGN·인식 계약·README 결정·한계 일치 | f4a8e17 |


## 최종 검증 원문

고정 순서대로 실행했으며 전 단계 exit 0이다. 백엔드 ruff check·format(245 files)·mypy(55 source files),
프론트 lint·typecheck·프로덕션 build가 통과했다.

```text
============== 353 passed, 175 deselected, 8 warnings in 13.32s ===============
=============== 170 passed, 358 deselected, 2 warnings in 9.62s ===============
========== 4 passed, 1 skipped, 523 deselected, 2 warnings in 9.68s ===========
```

백엔드 파일별 커버리지 원문(요약 없이 전체):

```text
Name                                            Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------------------
src\setlister\__init__.py                           0      0      0      0   100%
src\setlister\api\__init__.py                       0      0      0      0   100%
src\setlister\api\auth.py                          52      0      8      0   100%
src\setlister\api\e2e_session.py                   32      0      6      0   100%
src\setlister\api\main.py                          29      0      0      0   100%
src\setlister\api\ownership.py                     16      0      2      0   100%
src\setlister\api\routers\__init__.py               0      0      0      0   100%
src\setlister\api\routers\auth.py                  55      0      4      0   100%
src\setlister\api\routers\jobs.py                  95      0     16      0   100%
src\setlister\api\routers\songs.py                 17      0      2      0   100%
src\setlister\api\routers\timeline.py              13      0      0      0   100%
src\setlister\api\routers\tracks.py                34      0      2      0   100%
src\setlister\api\schemas.py                       80      0      0      0   100%
src\setlister\api\seed.py                          17      0      2      0   100%
src\setlister\catalog\__init__.py                   0      0      0      0   100%
src\setlister\catalog\answers.py                   75      0     14      0   100%
src\setlister\catalog\build.py                    170      0     56      0   100%
src\setlister\catalog\itunes.py                    96      0     12      0   100%
src\setlister\catalog\models.py                    36      0      0      0   100%
src\setlister\catalog\seed_catalog.py              25      0      6      0   100%
src\setlister\db\__init__.py                        0      0      0      0   100%
src\setlister\db\database.py                       22      0      4      0   100%
src\setlister\db\models.py                        109      0      0      0   100%
src\setlister\features\__init__.py                  0      0      0      0   100%
src\setlister\features\base.py                      8      0      0      0   100%
src\setlister\features\chroma.py                   18      0      2      0   100%
src\setlister\features\datacos_loader.py           17      0      6      0   100%
src\setlister\features\synthetic.py                26      0      2      0   100%
src\setlister\index\__init__.py                     0      0      0      0   100%
src\setlister\index\vector_store.py                59      0     18      0   100%
src\setlister\ingest\__init__.py                    0      0      0      0   100%
src\setlister\ingest\ffmpeg.py                     31      0      6      0   100%
src\setlister\ingest\orchestrator.py               33      0      6      0   100%
src\setlister\ingest\pipeline.py                   84      0      8      0   100%
src\setlister\ingest\resume.py                     40      0     10      0   100%
src\setlister\ingest\retry.py                      13      0      4      0   100%
src\setlister\ingest\size_check.py                 31      0      8      0   100%
src\setlister\ingest\youtube.py                    19      0      6      0   100%
src\setlister\pipeline\__init__.py                  0      0      0      0   100%
src\setlister\pipeline\build_catalog_index.py      83      0     16      0   100%
src\setlister\pipeline\build_reference_db.py       28      0      2      0   100%
src\setlister\pipeline\compare_audio.py            18      0      0      0   100%
src\setlister\pipeline\evaluate.py                 42      0     12      0   100%
src\setlister\pipeline\recognition_eval.py         87      0     20      0   100%
src\setlister\pipeline\segment_eval.py            127      0     20      0   100%
src\setlister\segmentation\__init__.py              0      0      0      0   100%
src\setlister\segmentation\audioset.py             50      0     14      0   100%
src\setlister\segmentation\frames.py               17      0      6      0   100%
src\setlister\segmentation\heuristic.py            34      0      2      0   100%
src\setlister\segmentation\panns.py                60      0      8      0   100%
src\setlister\segmentation\spans.py                40      0      8      0   100%
src\setlister\segmentation\store.py                21      0      0      0   100%
src\setlister\tracklist\__init__.py                 0      0      0      0   100%
src\setlister\tracklist\schemas.py                 50      0      4      0   100%
src\setlister\tracklist\service.py                 70      0     26      0   100%
-------------------------------------------------------------------------------------------
TOTAL                                            2079      0    348      0   100%
Required test coverage of 100% reached. Total coverage: 100.00%
523 passed, 5 deselected, 8 warnings in 31.52s
```

Vitest 원문(이 버전의 text 표에는 파일 행이 비어 있어 아래에 JSON의 파일별 수치를 별도로 보완했다):

```text
> frontend@0.1.0 test C:\Users\user\orca\workspaces\TrackSync\sponge\frontend
> vitest run --coverage

The plugin "vite-tsconfig-paths" is detected. Vite now supports tsconfig paths resolution natively via the resolve.tsconfigPaths option. You can remove the plugin and set resolve.tsconfigPaths: true in your Vite config instead.

 RUN  v5.0.0 C:/Users/user/orca/workspaces/TrackSync/sponge/frontend
      Coverage enabled with v8


 Test Files  36 passed (36)
      Tests  227 passed (227)
   Start at  19:59:51
   Duration  48.41s (environment 73%, setup 13%, tests 8%, import 3%, worker 1%, transform 1%)

Environment  jsdom was created 36 times · 219.83s total, 73% of tracked time
             create it once per worker with pool: 'vmThreads' (keeps per-file isolation) or isolate: false (shares it across files)
             learn more: https://vitest.dev/guide/improving-performance#test-environments

 % Coverage report from v8
-------------------|---------|----------|---------|---------|-------------------
File               | % Stmts | % Branch | % Funcs | % Lines | Uncovered Line #s
-------------------|---------|----------|---------|---------|-------------------
-------------------|---------|----------|---------|---------|-------------------

=============================== Coverage summary ===============================
Statements   : 100% ( 603/603 )
Branches     : 100% ( 545/545 )
Functions    : 100% ( 173/173 )
Lines        : 100% ( 521/521 )
================================================================================
```

`frontend/coverage/coverage-final.json` 파일별 수치(모두 100%, 미실행 0, 총계는 위 원문과 일치):

| 파일 | 구문 covered/total | 브랜치 covered/total | 함수 covered/total | 라인 covered/total |
|---|---|---|---|---|
| src/app/fonts.ts | 3/3 | 0/0 | 0/0 | 3/3 |
| src/app/jobs/[jobId]/page.tsx | 0/0 | 0/0 | 0/0 | 0/0 |
| src/app/layout.tsx | 1/1 | 0/0 | 0/0 | 1/1 |
| src/app/login/page.tsx | 15/15 | 11/11 | 4/4 | 13/13 |
| src/app/page.tsx | 1/1 | 0/0 | 1/1 | 1/1 |
| src/components/app-shell.tsx | 5/5 | 2/2 | 1/1 | 4/4 |
| src/components/comment-preview.tsx | 1/1 | 2/2 | 1/1 | 1/1 |
| src/components/copy-button.tsx | 14/14 | 8/8 | 4/4 | 10/10 |
| src/components/export-buttons.tsx | 12/12 | 0/0 | 4/4 | 12/12 |
| src/components/job-list.tsx | 37/37 | 57/57 | 12/12 | 32/32 |
| src/components/job-progress.tsx | 4/4 | 12/12 | 3/3 | 3/3 |
| src/components/job-view.tsx | 56/56 | 83/83 | 15/15 | 50/50 |
| src/components/logo.tsx | 1/1 | 0/0 | 1/1 | 1/1 |
| src/components/platform-badge.tsx | 3/3 | 2/2 | 2/2 | 3/3 |
| src/components/result-area.tsx | 9/9 | 13/13 | 4/4 | 8/8 |
| src/components/result-header.tsx | 1/1 | 16/16 | 1/1 | 1/1 |
| src/components/sidebar.tsx | 4/4 | 8/8 | 1/1 | 4/4 |
| src/components/submit-panel.tsx | 64/64 | 44/44 | 12/12 | 58/58 |
| src/components/thumbnail.tsx | 4/4 | 4/4 | 2/2 | 4/4 |
| src/components/topbar.tsx | 9/9 | 4/4 | 3/3 | 9/9 |
| src/components/track-form.tsx | 47/47 | 24/24 | 10/10 | 44/44 |
| src/components/track-list.tsx | 91/91 | 90/90 | 22/22 | 79/79 |
| src/components/video-player.tsx | 45/45 | 20/20 | 8/8 | 40/40 |
| src/lib/auth.ts | 7/7 | 12/12 | 2/2 | 7/7 |
| src/lib/clipboard.ts | 4/4 | 0/0 | 1/1 | 4/4 |
| src/lib/export.ts | 26/26 | 20/20 | 12/12 | 16/16 |
| src/lib/format.ts | 8/8 | 4/4 | 3/3 | 6/6 |
| src/lib/guards.ts | 1/1 | 2/2 | 1/1 | 1/1 |
| src/lib/job-status.ts | 6/6 | 6/6 | 4/4 | 5/5 |
| src/lib/segments.ts | 3/3 | 8/8 | 2/2 | 3/3 |
| src/lib/timecode.ts | 18/18 | 16/16 | 6/6 | 14/14 |
| src/lib/tracks.ts | 41/41 | 47/47 | 16/16 | 33/33 |
| src/lib/youtube.ts | 29/29 | 20/20 | 4/4 | 24/24 |
| src/test-utils/color-tokens.ts | 33/33 | 10/10 | 11/11 | 27/27 |

Playwright 원문:

```text
  ok  1 [chromium] › e2e\auth.spec.ts:5:5 › starts signed in as the e2e user (3.3s)
  ok  2 [chromium] › e2e\auth.spec.ts:15:7 › signed out › an empty storage state is signed out (500ms)
  ok  3 [chromium] › e2e\data-root.spec.ts:11:5 › points the pipeline at the e2e data root (1.1s)
  ok  4 [chromium] › e2e\data-root.spec.ts:21:5 › git-ignores the e2e data root (30ms)
  ok  5 [chromium] › e2e\job-list.spec.ts:5:5 › shows the file just submitted at the top of the list (7.2s)
  ok  6 [chromium] › e2e\job-progress.spec.ts:5:5 › follows a submitted job until it finishes (5.1s)
  ok  7 [chromium] › e2e\job-progress.spec.ts:31:5 › shows chunk progress while a job is segmenting (894ms)
  ok  8 [chromium] › e2e\job-progress.spec.ts:71:5 › shows not found for a non-numeric job id (372ms)
  ok  9 [chromium] › e2e\login.spec.ts:18:7 › signed out › login page has no sidebar, top bar or sign-in link and one logo at 1280px (330ms)
  ok 10 [chromium] › e2e\login.spec.ts:25:7 › signed out › login page has no shell and no horizontal overflow at 375px (270ms)
  ok 11 [chromium] › e2e\login.spec.ts:36:7 › signed out › explains a missing Google configuration after the button is pressed (492ms)
  ok 12 [chromium] › e2e\login.spec.ts:47:7 › signed out › login page shows the Google sign-in link pointing at the backend and no inputs (228ms)
  ok 13 [chromium] › e2e\login.spec.ts:63:5 › signed-in users are sent home from the login page (295ms)
  ok 14 [chromium] › e2e\login.spec.ts:70:5 › logging out lands on a login page without the shell (387ms)
  ok 15 [chromium] › e2e\manual-tracklist.spec.ts:8:5 › copies a manually added track as a YouTube comment line (5.6s)
  ok 16 [chromium] › e2e\manual-tracklist.spec.ts:21:5 › copies a track's note in the exported comment (5.2s)
  ok 17 [chromium] › e2e\manual-tracklist.spec.ts:38:5 › copies and edits a chapter alongside songs (5.7s)
  ok 18 [chromium] › e2e\shell.spec.ts:3:5 › puts the logo and account action on one row and both menu items on the next at 375px (412ms)
  ok 19 [chromium] › e2e\shell.spec.ts:41:5 › keeps the sidebar on the left and the email in the top bar at 1280px (292ms)
  ok 20 [chromium] › e2e\submit.spec.ts:5:5 › uploading a wav file opens its result page (399ms)
  ok 21 [chromium] › e2e\theme.spec.ts:13:9 › signed out › paints the studio palette in light (288ms)
  ok 22 [chromium] › e2e\theme.spec.ts:13:9 › signed out › paints the studio palette in dark (269ms)
  ok 23 [chromium] › e2e\thumbnail.spec.ts:6:7 › keeps the result thumbnail fixed-size at 1280px (5.1s)
  ok 24 [chromium] › e2e\thumbnail.spec.ts:6:7 › keeps the result thumbnail fixed-size at 375px (5.0s)
  ok 25 [chromium] › e2e\track-editor.spec.ts:5:5 › keeps a manually added track after a reload (5.1s)
  ok 26 [chromium] › e2e\track-editor.spec.ts:18:5 › edits and deletes a track (5.6s)
  ok 27 [chromium] › e2e\video-player.spec.ts:17:5 › shows a youtube player and seeks it when a track row is clicked (6.9s)
  ok 28 [chromium] › e2e\video-player.spec.ts:101:5 › shows no video player for an upload job (4.9s)
  28 passed (1.6m)
```

## 수용 기준 → 테스트 → 결과

| AC | 실제 실행한 테스트·검사 | 결과 |
|---|---|---|
| AC-1 | `test_catalog_build.py::test_artist_finds_keep_only_the_expanded_artists_own_tracks` | unit PASSED |
| AC-2 | `test_catalog_build.py::test_assemble_catalog_dedupes_keeps_seed_ids_and_caps` 및 기존 catalog 테스트 | unit PASSED |
| AC-3 | 400곡·032 stream id 41개 유지·artist Cover/covered by 0·정답 53행, 인계 이후 CSV 불변 | 데이터 검사 PASS |
| AC-4 | `test_recognition_eval.py::test_load_answers_reads_song_none_and_skip_rows` | unit PASSED |
| AC-5 | `test_recognition_eval.py::test_chunk_windows_align_the_last_window_to_the_end` 11개 매개변수 | unit PASSED |
| AC-6 | `test_recognition_eval.py::test_song_scores_take_the_best_chunk_pair_per_song` | unit PASSED |
| AC-7 | `test_recognition_eval.py::test_rank_metrics_count_song_queries_only` | unit PASSED |
| AC-8 | `test_recognition_eval.py::test_rejection_metrics_find_the_lowest_threshold_at_the_precision` 8개 매개변수 | unit PASSED |
| AC-9 | `test_recognition_eval.py::test_best_without_drops_the_answer_song` | unit PASSED |
| AC-10 | `test_architecture.py::test_recognition_eval_imports_no_api_ingest_db_or_torch` | unit PASSED |
| AC-11 | 네 모델 각각 refs 400·queries 52·누락 0, JSON 모든 지표·분류·chosen·provenance, R9 별도 대조·문서 대조·오디오 삭제·git 추적 검사 | 데이터·문서 PASS |

순수 채점 모듈의 계약·의존 경계·타입 제한을 대조했다. 손으로 만든 캐시의 46 SONG 정답·6 NONE·SKIP 제외와
R9의 +0.15 포함·0.05 미만 속도 규칙·부분 실행 선택 보류를 별도 스모크로 확인했다.
기본 DB는 읽기 전용 조회 sources=[]였다. 3000·8000·8099가 비어 있을 때 전용 e2e DB/root와 stub로 실행했고 자체 서버는 종료됐다.

## 결정·범위 밖·확인 못 한 것

- 8GB Pascal에 맞춰 sm_61이 있는 CUDA 12.6의 torch 2.7.1을 고정했다. 모델 코드는 실험 경로에만 두고 앱에 연결하지 않았다.
- Windows의 경로·개행·서버 시작 예외와 기존 썸네일 픽스처의 실제 YouTube 재생 오류를 테스트 경계에서 수정했다. 이 선행 수정은 제품 코드를 바꾸지 않았다.
- 실모델 실행 불가는 없다. 기존 PANNs 체크포인트는 미설치여서 관련 E2E 1개는 SKIP이며 이 PC에서 실추론을 확인하지 못했다.
  이는 033 세 신경망의 전체 평가와 별개다. 기존 httpx/Authlib 폐기 경고와 테스트 오디오의 librosa 경고는 범위 밖이다.
- 46 SONG은 고유 40곡, MR 39·live 7이다. 같은 쿼리로 모델·임계값을 골랐고 D도 이번 인식 선택에 포함했다.
  독립 영상·학습 데이터 중복·운영 SEG 후보의 자동 채움 정밀도는 확인하지 못했다. 임계값 확정·일반화 평가는 021에서 수행한다.
- 033은 UI 변경 스펙이 아니다. 별도 수동 라이트/다크 스크린샷은 만들지 않았고 기존 화면 회귀는 실제 Playwright 28개로 확인했다.
- 다음 차례는 **020 곡 인식(CLEWS DVI best, 20초/10초)**이며 사용자 결정 뒤 스펙 정의부터 시작한다. 이번 흐름은 033에서 끝낸다.

## 커밋 목록·작업 트리·전송

요구된 `git log --oneline 92c68eb..HEAD` (보고서 작성 직전 `2b1ff83`까지; 이 보고서 자체 커밋은 제외):

```text
2b1ff83 docs(spec): verify 033 embedding model comparison
f4a8e17 docs(design): choose the embedding model for song recognition
285339c feat(spike): run the 033 embedding comparison
8abac01 feat(spike): add the CLEWS chunk embedder
4f847ac feat(spike): add Discogs-VINet and CQTNet chunk embedders
5ebabaf feat(spike): embed catalog previews and answer-key chapters in chunks
c07d65d test(e2e): keep thumbnail fixtures independent of YouTube playback
ad63b39 test(e2e): normalize Windows paths and clipboard newlines
ef95415 test(e2e): retry timeouts while the server starts on Windows
f64c680 feat(pipeline): measure how well top scores reject songs outside the catalog
d5fa837 test(architecture): keep the recognition eval free of the API and torch
6199d29 feat(pipeline): rank catalog songs by their best chunk match
8060324 feat(pipeline): read the answer key and cut audio into chunk windows
1cdd808 test(architecture): normalize ownership paths on Windows
b9be16b docs(spec): add CLEWS to 033 and hand the run off to the GPU machine
```

Windows 작업 시작은 `b9be16b`다. 보고서 작성 직전 모든 구현·검증 변경은 커밋됐으며 `git status --porcelain=v1`은 빈 출력이었다.
보고서도 커밋한 뒤 상태를 다시 확인하고, HANDOFF의 목표 브랜치로 `git push origin HEAD:refs/heads/033-embedding-bakeoff`한다.
현재 로컬 브랜치 이름은 `daven-park/033-embedding-model-bakeoff`이므로 목적 ref를 명시한다. 최종 push 결과는 종료 메시지와 로컬 `.agent-reports/033.md`에 기록한다.
