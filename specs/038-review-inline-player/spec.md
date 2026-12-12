---
id: "038"
title: 간편 검수 화면의 인라인 영상 재생
status: Done
milestone: M4
domains: [REC]
prd: [FR-16, NFR-04, NFR-08, NFR-09]
depends_on: ["037"]
---

# 038 간편 검수 화면의 인라인 영상 재생

## 배경

사용자는037 검수 화면에서 영상이 보이지 않는다며 iframe으로 바로 표시하라고 요청했다.
현재 scripts/assist_037.html은 버튼 클릭 후에만 iframe을 만들며 실제 YouTube 영상의 unavailable 화면을 재현했다.
공개·임베드 허용 영상이 공식 IFrame API 진단 화면에서는 ready/PLAYING까지 도달했다.
썸네일/iframe 생성만으로 재생 성공을 주장하지 않고 실제 player state/시간 진행을 확인한다.

## 요구사항

- R1. 검수 항목을 열면 공식 YouTube iframe을 즉시 표시한다. 자동 소리 재생은 하지 않고 재생은 사용자 동작으로 시작한다. (FR-16,NFR-08)
- R2. YouTube IFrame API와 실제 origin/widget_referrer·referrer policy로 플레이어를 연결하고,
  ‘해당 구간 재생’은 preview 시작/끝을 사용한다. 다음 항목에서 이전 플레이어/지연 callback을 정리한다. (FR-16)
- R3. API 로딩/준비/재생/자동재생 차단/오류 상태를 한국어로 표시한다. 실패 시 재연결/원본 링크를 제공하고
  외부 제한을 재생 성공으로 표시하지 않는다. (NFR-08)
- R4. 기존 판정/자료/MLflow 계보를 보존하고 재생으로 자동 판정을 기록하지 않는다. 원본 오디오를 다시 보존하거나 프록시하지 않는다. (FR-16,NFR-04)
- R5. 데스크톱·모바일375px·라이트/다크에서 플레이어가 보이며 최소200px 높이를 확보한다. polling/곡 검색이 재생을 초기화하지 않는다. (NFR-09)
- R6. 동일 영상/공식 API가127.0.0.1 origin에서는150, localhost origin에서는PLAYING인 것을 재현했다.
  기본 문서는 localhost로 연결하며 두 loopback origin의 유효 판정을 허용하고 다른 origin은 거절한다.
  기존036 상세 화면은127.0.0.1 origin으로 연결해 저장 키의 출처를 유지한다. (FR-16)

## 수용 기준

| ID | Given / When / Then | R | 티어 |
|---|---|---|---|
| AC-1 | 항목을 열면 버튼 클릭 전에 iframe이 보이고 muted autoplay 없이 준비된다 |R1|실제 브라우저|
| AC-2 | 구간 재생을 누르면 실제 영상이 preview 시작 시각에서 PLAYING/시간 진행하고 구간 끝에서 정지·다음 항목에 이전 재생이 남지 않는다 |R2|실제/합성 브라우저|
| AC-3 | API 실패·player 오류·autoplay 차단에서 안내/재연결/원본 링크가 동작하며 로딩을 성공으로 오인하지 않는다 |R3|합성 실행/실제 브라우저|
| AC-4 | 검수 저장과 자료 역할은 유지되고 재생 시험이 실제 사람 판정을 생성하지 않는다 |R4|HTTP/원본 해시 대조|
| AC-5 |375px·테마 및 polling 후에도 플레이어/입력이 유지된다 |R5|브라우저|
| AC-6 |127 root는 localhost로 redirect되고 localhost root/API·두 loopback POST만 허용, 외부 Origin403·legacy127 저장 출처를 유지한다 |R6|합성 HTTP/브라우저|

## 범위

037 실험용 검수 HTML/로컬 실험 서버의 플레이어·loopback 연결만 수정한다. 앱 frontend/API/DB/모델/학습/원본 음원 저장은 범위 밖이다.
YouTube가 비공개/임베드 금지/로그인을 요구하는 영상의 제한을 우회하지 않는다.

## 미결 사항

없음.

## 검증 기록

2026-11-21, 시작118d9ed·구현0a933dd/a20c647·문서28907ec.
모든 태스크 완료·작업 트리 깨끗한28907ec에서 고정7단계를 순서대로 실행했다.
ruff 통과, format284파일, mypy59 source files. E2E 전8000/3000/8099 비점유·실제 DB sources=[]를 read-only로 확인했다.

```text
============== 466 passed, 175 deselected, 8 warnings in 11.10s ===============
=============== 170 passed, 471 deselected, 2 warnings in 7.71s ===============
636 passed, 5 deselected, 8 warnings in 28.67s
========== 4 passed, 1 skipped, 636 deselected, 2 warnings in 9.75s ===========
```

파일별 src 커버리지 원문:

```text
Name                                                  Stmts   Miss Branch BrPart  Cover   Missing
-------------------------------------------------------------------------------------------------
src\setlister\__init__.py                                 0      0      0      0   100%
src\setlister\api\__init__.py                             0      0      0      0   100%
src\setlister\api\auth.py                                52      0      8      0   100%
src\setlister\api\e2e_session.py                         32      0      6      0   100%
src\setlister\api\main.py                                29      0      0      0   100%
src\setlister\api\ownership.py                           16      0      2      0   100%
src\setlister\api\routers\__init__.py                     0      0      0      0   100%
src\setlister\api\routers\auth.py                        55      0      4      0   100%
src\setlister\api\routers\jobs.py                        95      0     16      0   100%
src\setlister\api\routers\songs.py                       17      0      2      0   100%
src\setlister\api\routers\timeline.py                    13      0      0      0   100%
src\setlister\api\routers\tracks.py                      34      0      2      0   100%
src\setlister\api\schemas.py                             80      0      0      0   100%
src\setlister\api\seed.py                                17      0      2      0   100%
src\setlister\catalog\__init__.py                         0      0      0      0   100%
src\setlister\catalog\answers.py                         75      0     14      0   100%
src\setlister\catalog\build.py                          170      0     56      0   100%
src\setlister\catalog\itunes.py                          96      0     12      0   100%
src\setlister\catalog\models.py                          36      0      0      0   100%
src\setlister\catalog\seed_catalog.py                    25      0      6      0   100%
src\setlister\db\__init__.py                              0      0      0      0   100%
src\setlister\db\database.py                             22      0      4      0   100%
src\setlister\db\models.py                              109      0      0      0   100%
src\setlister\features\__init__.py                        0      0      0      0   100%
src\setlister\features\base.py                            8      0      0      0   100%
src\setlister\features\chroma.py                         18      0      2      0   100%
src\setlister\features\datacos_loader.py                 17      0      6      0   100%
src\setlister\features\synthetic.py                      26      0      2      0   100%
src\setlister\index\__init__.py                           0      0      0      0   100%
src\setlister\index\vector_store.py                      59      0     18      0   100%
src\setlister\ingest\__init__.py                          0      0      0      0   100%
src\setlister\ingest\ffmpeg.py                           31      0      6      0   100%
src\setlister\ingest\orchestrator.py                     33      0      6      0   100%
src\setlister\ingest\pipeline.py                         84      0      8      0   100%
src\setlister\ingest\resume.py                           40      0     10      0   100%
src\setlister\ingest\retry.py                            13      0      4      0   100%
src\setlister\ingest\size_check.py                       31      0      8      0   100%
src\setlister\ingest\youtube.py                          19      0      6      0   100%
src\setlister\pipeline\__init__.py                        0      0      0      0   100%
src\setlister\pipeline\assisted_review.py               101      0     42      0   100%
src\setlister\pipeline\build_catalog_index.py            83      0     16      0   100%
src\setlister\pipeline\build_reference_db.py             28      0      2      0   100%
src\setlister\pipeline\compare_audio.py                  18      0      0      0   100%
src\setlister\pipeline\evaluate.py                       42      0     12      0   100%
src\setlister\pipeline\experiment_tracking.py           102      0     20      0   100%
src\setlister\pipeline\label_review.py                   90      0     38      0   100%
src\setlister\pipeline\recognition_eval.py               87      0     20      0   100%
src\setlister\pipeline\recognition_observability.py      28      0      0      0   100%
src\setlister\pipeline\segment_eval.py                  127      0     20      0   100%
src\setlister\segmentation\__init__.py                    0      0      0      0   100%
src\setlister\segmentation\audioset.py                   50      0     14      0   100%
src\setlister\segmentation\frames.py                     17      0      6      0   100%
src\setlister\segmentation\heuristic.py                  34      0      2      0   100%
src\setlister\segmentation\panns.py                      60      0      8      0   100%
src\setlister\segmentation\spans.py                      40      0      8      0   100%
src\setlister\segmentation\store.py                      21      0      0      0   100%
src\setlister\tracklist\__init__.py                       0      0      0      0   100%
src\setlister\tracklist\schemas.py                       50      0      4      0   100%
src\setlister\tracklist\service.py                       70      0     26      0   100%
-------------------------------------------------------------------------------------------------
TOTAL                                                  2400      0    448      0   100%
```

| AC | 실제 확인 | 결과 |
|---|---|---|
|AC-1|버튼 누르기 전 iframe/ready·autoplay0·실제 localhost 원점/참조|통과|
|AC-2|세 방송 PLAYING/시간 진행·20/30초 끝 정지·전환·다시 재생 파라미터|통과|
|AC-3|합성 callback ready/end/blocked/150/153/retry/stale/timeout/API-failure|통과|
|AC-4|실제 config/83개 후보/036 packet 총85파일 SHA 대조·원본 action 미생성|통과|
|AC-5|375px scrollWidth375·frameHeight200·라이트/다크, polling/테마/곡 검색 후 같은 iframe 유지|통과|
|AC-6|합성 HTTP307/localhost200/두 loopback POST200/외부403/legacy200·legacy127 링크|통과|

src/앱 프론트/API/ERD/DB/모델/lock 변경 없음. src의 Any/맨 컬렉션/type ignore/도메인→API 의존 추가 없음.
scripts HTML은 Node syntax check·합성 callback 및 실제 브라우저로 검증했다. 앱 프론트 파이프라인은 미실행이다.
PANNs e2e1개는 기본 경로 checkpoint 부재로 skip이며 이번 변경과 무관하다.
실제 세 영상 PLAYING/시간 진행·정해진 구간 끝 정지와375px·라이트/다크·polling/곡 검색 보존 확인.
실제 localhost8765 화면의 재생을 확인했고 시험 판정을 실제 action에 쓰지 않았다. 당시85개 입력 SHA 동일/action0.
합성 HTTP localhost/127 POST200·외부/다른 포트403·307/legacy200, 합성 API failure/150/153/blocked/timeout/retry/stale callback 통과.
F:/TrackSync/experiment-backups/20261121-132954-038: SQLite integrity ok·13run·1020파일 SHA 일치, 원본 audio 미복사.
기존036 legacy127 origin과037 assisted 역할을 보존했다. 브라우저 저장소 백업·타 호스트 복구·실제 곡 정답 검수는 미수행.
localhost8765·MLflow5050은 사용자용으로 유지하고 합성8766/진단8767은 종료했다.
다음은037 예외 간편 검수·보류 원인 진단·별도 독립 검증 설계다.020/021은 보류이며 서비스 정확도를 새로 주장하지 않는다.
