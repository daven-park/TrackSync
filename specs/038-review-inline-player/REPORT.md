# 038 인라인 영상 재생 실행 보고

2026-11-21. 사용자가 검수 화면의 unavailable 영상 오류를 보고하며 iframe으로 바로 표시하라고 요청했다.
기존 클릭 후 생성되던 iframe을 공식 YouTube IFrame API가 항목 렌더 시 생성하도록 수정했다.
정답/곡 인식/자동 분류/사용자 판정은 변경하지 않았다.

## 원인 확인과 결과

- 실제 기존 화면의 ‘이 동영상은 볼 수 없습니다’를 재현했다.
- 현재 YouTube metadata에서 iStEwGIhjDo는 public·playable_in_embed=true·age_limit0이었다.
- 동일 공식 API 진단 문서를127.0.0.1 origin으로 열면 standard/nocookie 모두150,
  localhost origin에서는 ready→PLAYING을 확인했다. 단순 iframe 삽입만으로 해결됐다고 쓰지 않았다.
- 루트127 문서만307 localhost로 연결하고 POST Origin 허용을 두 loopback의 정확한 값으로 제한했다.
  외부 origin·다른 포트·localhost.evil은403이다. legacy는 기존127 origin을 유지한다.
- origin/widget_referrer는 실제 페이지 주소이며 referrer policy는 strict-origin-when-cross-origin이다.
  임의의 제3자 app ID/가짜 referer/영상 프록시를 사용하지 않았다.

## 실제 플레이어 확인

|방송|확인|
|---|---|
|iStEwGIhjDo|실제8765 페이지에서 preview13721초 재생→state1/time13731.2057→state0/time13741.0153|
|iStEwGIhjDo 합성 UI|preview175→state1/time191.5485→state0/time195.0114,20초 끝 정지|
|MNGY0OSDY0I 합성 UI|preview3249.410668→state1/time3250.2375→state0/time3279.410668|
|cEcuK4Wb7FI 합성 UI|preview3583…→state1/time3584.4727, 실제 영상 프레임 확인|

합성 UI는 검수 판정을 위한 자료만 합성이며 재생 URL은 같은 공개 방송 원본이다.
곡명/가창 정답을 듣고 확정한 시험은 아니다. PLAYING·시간 진행·영상 프레임 확인만 재생 근거로 썼다.
영상은 클릭 전에 iframe/썸네일이 보이고 준비되며 소리는 사용자 재생 동작으로만 시작한다.
다시 재생은 같은 player의 loadVideoById에 정확한 startSeconds/endSeconds를 전달한다.
전환 시 destroy/타이머 정리/generation 비교로 오래된 callback을 무시한다.

## 검증

| AC | 실제 확인 | 결과 |
|---|---|---|
|AC-1|버튼 누르기 전 iframe/ready·autoplay0·실제 localhost 원점/참조|통과|
|AC-2|세 방송 PLAYING/시간 진행·20/30초 끝 정지·전환·다시 재생 파라미터|통과|
|AC-3|합성 callback ready/end/blocked/150/153/retry/stale/timeout/API-failure|통과|
|AC-4|실제 config/83개 후보/036 packet 총85파일 SHA 대조·원본 action 미생성|통과|
|AC-5|375px scrollWidth375·frameHeight200·라이트/다크, polling/테마/곡 검색 후 같은 iframe 유지|통과|
|AC-6|합성 HTTP307/localhost200/두 loopback POST200/외부403/legacy200·legacy127 링크|통과|

Node syntax check와 합성 비동기 callback 실행을 통과했다. 실제 API 응답/플레이어 상태와 합성 오류 주입은 구분한다.
375px에서 가로 overflow 없이 영상/판정 버튼을 확인했다. src 변경은 없으며 앱 프론트/모델/lock도 변경하지 않았다.
최종 고정7단계 원문 결과/파일별 커버리지는 spec.md 검증 기록과 .agent-reports/038.md에 덧붙인다.

## 태스크

|태스크|RED / GREEN|커밋|
|---|---|---|
|T1|실제 HTTP 기대307에200 RED / redirect·origin·legacy GREEN|0a933dd|
|T2|N/A UI: 기존 지연 생성/150 재현 / 실제 플레이어·합성 오류/수명주기 GREEN|a20c647|
|T3|N/A 문서/실행 / 출처·원본·백업|28907ec|

내가 내린 결정: 원인은 이 환경의 origin별 실측으로 제한해 기록했다. 모든150 오류가 IP 때문이라고 일반화하지 않는다.
API 준비는 실제 재생과 구별하고 자동재생은 하지 않는다.200px 모바일 최소 높이를 유지한다.
원클릭 검수·assisted 역할·85개 입력 hash·legacy 출처를 보존하며 재생을 판정/청취 완료로 기록하지 않는다.
범위 밖: 실제 곡명/경계·서비스 정확도·로그인/지역/소유자 제한을 가진 다른 영상의 재생 보장.
다음: 예외 항목 간편 검수와 보류 원인 진단·별도 독립 검증 설계,020/021 보류 유지.

2026-11-21T04:29:54Z에 실제 config/83 candidate/036 packet85개 SHA가 모두 같고 실제 action0개임을 확인했다.
재생과 화면 시험은 실제 판정을 만들지 않았다. 이후 사용자가 직접 저장하는 action은 별도로 유지된다.
F:/TrackSync/experiment-backups/20261121-132954-038에 SQLite online backup integrity ok·13run·1020파일 SHA 일치를 확인했다.
038 설정/검증/코드 사본도 E:와 함께 보존했고 원본 오디오는 복사하지 않았다.
브라우저 localStorage 자체와 E:/F: 물리적 독립·타 호스트 복구는 확인하지 않았다.

공식 참고: [YouTube IFrame API](https://developers.google.com/youtube/iframe_api_reference),
[client identity/Referer·최소 크기](https://developers.google.com/youtube/terms/required-minimum-functionality#embedded-player-api-client-identity).

## 최종 검증 원문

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
