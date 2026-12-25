# 실험 기록과 서비스 정확도 검증

034는 추론 실험의 입력·코드·결과를 보존하고 평가셋 역할을 검사하는 도구다.
MLflow가 독립 정답이나 서비스 정확도를 자동으로 보장하지는 않는다.
033의 개발 비교와 [독립 감사](../specs/034-experiment-provenance/audit/overview.md)를 출발점으로 사용한다.

## Dev MLflow 접속

| 사용처 | 연결 주소와 저장 위치 |
|---|---|
| Dev 서비스 분석 | 백엔드 컨테이너가 `http://mlflow:5000`의 `TrackSync/service-analysis-dev` 실험에 기록한다. VM의 `$TRACKSYNC_STATE_DIR/mlflow/`에 `mlflow.db`와 `artifacts/`가 남는다. |
| 검수와 평가 | [공통 접속 주소](../scripts/mlflow_endpoint.py)는 `http://localhost:15000`이다. `observe_035.py`, `review_036.py`, 037 검수 도구와 `log_*.py`가 사용한다. 실험 이름은 각 도구가 정한다. |
| 033 개발 비교 보존 | [track_034.py](../scripts/track_034.py)는 지정한 저장 경로의 `mlflow/metadata.db`와 `mlflow/artifacts/`를 사용한다. [로컬 UI](#로컬-ui)의 5050 포트는 이 보관본을 조회할 때 쓴다. |

1. [IAP 접속 절차](../deploy/README.md#loopback과-iap-접속)에 따라 운영자 PC에서 SSH 터널을 열고 유지한다.
2. 같은 PC에서 `curl -fsS http://localhost:15000/version`으로 응답을 확인한다. 브라우저와 평가 도구에서도 허용된 호스트 이름인 `localhost`를 사용한다.
3. 새 분석을 검증할 때는 Dev 실험에서 해당 Run의 종료 상태와 `tracksync.git_sha`를 배포 SHA와 대조한다. 평가 스크립트는 실행 전에 입력과 결과물을 Dev 서버에 전송해도 되는지 확인한다.

아래 실험 기록에 있는 5050 링크와 Run ID는 당시 저장소를 가리킨다. 2026-12-25에 Cloud SQL의 Run 49건을 ID 그대로 Dev에 이전했다. 기존 Dev 3건을 포함해 이전 직후 총 52건이었다. 같은 영상의 예전 분석은 `TrackSync/service-analysis-dev-legacy`로 분리했다. Dev에서 과거 Run을 찾을 때에는 실험 번호가 달라질 수 있으므로 Run ID를 사용한다.

## 후속 워크트리 인계 · 음원과 가사로 곡명 비교

### 확보한 입력

| 자료 | 확보 상태 | 후속 용도 |
| --- | --- | --- |
| [058](../specs/058-sealed-locked-pilot/REPORT.md) | 기존 사람 판정 12구간과 CLEWS 결과, 원본 평가 WAV와 SHA-256이 일치하는 복구본 12개 | STT와 가사 결합 규칙 개발 |
| [069](../specs/069-sealed-fresh-pilot-evaluation/REPORT.md) | 기존 사람 판정 8구간과 CLEWS 결과, 원본 평가 WAV와 SHA-256이 일치하는 복구본 8개 | 규칙을 고정한 뒤 기존 음원 기준선과 전후 비교 |
| 새 독립 평가셋 | 구성 전. 목표 60구간은 목록 내 가창 40, 목록 밖 가창 8, 대화·배경음악·재생 음원 각 4 | 처음 보는 방송에서 개선과 오수락 확인 |

복구한 20초 WAV와 개별 해시는 로컬 `E:/TrackSync/experiments/lyrics-comparison-inputs/manifest.json` 및 그 하위 폴더에 있다. 058·069의 정답과 기존 결과는 유지한다. 두 파일럿은 이미 채점에 사용했으므로 새로운 독립 평가로 집계하지 않는다. 새 평가셋의 영상·방송 묶음은 개발 자료와 분리한다. 복구한 입력은 방송에서 잘라낸 클립이며, 곡별 가사 검색에는 별도의 사용 가능한 참조 음원 또는 가사 자료가 필요하다.

### 후속 작업과 완료 기준

1. Whisper를 독립 평가 스크립트에 먼저 연결한다. 같은 입력과 동일한 카탈로그에서 **CLEWS 음원만**, **Whisper 전사 기반 가사만**, **음원 + 가사**를 비교한다. 가사를 얻지 못한 구간도 분모에 남긴다.
2. 기존 MLflow `TrackSync/recognition-validation`에서 같은 데이터셋 버전·해시를 연결하고 방식별 Run을 만든다. 모델과 코드 버전, 참조 해시, 설정, Top-1·Top-3의 건수와 분모, 추가 정답·새 오답, 목록 밖·비가창 오수락, 전사 실패 및 처리 시간을 남긴다.
3. 새 독립 평가에서 결과를 확인하고 적용 방식을 선택한다. 서비스는 곡명 후보와 사용자 확정을 우선한다. 운영 자동 채움의 정밀도 95% 기준과 첫 가창 시작 ±3초 검증은 별도로 유지한다.
4. 새 워크트리의 E2E는 실제 영상 파일 업로드 → 오디오 추출과 실제 모델 실행 → 타임라인에 가창 시각과 곡명 후보 표시까지 확인한다. 전사 실패 시 음원 후보가 유지되는 경우도 검증한다.

현재 코드에는 영상 처리·가창 후보 생성과 로컬 CLEWS 곡 추천·직접 확정이 있다. [071 기능 검증](../specs/071-local-song-review/spec.md)은 완료됐으며, STT·가사 결합 실측과 위 경로의 E2E는 시작 전이다. GCP의 실제 Google 로그인과 YouTube 링크 수집 검증은 보류 중이다.

## 046 새 양성 후보 청취 준비 (2026-11-24)

후속[047 평가](../specs/047-sealed-positive-pilot/REPORT.md)에서새5창의잠긴최초평가를완료했다.
엄격문자열known1의순위는raw13위/cosine5위,raw수락0/cosine수락1이다.
두입력에오타/악센트차이확인이필요하고cosine수락창도그중하나여서실제오수락으로확정하지않는다.
원본/최초결과를바꾸지않고[047 후속규칙](../specs/047-sealed-positive-pilot/HANDOFF.md)에따라post-test정체확인을별도로기록한다.
새학습없이원래405reference를재사용했고새test5창만GTX1080에서추출했다. 준비046Dataset은덮지않는다.

후속046은[새검수화면](http://localhost:8768/)에5창/100초를준비했다.
고정405곡·엄격제목/가수기준으로47개공개후보를조사했으나eligible방송은1개여서,
기존045보정용6개를이미점수를본보정/개발역할로재사용하고그새방송5창을독립test로분리했다.
045의test를재사용하지않으며실제새정답/새추론은0회다.
3개공개곡목단서는정답으로승인하지않았다. 준비Dataset은5행/expectations0/Trace5개다.
[사용자작업](../specs/046-catalog-positive-review/USER_ACTIONS.md)·[후속접근규칙](../specs/046-catalog-positive-review/HANDOFF.md)을따른다.
준비원본/과거조사시도/SHA는E:/TrackSync/experiments/review-046과-attempt-1/2/3에있다.

## 045 봉인 판정과 공식 raw 거리 파일럿 (2026-11-23)

[045 결과와 한계](../specs/045-raw-blind-pilot/REPORT.md): 사람이 봉인한 12창으로 고정405곡의 새 raw 검색을 평가했다.
calibration은 known1/목록밖선언4/미확정1, test는 known0/목록밖선언2/비가창3/미확정1이다.
원래목록밖선언중Shawn곡1개는엄격제목·가수일치로파생known연결했으며원래판정은보존했다.
calibration known거리1.482480과밖선언최소거리1.479797이겹쳐사전규칙대로reject_all을고정했다.
test의두정책수락0은정확도100%가아니며known식별정확도/수락precision은분모가없다.

GTX1080에서 reference405곡/810창과 query12창을 새로 추출해raw/norm·모델/코드·오디오SHA·실제단계별시간을보존했다.
공식raw거리와동일raw의cosine순위를비교했지만수락운영점은새calibration규칙/과거임계값으로서로다르다.
configuration-lock이후test를1회계산하고재실행은검증후기존결과를쓴다. 소모된test로다시독립성능을주장하지않는다.
새MLflow run과calibration/test각6행Dataset,recorded_output trace/준비한계Issue를만들고044준비Dataset은수정하지않는다.
원본/전체순위/lock/실행환경은E:/TrackSync/experiments/review-045,runID는mlflow-receipt.json에있다.

```powershell
. ./.agent-reports/033-env.ps1
uv run python scripts/evaluate_045.py --stage test
& .venv-gpu/Scripts/python.exe scripts/log_045.py
```

위명령은완료결과를검증·재사용한다. 체크포인트전체hash확인시간과MLflow게시시간은실제추론지연시간이아니다.
후속수집·새양성검증·020보류조건은[045 HANDOFF](../specs/045-raw-blind-pilot/HANDOFF.md)를따른다.

## 042 검수 후 진단과 개발 인덱스 비교 (2026-11-22)

확인 필요8개는 사용자 판정1confirm/5correct/2unsure로 저장됐다. [042 보고서](../specs/042-review-catalog-diagnostics/REPORT.md)와
[사용자 할 일](../specs/042-review-catalog-diagnostics/USER_ACTIONS.md)에 실측 수치와 다음 검증을 정리했다.
교정한5곡의 같은 제목/가수는 기존400곡 메타데이터에서 확인되지 않았고, provider 단서에 따라 프리뷰5개를 별도 임베딩했다.
두 모델의 원래83개 top5를 재현한 뒤400곡 prefix를 유지한405곡 실험 인덱스로 비교했다. 임계값/모델/질의벡터는 바꾸지 않았다.

사람이 판정한 원래 재생창6개에서 CLEWS1/6→4/6, CQTNet0/6→3/6이었다. CLEWS는 긴 구간 전체의 max를 고르면6/6이지만
이는 주 지표가 아니다. 미확정2와 미검수75를 기대 정답으로 채우지 않았고, 정답을 보고 레퍼런스를 추가한 개발 진단이다.
실제 서비스 정확도/독립 test/모델 학습 성능으로 표시하지 않는다. 새 인덱스의 자동 초안4개에도 미확정1·미검수2가 있어 운영 승격하지 않았다.

[MLflow run](http://127.0.0.1:5050/#/experiments/1/runs/4ff96bcc519b47ec85b1bdba950e965d)에 원본/확장 결과·83 recorded_output trace·
재생창 사람 판정6개 Dataset을 보존했다. 모두 assisted_development_diagnostic/eligible_for_independent_test=false다.
레퍼런스용 임시 프리뷰는 즉시 삭제했고, 원래400곡 인덱스·83후보·사용자 판정·입력 SHA는 유지했다.

재현(PowerShell, 기존 동결 snapshot 재사용):

```powershell
. ./.agent-reports/033-env.ps1
uv run python scripts/diagnose_042.py --stage prepare
& .venv-gpu/Scripts/python.exe scripts/compare_042.py --model clews
& .venv-gpu/Scripts/python.exe scripts/compare_042.py --model cqtnet
uv run python scripts/compare_042.py --model combine
& .venv-gpu/Scripts/python.exe scripts/log_042.py
```

사용자가 나중에 저장하는 새 판정은 원래action에 append하며 이번 실험의 동결 라벨을 소급 수정하지 않는다.
다음은 남은 재생창 불일치·카탈로그 밖 곡 거절/구간 집계 보정 프로토콜과 별도 독립 평가 설계다.020/021은 자동 착수하지 않는다.

## 043 창별 수락 개발 진단 (2026-11-23)

[043 보고서](../specs/043-local-window-acceptance/REPORT.md): 83개×663개 창을 400/405곡 인덱스로 재검색했다.
405곡에서 확정 검수창6개 중2개 수락/2개 맞음/4개 보류다. 미검수·미확정은 별도이며 서비스 정확도가 아니다.
정답 reference 제외 proxy6개는 threshold만5개 수락, 동일창 margin/모델 합의까지 쓰면0개 수락이었다.
실제 unknown/BGM/talk 평가와 구분하며 지원 창의 외곽을 가창 경계로 표시하지 않는다.
결과는 `E:/TrackSync/experiments/review-043`, 실패 시도는 `review-043-attempt-1`에 보존했다.

```powershell
. ./.agent-reports/033-env.ps1
uv run python scripts/replay_043.py
& .venv-gpu/Scripts/python.exe scripts/log_043.py
```

다음 단계는 점수 미노출 새 자료의 작은 독립 청취 준비다. 기존 정규화 캐시는 raw 공식 거리 복원이 불가능하다.

## 044 새 방송의 짧은 독립 청취 준비 (2026-11-23)

[새 청취 화면](http://localhost:8766/) · [사용자 작업](../specs/044-blind-pilot-review/USER_ACTIONS.md) ·
[후속 실행 규칙](../specs/044-blind-pilot-review/HANDOFF.md).
기존 방송을 제외하고2E5P68G2Qd4를calibration, Vo_S64wox3U를test로 동결했다.
각 방송은 공개 노래 챕터 기반4개+전역표본2개, 각20초로 총12개/240초다. 제목·예측을 정답으로 복사하지 않는다.
packet SHA는 `7b28a0ec5b7b05386f0207e700dc4341cd338e74a6ad7e0db75c2cc248ee5cba`이며 reference405곡을 먼저 고정했다.

선언 판정은append/fsync하고 미확정은unresolved로남긴다. 미검수 봉인은거절한다.
미래 에이전트는 아래 명령으로 내용 없는 저장 수만 확인한다. test는 calibration configuration lock 뒤1회만 연다.

```powershell
. ./.agent-reports/033-env.ps1
uv run python scripts/status_044.py
& .venv-gpu/Scripts/python.exe scripts/log_044.py
```

MLflow에는12개 unlabeled Dataset/collection_preparation Trace를 기록하며 expectations는0개다.
실제 인식 추론·정확도·HUMAN 피드백을 생성하지 않았다. 봉인된 사람 자료와 별도로 구분한다.
이 작은 pilot는 전체 SEG 가창 경계나 서비스 합격을 입증하지 않는다. 020/021은 계속 보류한다.

## 현재 사용: 037 간편 검수 (2026-11-21)

[간편 검수](http://localhost:8765/)에서 확인 필요 항목을 하나씩 짧게 듣고
`맞아요 / 다른 곡이에요 / 노래 아님 / 모르겠어요` 중 선택한다. 서버가 자동 저장하므로
이름·근거·시간·JSON을 매번 입력하지 않는다. 교정할 때만 곡 검색을 연다.
`판정 기록`에서 수정할 수 있고 `기록 내려받기`는 선택형 백업이다.
`자동 정리`의 초안·보류와 `품질 표본 · 선택`은 기본 검수 목록과 분리했다.

039에서 목록에 없는 곡도 검색해 추가할 수 있다. `다른 곡이에요` 또는 `곡을 알아요` → 곡명/가수 입력 →
`온라인 검색` → 가수·앨범·길이 확인 → `추가하고 이 곡으로 저장`을 누른다.
기본 iTunes 미국 목록이며 한국/일본도 선택할 수 있다. 기존에 등록된 track ID는 원래 ID를 재사용하고
`이 곡으로 저장`으로 표시한다. 검색 결과는 최대20곡이며 검색 실패와 결과 없음은 별도 상태다.
프리뷰가 없어도 metadata로 교정할 수 있다. 검색 중 영상 iframe은 바뀌지 않는다.

추가 곡은 검수와 다른 구간 교정에 즉시 쓸 수 있지만 **자동 인식 반영 대기**다.
별도 `catalog-additions.jsonl`에 provider ID·제목·가수·앨범·길이·국가·추가 시각·기존 packet SHA·응답 SHA를
append/fsync한다. 재시작 뒤에도 유지되며 기존400곡 config/catalog/reference와83개 자동 후보는 바꾸지 않는다.
자동 인식에 넣으려면 후속 레퍼런스 취득/임베딩/인덱스 버전 검증이 필요하다. 이번 작업은 학습이나 인덱스 재빌드가 아니다.
검색/lookup의 공개 metadata 응답 bytes는 `receipts/catalog-http/<sha>.body`, 요청 URL·상태·시각은 요청별JSON으로 보존한다.
음원/프리뷰 오디오를 내려받지 않는다. 같은 검색어/국가의 성공 결과는600초 cache, 외부 요청은 기존3초 간격을 따른다.

추가 후 판정 실패 시 곡 metadata는 유지되고 재시도 안내가 나온다. 저장 여부가 모호하면 `판정 기록`을 확인한다.
`기록 내려받기`의 catalog는 기존+추가 목록이며 `catalog_additions`, `current_catalog_version`,
`inference_catalog_size=400`, `reference_registration_pending`을 함께 낸다.
MLflow action artifact와 feedback에 원래400곡 포함 여부와 catalog version·등록 대기 상태를 연결한다.
`review_catalog_additions`는 metadata 추가 수이며 정확도가 아니다. 판정이 없어도 추가만 있으면 동기화한다.
MLflow 장애가 나도 로컬 metadata/판정은 유지하고 재시도한다. 검수로 추가한 곡을 넣어 과거400곡 비교 성적을 소급 변경하지 않는다.
API·원본 보존·실행 증거는 [039 보고서](../specs/039-review-song-search/REPORT.md)를 따른다.

040에서 국가별 빈 검색을 보완했다. 실제 KR에서 `관객이 될게`, `iu`가200/0건이었지만
US에는 IU의 `I stan U` 등이 있었다. 선택 국가에0건이면 미국을 자동 검색하고 안내한다.
선택한 결과의 실제 국가로 Lookup하므로 한국 선택 상태에서 미국 결과도 저장할 수 있다.
0건은 곡이 존재하지 않는다는 판단이 아니다. provider 장애는 오류 상태로 유지한다.

`YouTube 음원 검색`은 같은 입력에 `official audio`를 덧붙여 yt-dlp의 metadata 검색8개를 가져온다.
곡명과 가수를 함께 입력하고 제목·채널·길이·출처 단서와 YouTube/YouTube Music 링크로 선택한다.
추가 시 서버가 영상ID를 다시 조회한다. `track/artist`와 `Provided to YouTube by`·`Auto-generated by YouTube`
표기가 모두 있으면 유통 음원 단서, 인증채널+Official/VEVO 채널명은 공식 후보로 구분한다.
인증 badge만, 영상 제목 Official만, Topic 채널명만으로 공식이라고 확정하지 않는다.
후보는 권리/곡 일치의 자동 인증이 아니며 사용자가 원본을 확인한다. 출처 불충분·private/진행중방송은 추가하지 않는다.
공식 라이브클립도 선택할 수 있으므로 스튜디오 음원과 같은 녹음으로 자동 병합하지 않는다.

YouTube 곡은 `yt:<video_id>`, 별도 `catalog-youtube-additions.jsonl`과 조회 시각·SHA·extractor출력/실패receipt로 보존한다.
같은videoID만 중복 제거하며 기존iTunes ID와 곡명만 보고 합치지 않는다. 오디오·영상은 다운로드하지 않는다.
metadata 출처를 검수/export/MLflow에 연결하고 자동인식 반영대기를 유지한다. 기존039 파일·400곡 추론/83후보/원래 점수는 유지한다.
실제 `아이유 관객이 될게` 검색과 `_ZfT3M6ZKEM` 유통 음원(앨범The Winning·193초)을 확인했다.
상세 결과/한계는 [040 보고서](../specs/040-review-youtube-source/REPORT.md)를 따른다.

041부터 이 검색은 **YouTube Music 등록 오디오만** 허용한다. 일반 검색8개는후보발견만담당하고
Music도메인의 player metadata `musicVideoType=MUSIC_VIDEO_TYPE_ATV`를각각재조회한다.
뮤직비디오(OMV)·일반사용자영상(UGC)·라이브영상·동일IDmetadata에Music유형이없는영상은제외한다.
가수의공식채널/제목Official만으로허용하지않는다. 기존일반영상ID도추가검사를우회하지못한다.
기존기록은이력으로보존하되저장된곡선택에는Music검증표시가있는새음원만노출한다.
화면에는Music링크만제공한다. Music로그인/Premium재생제한과metadata음원등록은구분한다.
이환경의Music전용검색은빈응답이어서공개후보발견→Music등록검증을사용하며 Music카탈로그전체검색으로주장하지않는다.
Music에등록된라이브앨범오디오도ATV라면음원이지만공연영상클립은허용하지않는다.
원본metadata응답·요청조건/조회시각/SHA를 `receipts/catalog-music`에기록하고기존400곡/83후보와학습/인덱스는유지한다.

038에서 영상을 항목 안에 바로 표시하도록 고쳤다. 공식 YouTube IFrame API로 준비 상태를 확인하고
`해당20초 재생` 버튼으로 지정 구간을 재생한다(표본은30초). 소리를 자동으로 틀지 않는다.
세 방송 모두 실제 PLAYING/시간 진행을 확인했다. 준비됨·재생 중·구간 종료·오류는 별도로 안내한다.
현재 환경에서 동일 공식 플레이어가127.0.0.1 origin에는150 오류를 내고 localhost origin에는 실제 재생됐다.
기존127.0.0.1:8765 주소도 localhost:8765로 자동 연결한다. 두 loopback 출처의 판정은 같은 E: 서버 파일에 저장한다.
이전036 상세 화면은127.0.0.1 출처로 열어 기존 브라우저 저장 키의 출처를 유지한다.
API 로딩 실패/영상 제한은 다시 연결과 원본 seek 링크로 안내하며 검수 완료로 처리하지 않는다.
원본 영상을 다운로드/프록시해 저장하거나 영상 제한을 우회하지 않았다.

| 방송 ID | 실제 PANNs 후보 | 확인 필요 | 자동 초안 | 곡명 보류 |
|---|---:|---:|---:|---:|
| MNGY0OSDY0I |35|3|0|32|
| iStEwGIhjDo |41|5|2|34|
| cEcuK4Wb7FI |7|0|0|7|
| 합계 |83|8|2|73|

이 표는 초기 자동 분류다. 사람의 정답이나 정확도가 아니다. 낮은 검색 점수는 곡명을 비워 보류하며
노래 없음/NONE으로 바꾸지 않는다. 기준을 넘은 후보 중 작은 점수 차·두 모델 불일치·구간별 곡명 충돌만
기본 확인 목록에 보낸다. 자동 초안2개도 검수 전이다. 보류73개를 사람이 반드시 검수할 필요는 없다.
공통 오답·미검출은 예외 목록만으로 보장할 수 없어 점수 조회 전에 고정한30초 표본9개를 선택형으로 제공한다.
전체62챕터 완료 조건은 이 모드에 없다.

원클릭 판정은 재생한 부분의 곡 동일성 확인(`displayed_window_identity_only`)이다.
전체 가창 경계·긴 구간 안의 모든 곡·청취 완료를 프로그램이 인증하지 않는다.
정답을 보고 만들어진 값과 혼동하지 않도록 자동 결과와 사용자 판정을 별개로 보존한다.
이번3개 영상은 `assisted_review`, `eligible_for_independent_test=false`다. 036의 미소비 test 제안 역할은
이 새 진행에서 승계하지 않는다. 036 packet/원본 양식은 당시 기록으로 보존하며 자동 정답으로 덮어쓰지 않는다.
기존 브라우저 초안 저장 키도 건드리지 않고 [이전 상세 화면](http://127.0.0.1:8765/legacy/)으로 연결한다.

실제 오디오를 내려받아600초 청크86개를 PANNs 운영 매핑/병합 규칙으로 분석했다.
CLEWS·CQTNet은 기존400곡 인덱스의 L2-normalized cosine,20초 창/10초 간격을 사용했다.
CLEWS 시작 임계값0.6362808346748352·margin0.05·window agreement0.7은 초안 규칙이며 새 정답에 맞춰 보정하지 않았다.
서로 다른 모델도 같은 오답을 낼 수 있고 이 설정은 검증된 서비스 보정값이 아니다.
원본 catalog·기존 answers·모델 configuration SHA와 Sony 소스 commit/깨끗함을 확인했다.
83개 query vector로 두 모델의 순위를 재계산해 저장된 top5와 일치함을 확인했다. 이 재현 검사는 정확도 평가가 아니다.
분석 완료 후 원본/임시 오디오는 삭제하고 frame 확률·query vector·decoded SHA·설정·코드·패키지·실행 로그를 남겼다.
토크 영상 마지막 청크의 ffmpeg Opus 메시지는 원문 로그에 남겼다. 종료 코드0·길이 검증은 통과했지만 말미 청취 검증은 하지 않았다.

MLflow [실제 분석 run](http://127.0.0.1:5050/#/experiments/1/runs/ed176f9d78b246118f5874436033137d),
Dataset `d-b22d5b29de31436a8d1a5eb73f179164`에 기대 정답 없는83개 입력을 연결했다.
Trace83개는 `recorded_output` 게시이며 실제 추론을 그 시각에 다시 한 기록이나 추론 지연 측정으로 표시하지 않는다.
원본 증거306개와 추가 실행 로그/도구 코드33개의 SHA를 보존했다.
실제 검수 action은 E:에 먼저 append/fsync한 뒤 같은 run의 action artifact·현재 판정 수·해당 trace feedback으로 연결한다.
MLflow 장애는 로컬 저장 성공을 취소하지 않는다. 동기화 상태/오류를 보존하고 다음 조회/서버 재시작 시 재시도한다.
실제 사용자만 HUMAN source, 합성 UI 시험은 CODE source다. 표본 판정은 action artifact에 남긴다.
자동 초안을 독립 expectation으로 채우거나 새 정확도·100% 수치를 만들지 않는다.

자료는 `E:/TrackSync/experiments/review-037`에 있다. `config.json`은 초기 입력/규칙/표본,
`jobs/`는 실제 진행·실패, `candidates/`는 자동 분류, `vectors/`는 두 모델 query/decoded SHA,
`receipts/`는 버전별 코드·실행/패키지·로그, `actions.jsonl`은 사람 판정 이력이다.
`mlflow-sync.json`은 동기화 상태이며 자동값과 사람 입력을 섞어 덮어쓰지 않는다.

현재 서버를 다시 시작할 때(PowerShell, 저장소 루트):

```powershell
& .venv/Scripts/python.exe scripts/assist_037_server.py --root E:/TrackSync/experiments/review-037 --port 8765
```

분석 재개는 GPU 환경에서 영상·청크별로 한다. `segment --count`는1~5개 청크를 순차 실행한다.
`recognize --limit`는 남은 후보 수를 제한하며 완료한 파일은 재사용한다.
완료 후 `--stage log`는 동일 snapshot을 중복 등록하지 않는다. 사람 판정 후 새 snapshot을 명시적으로 남길 수도 있다.
저장소의 앱 API/DB/프론트/lock은 변경하지 않았다. 학습·외부 LLM 호출·020/021 구현은 하지 않았다.

PANNs GPU 환경에 `panns-inference==0.1.1`, `torchlibrosa==0.1.0`만 추가했고 기존125개 패키지 버전은 유지했다.
공식 [PANNs 체크포인트](https://zenodo.org/records/3987831)의 publisher MD5
`70539c43c18b6a289b3199c503a82c5a` 및 SHA256
`dd3b4043a87d4ec13df8082c0fcfee3fb5084151808e47e060987a95eabdd142`를 확인했다.
설정은 [037 스펙](../specs/037-assisted-exception-review/spec.md)·[실행 보고](../specs/037-assisted-exception-review/REPORT.md)에 있다.

## 035에서 연결한 화면 (2026-11-18)

[MLflow GenAI](http://127.0.0.1:5050/#/experiments/1/overview?workflowType=genai)에서 아래 기록을 볼 수 있다.
035 검증 당시에는 로컬 Python 서버를 포그라운드로 실행했다. 현재 평가 도구의 연결 방법은 [Dev MLflow 접속](#dev-mlflow-접속)을 따른다.

| 메뉴 | 실제 연결 내용 |
|---|---|
| Datasets | 개발셋52개 `tracksync_035_development_f5b674d5668f`, 검수 대기62개 `tracksync_035_draft_unreviewed_9b850a531f9c` |
| Traces | 4모델×52개 실제 캐시 검색 요청208개, query 식별자·벡터 shape/hash·상위5곡·고정 임계값 판정 |
| Evaluation runs | 4개의 완료 run, 코드 평가 Feedback1,016개, SONG/NONE 분모와 서비스 지표 |
| Dashboard | Usage의 요청 수·instrumented cache latency·실행 예외, Quality의 평가별 집계 |
| Judges | `retrieval_assessment_v1` Custom code Version1, 재조회/실행 검증, Evaluating traces OFF |
| Issues | 개발셋 오답 수락1건을 CODE 근거로 수동 등록, 검색/판정 span에 연결, pending(Open) |

4개 완료 run만 보려면 Evaluation runs 검색에 다음을 넣는다. 과거 import·실패·smoke 기록도 그대로 보존했다.

```text
tags.run_kind = 'cached_vector_replay' and tags.stage = 'evaluation' and attributes.status = 'FINISHED'
```

| 모델 | run id | SONG top1 | SONG top5 | 정답 수락 | 오답 수락 | 거절 |
|---|---|---:|---:|---:|---:|---:|
| chroma@0 | `7c467205712f4eaea3e9394c50d383bf` | 7/46 | 12/46 | 2 | 0 | 50 |
| Discogs-VINet | `1cd9b6ccad1c45b192e53638cabc73ce` | 18/46 | 25/46 | 1 | 0 | 51 |
| CQTNet | `341762ed66f046f7ae2a5f1e2ab1e731` | 32/46 | 41/46 | 24 | 0 | 28 |
| CLEWS | `dae3a64286504761974a89d1aeb83382` | 45/46 | 46/46 | 45 | 1 | 6 |

전체52개=SONG46+NONE6. 이번 기록은 `cached_vector_replay/development`다.
기존 벡터로 검색을 새로 수행했으며 모델 추론·오디오 디코딩·SEG·추가학습은 수행하지 않았다.
4모델의 과거033 top1/top5와034의 모든 actual 지표를 원격 run 조회로 대조했고, 입력artifact48개를 다운로드해 SHA·size를 확인했다.
대표 Trace `tr-671cda02c6aba43b8204f8eaf54d1427`는 요청 직후 ID를 저장했고 별도60초 제한 프로세스에서4개 span·입출력·시각·experiment를 확인했다.

`correct_accepted/mean`은 전체52개 중 정답 수락 비율이다. `service.accepted_precision`은 수락한 쿼리만 분모로 사용한다.
`top1_correct/mean`, `top5_correct/mean`은 SONG46개, `none_rejected/mean`은 NONE6개만 분모로 사용한다.
Dashboard Errors는 검색 실행 예외를 집계한다. 오인식은 false_accepted와 service.incorrect_accepted로 확인한다.
MLflow3.18 Quality의 boolean Feedback은 count 중심으로 표시되어 Average Value가 `-`일 수 있다. 정확한 비율은 Evaluation runs의 `/mean`과 `service.*`에 있다.
캐시 latency에는 계측·로깅 및 동시 실행 영향이 포함된다. 모델 추론 성능이나 서비스 처리 시간의 근거로 사용하지 않는다.

Issue `iss-8e0844c91c904e319afc1138ffd94b0b`는 개발셋 row13의 Best Part 정답(`it1294891012`)에
Don’t Forget(`it1615548707`)을 score0.6572502851≥threshold0.6362808347로 수락한 요청이다.
Trace `tr-e94221165eb46d7cf0fffe1cea4c6638`의 검색·판정 span을 evidence로 연결했다.
원인과 기존 라벨의 독립 청취 검수가 남아 있어 pending이다. 자동 AI issue detection·LLM judge·자동 monitor는 실행하지 않았다.

새 방송62챕터는 기대값·예측 없이 등록했다. NONE은 명시적 정답이고 unreviewed는 정답 미확정이다.
MLflow3.18은 최상위 null Expectation을 평가에서 거절하므로 개발 기대값은
`{"recognition_target":{"expected_song_id":null}}` 구조로 NONE을 보존한다.
최초 단순 null Dataset(`…24872186868b`)은 `status=superseded`로 보존하고 실패 run도 남겼다.
SDK가 expectation을 HUMAN source로 표시하는 경우에도 `independent_review=unverified_legacy_labels`이며 독립 검수를 뜻하지 않는다.

도구는 [035 스펙](../specs/035-mlflow-observability/spec.md)과 `scripts/observe_035.py`다.
기록 영수증·원본 Dataset JSON·쿼리별 결과는 `E:/TrackSync/experiments/observability-035`에 있다.
run에는 당시 스크립트·순수 평가 코드·카탈로그·라벨·설정/환경·벡터 자체와 hash를 남겼다.
실행 당시 미커밋 변경은 collector_dirty=true와 코드 artifact로 명시했다. 뒤의 정리 커밋을 당시 실행 revision으로 소급하지 않는다.
원본033 catalog/answers/results/cache는 변경하지 않았다.

기존 기록을 확인하는 명령(새 예측 실행 없음):

```powershell
.venv-gpu/Scripts/python.exe scripts/observe_035.py --storage E:/TrackSync/experiments --stage verify
.venv-gpu/Scripts/python.exe scripts/observe_035.py --storage E:/TrackSync/experiments --stage judge
.venv-gpu/Scripts/python.exe scripts/observe_035.py --storage E:/TrackSync/experiments --stage issues
```

`datasets`, `smoke`, `evaluate --model clews`는 새 기록 생성 단계다. 저장된 영수증이 있으면 중복 실행을 거절한다.
독립 서비스 평가에는 별도의 검수 라벨과 스펙이 필요하다. CLI에 test 평가 옵션은 없다.

이번 backup: `F:/TrackSync/experiment-backups/20261118-001018`.
SQLite online backup integrity_check=ok,10개run, artifact/후보/snapshot/receipt/035 결과240개 파일의 SHA 일치를 확인했다.
Git 전체 이력은 `F:/TrackSync/experiment-backups/repository-035-61685d8.bundle`(구현까지)에도 보존했다.
복구 시 DB와 artifact의 E: 절대경로 관계를 유지한다. F:의 물리적 디스크 독립성과 다른 호스트 복구는 아직 확인하지 않았다.

## 036 독립 검수 시작 (2026-11-18)

아래는036 당시의 전수 독립 검수 절차다. 현재 기본 화면은 위037 간편 검수이며62개 전수 입력을 요구하지 않는다.
예측을 이미 사용한 이번3개 영상은037에서 독립 test로 승격하지 않는다.
사용자가 직접 청취 검수를 맡기로 했던 [상세 화면](http://127.0.0.1:8765/legacy/)은 보존한다.
036 검증 당시 검수 화면은 8765 포트, 로컬 MLflow는 5050 포트를 사용했다.

1. 검수자 이름을 입력하고 영상/챕터를 선택한다. `원본 열기`로 해당 시각부터 직접 재생한다.
2. 가창·토크·배경음악·불확실 구간을 나눈다. 시각은 영상 기준 절대 초다. `이 시각에서 나누기`와 구간 시작/끝을 사용한다.
3. 가창 곡은 전체400곡 목록에서 직접 선택한다. 확인한 곡이 카탈로그 밖이면 제목·아티스트를 기록한다.
   곡명을 모를 때는 `곡 미확정`, 구간 종류를 못 정하면 `구간 종류 불확실`로 남기고 이유를 적는다.
   이를 카탈로그 밖 NONE으로 바꾸지 않는다. 후속 평가에서 제외량·불확실 구간의 수락도 별도로 공개한다.
4. 구간별 청취 근거를 적고 챕터 검수 완료를 표시한다. 구간은 챕터 전체를 빈틈/겹침 없이 덮어야 한다.
   제목만 보고 완료 처리하거나 듣지 않은 구간을 정답으로 채우지 않는다.
5. 직접 청취/모델 예측 미열람 선언은 실제 검수 내용에 맞게 선택한다. 여러 번 나눠 작업해도 된다.
   자동 저장은 같은 브라우저·같은 origin·packet ID 안에서만 유지된다. 다른 브라우저에는 자동으로 옮겨지지 않는다.
6. `초안 JSON 저장`으로 수시로 내려받는다. 저장된 파일명은 `tracksync-review-e7d540472a-<시각>.json`이다.
   기존 초안을 불러와 계속할 수 있다. 저장 자체는 검수 완료·봉인이 아니다.
7. 전체 자료를 검수한 JSON의 경로를 전달한다. 에이전트가 검증/봉인 후 실제 SEG 기반 평가를 이어간다.

검수 자료는62챕터·400곡, packet SHA `e7d540472a85176959320d33b38ab2bc910c9fd0705ccd4837167d17a62cec35`다.
폴더는 `E:/TrackSync/experiments/review-036`이며 모델 점수·예측·SEG 후보·자동정답은 없다.
MNGY0OSDY0I는 calibration, iStEwGIhjDo/cEcuK4Wb7FI는 test 역할로 미리 고정했다.
기존 A/B/D와 영상 ID가 겹치지 않는다. 후보 선정상의 ‘토크 영상’도 실제 라벨로 자동 변환하지 않는다.
원본 metadata/카탈로그 SHA와 packet bytes를 연결한다. 실제 오디오 사본은 만들지 않는다.

화면을 다시 띄우는 명령(PowerShell):

```powershell
uv run python scripts/review_036.py --stage packet --output E:/TrackSync/experiments/review-036
# 상세 화면만 별도 확인할 때의 선택형 서버. 기존8765 서버와 충돌하지 않게8767을 쓴다.
& .venv/Scripts/python.exe -m http.server 8767 --bind 127.0.0.1 --directory E:/TrackSync/experiments/review-036
```

자료가 바뀌면 기존 packet을 덮어쓰지 않고 새 디렉터리를 요구한다. 브라우저도 packet SHA별로 초안을 분리한다.
봉인은 다음 명령으로 수행한다. source JSON은 명시적으로 선택한 파일만 읽고 `.env*`는 거절한다.

```powershell
& .venv-gpu/Scripts/python.exe scripts/review_036.py --stage seal --output E:/TrackSync/experiments/review-036 --review 'C:/Users/user/Downloads/tracksync-review-실제파일.json'
```

미검수/검수자 없음/예측 열람/시간 공백·겹침/중복·누락/없는 곡ID/자료 hash 불일치는 거절된다.
성공하면 `sealed/<review_digest>`에 원본 검수 bytes·packet·manifest를 해시별로 저장하고 MLflow에 등록한다.
실제 청취의 근거는 사람의 선언과 검수 기록이다. 프로그램이 청취 사실을 자동 증명한다고 주장하지 않는다.
실제 검수 입력이 없는 상태에서는 실제 라벨 등록·새 방송의 성능 평가를 실행하지 않았다.

UI 동작·봉인 검증은 **별도 합성2챕터/2곡**으로만 수행했다.
MLflow `TrackSync/tooling-validation`의 run `63e8379e2c9241c4be4962f8a38399f8`은 synthetic=true,
recognition_scored=false이며 입력 사본2개의 SHA/size 다운로드 대조를 통과했다. 실제 서비스 성능 run이 아니다.
실제 미검수 초안의 봉인 거절과 동일 검수의 재등록 방지도 확인했다.

후속 평가는 봉인 입력을 사용해 별도 스펙으로 진행한다. primary는 공식 CLEWS raw 제곱유클리드/차원수,
033 L2 cosine은 사전 선언한 진단 비교로 구별한다. 실제 PANNs 후보를 사용하고 후보 미검출·분할·오합침도 보고한다.
기존 development에서 설정을 정하고 calibration에서 threshold를 선택한 뒤 설정/라벨을 동결해 test를1회 평가한다.
새 test 결과를 본 뒤 조정하면 그 test는 개발셋으로 내려야 한다. 서비스 기준은 PRD에 미확정이므로
수치를 보장하지 않고 실제 결과를 근거로020의 모델/거리/자동채움 조건을 결정한다.
사용자는 세 단계의 진행을 요청했다. 데이터가 준비되면 그 승인에 따라 후속 작업을 이어가며 새 진행 의사를 다시 묻지 않는다.

036 도구 완료는 1단계의 실제 정답 검수 완료를 뜻하지 않는다. 검수 결과를 받기 전에는2단계 실제평가와3단계 서비스 연결을 완료로 표시하지 않는다.

## 도구 선택

| 도구 | 이 프로젝트에서의 역할 | 현재 적용 |
|---|---|---|
| Git | 스펙·코드·작은 카탈로그/라벨·검증 프로토콜 변경 이력 | 사용 |
| MLflow Tracking | run별 설정·지표·코드/입력 사본·환경·누락 근거·결과 탐색 | 3.18.0, 로컬 SQLite+파일 |
| SHA-256 snapshot | 사용한 파일 bytes를 해시별로 보존하고 다운로드 시 검증 | `pipeline/experiment_tracking.py` |
| DVC | 여러 버전의 대용량 벡터/가중치와 별도 저장소의 연결 | 필요해질 때 추가, 현재 미설치 |

MLflow의 `log_input()`은 데이터 계보/스키마를 연결한다. 파일의 실제 보존은 별도 `log_artifact()`로 수행한다.
현재 CSV는 작아 Git+run artifact 사본으로 충분하다. DVC는 큰 파일의 버전 관리·공유에 유용하지만
원본 방송/프리뷰를 영구 보관하는 수단으로 쓰지 않는다. 앱에는 MLflow·DVC 의존성을 추가하지 않는다.

공식 근거: [MLflow 데이터 추적](https://mlflow.org/docs/latest/dataset/),
[Tracking API](https://mlflow.org/docs/latest/tracking/tracking-api/),
[SQLite/SQL 저장소](https://mlflow.org/docs/latest/self-hosting/architecture/backend-store/),
[DVC 데이터 관리](https://doc.dvc.org/user-guide).

## 이 PC의 설정

- Windows 10, GTX 1080 8GB, Python3.12.10.
- `.venv-gpu`(E: junction)에 MLflow3.18.0을 설치했다. 기존69개 GPU 환경 패키지 버전은 constraints로 고정해 유지했다.
  torch/torchaudio2.7.1+cu126·CUDA·sm_61과 `uv pip check`를 확인했다. 기본 `.venv`와 앱 lock은 그대로다.
- E: `E:/TrackSync/experiments/mlflow/metadata.db`: run/parameter/metric/tag를 저장하는 SQLite.
- E: `E:/TrackSync/experiments/mlflow/artifacts`: MLflow run별 파일 사본.
- E: `E:/TrackSync/experiments/snapshots`: 해시별 입력 사본. `staging`은 처리 중 임시 파일, `receipts`는 run id·URI·검증 영수증.
- F: `F:/TrackSync/experiment-backups`: 별도 경로의 실험 백업. 모델 가중치 본체는 run마다 복제하지 않고 공식 출처·SHA를 기록한다.
- MLflow anonymous telemetry는 스크립트 import 전에 끄고 자동 계측은 켜지 않는다. 환경변수 값·.env·오디오는 수집하지 않는다.
  최초 설치 확인용 import에는 기본 telemetry 설정이 적용됐고, 이후 importer/server는 명시적으로 비활성화했다.
- Windows MLflow server의 job execution backend는 지원되지 않는다는 경고가 있었다. 이번 구성은 Tracking/UI/API용이며
  MLflow jobs를 사용하지 않는다. 추론은 기존 GPU Python 스크립트에서 수행한다.

기존 GPU 환경에서 설치 버전을 고정하는 예:

```powershell
$env:UV_CACHE_DIR = 'E:/TrackSync/sponge-033/uv-cache'
$env:TEMP = 'E:/TrackSync/sponge-033/temp'
$env:TMP = $env:TEMP
$env:PYTHONUTF8 = '1'
# 설치 전에 기존 패키지 목록을 constraints로 보존한다(환경변수 값은 기록하지 않음).
& .venv-gpu/Scripts/python.exe -c "import importlib.metadata; from pathlib import Path; Path('gpu-constraints.txt').write_text('\n'.join(sorted(p.metadata['Name']+'=='+p.version for p in importlib.metadata.distributions()))+'\n',encoding='utf-8')"
uv pip install --python .venv-gpu/Scripts/python.exe --constraint gpu-constraints.txt mlflow==3.18.0
uv pip check --python .venv-gpu/Scripts/python.exe
```

GPU 환경을 처음 구성하는 방법은 [033 인계 환경](../specs/033-embedding-bakeoff/HANDOFF.md)을 따른다.
위 constraints 파일은 로컬 설치 기록이다. 저장 위치를 정해 보관하고 앱 lock에 MLflow를 섞지 않는다.

## 과거033을 기록하는 명령

```powershell
& .venv-gpu/Scripts/python.exe scripts/track_034.py --import-033 --storage E:/TrackSync/experiments
```

새 run을 만들고 다음 자료를 저장한다.

1. 실제 catalog/answers/result/spec/contract·현재 남은 preview URL/cache state·감사 자료의 bytes와 SHA-256.
2. 기록된 source commit의 코드와 실제 collector 코드 사본, 모델/설정/가중치 hash, 당시 모델별 패키지와 오늘 collector 환경.
3. 동결 evaluation config·protocol digest, 쿼리별 stable row index/video id/label SHA/split와 원점수.
4. 순위·R7 지표와 실제 수락 정밀도/등록곡 정답수락률/NONE 거절률의 분리된 지표.
5. `run_kind=legacy_import`, `dataset_role=development`, `provenance_complete=false`와 누락 근거.

`source_revision=285339c`는 당시 결과/코드가 커밋된 참조다. 실행 당시 adapter hash의 증명은 아니다.
수집 시각은 오늘의 시각이며 과거 실행을 다시 한 것처럼 소급하지 않는다. 당시 API 응답·음원 hash·독립 청취 검수는
없으므로 누락으로 남긴다. 현재 spec 사본도 오늘의 snapshot으로 보존하며 과거 문서를 조용히 대체하지 않는다.
원본 `results.json`의 수치는 바꾸지 않는다. 같은 명령을 다시 실행하면 별도 run이 생긴다.

실행 확인 run: `531d304ef7144b03ac08387f82a937fa`. 입력 사본25개를 artifact에서 다시 내려받아 크기·SHA 일치를 확인했다.
`development.clews.actual_correct_accepted=45`, `actual_incorrect_accepted=1`이며 조건부 `r7_fill=1`과 별도다.
첫 설치 확인용 run `1298db20594d4904ba4c6a4602675686`도 보존한다. 둘 다 불완전한 historical development import다.
최종 코드의 clean collector run은 `9c2fc734745a4357ad535e4d39dfc5f1`이며25개 입력 사본을 같은 방법으로 검증했다.
모든 run은 legacy development이고 새 서비스 테스트 수치가 아니다.

## 로컬 UI

다음 명령은 과거 로컬 SQLite 보관본을 확인할 때만 쓴다. 5050 포트가 비어 있는지 확인하고 포그라운드에서 실행한다.

```powershell
$env:MLFLOW_DISABLE_TELEMETRY = 'true'
$env:MLFLOW_DISABLE_AGENT_HINT = '1'
$env:MLFLOW_SERVER_ENABLE_CUSTOM_SCORERS = 'true'
& .venv-gpu/Scripts/python.exe -m mlflow server `
  --backend-store-uri sqlite:///E:/TrackSync/experiments/mlflow/metadata.db `
  --default-artifact-root file:///E:/TrackSync/experiments/mlflow/artifacts `
  --no-serve-artifacts --host 127.0.0.1 --port 5050 --workers 1
```

브라우저에서 `http://127.0.0.1:5050`을 연다. `TrackSync/recognition-validation` 실험에서 run을 비교한다.
localhost로만 열고 외부 공개·클라우드 전송을 하지 않는다. 사용 후 Ctrl+C로 종료한다.
035의 코드 Judge 등록에는 서버의 custom scorer opt-in이 필요하다. CLI의 judge stage도 재구성 전에 같은 설정을 적용한다.
당시 Git Bash에서는 아래 명령으로 실행했다.

```bash
MLFLOW_DISABLE_TELEMETRY=true MLFLOW_DISABLE_AGENT_HINT=1 MLFLOW_SERVER_ENABLE_CUSTOM_SCORERS=true MSYS_NO_PATHCONV=1 .venv-gpu/Scripts/python.exe -m mlflow server --backend-store-uri sqlite:///E:/TrackSync/experiments/mlflow/metadata.db --default-artifact-root file:///E:/TrackSync/experiments/mlflow/artifacts --no-serve-artifacts --host 127.0.0.1 --port 5050 --workers 1
```

034 확인 시 health·UI HTTP·run 조회 API 모두200이었고 조회된 정답45/오답1도 일치했다.
HTTP 확인은 렌더링·시각적 UI 검수와 구분한다. 035에서는 실제 렌더링과 각 메뉴의 기록을 확인했다.

## 백업과 복구

이 절은 034, 035 로컬 실험용이다. Dev VM에서는 [앱과 MLflow 백업 절차](../deploy/README.md#백업과-복구)를 따른다.

새 평가·artifact 쓰기를 완료한 뒤 SQLite backup API로 일관된 DB 사본을 만들고,
같은 백업 묶음에 artifacts/snapshots/receipts/candidates/observability-035를 복사한다. DB만 복사하면 입력 사본은 복구되지 않는다.
035 백업은 쓰기 작업이 끝난 상태에서 조회용 서버를 유지한 채 수행했다. online backup 중에도 artifact writer는 실행하지 않는다.
가중치/원본 모델 코드가 있는 `E:/TrackSync/sponge-033/models`는 별도 관리한다(공식 출처·SHA는 run에 있음).

다음 Python 코드는 새 timestamp 디렉터리를 만들며 기존 백업을 덮어쓰지 않는다.

```python
from datetime import datetime
from pathlib import Path
import shutil
import sqlite3

source = Path("E:/TrackSync/experiments")
backup = Path("F:/TrackSync/experiment-backups") / datetime.now().strftime("%Y%m%d-%H%M%S")
backup.mkdir(parents=True, exist_ok=False)
with sqlite3.connect("file:" + (source / "mlflow/metadata.db").as_posix() + "?mode=ro", uri=True) as original:
    with sqlite3.connect(backup / "metadata.db") as copied:
        original.backup(copied)
for name in ("artifacts",):
    shutil.copytree(source / "mlflow" / name, backup / name)
for name in ("snapshots", "receipts", "candidates", "observability-035"):
    shutil.copytree(source / name, backup / name)
```

복구할 때는 빈 별도 디렉터리에서 DB integrity_check·run 개수·입력artifact SHA를 검사한 뒤 원래 E: 절대경로로 돌려놓는다.
artifact URI는 절대경로라 다른 루트로 옮길 때 DB만 연결하면 링크가 끊길 수 있다.
원본을 지우거나 덮어쓰면서 검증하지 않는다. 실제 다른 호스트/운영체제 복구는 아직 확인하지 않았다.
로컬 드라이브 백업 외에 장기적으로 NAS/버전 있는 object storage 등 별도 장애영역의 백업을 권장한다.
034 실행 확인 백업은 `F:/TrackSync/experiment-backups/20261117-210402`다.
SQLite integrity_check=ok·run2개와 artifact 사본50개 SHA 일치를 확인했다.
F:가 로컬 고정 NTFS 드라이브인 것은 확인했지만 E:와 물리적 장애영역이 다른지는 별도로 확증하지 않았다.
최종 확인 백업 `F:/TrackSync/experiment-backups/20261117-211558`에는4개run·검증한artifact 사본100개가 있다.
같은 폴더의 `repository.bundle`도 Git 전체 이력과HEAD19dff2a를 검증했다.

## 다음 서비스 평가의 사전 프로토콜

033의 A/B/D는 모두 개발 자료다. D를 인식 홀드아웃으로 다시 부르지 않는다.
034의 split 검사는 video id 겹침과 미검수 test 선언을 거절한다. 같은 곡의 다른 연주는 closed-set 검색에서 가능하지만
같은 녹음/재업로드 중복과는 구별하고 별도 확인한다.

추론 전에 다음을 고정하고 MLflow artifact로 남긴다.

1. **동결 입력**: catalog CSV/meta, 라벨 사본·검수 기록, 영상 public metadata와 출처/취득시각, API 응답 원문과 요청조건.
   다운로드·디코드 오디오의 SHA를 스트리밍으로 계산하고 처리가 끝나면 오디오는 삭제한다. 비밀 header/token은 수집하지 않는다.
2. **설정/모델**: checkpoint·코드·adapter hash, 패키지·GPU·precision, 거리/집계·창/간격·후보 추출 상수.
   protocol은 이 전체 설정 artifact SHA와 라벨 SHA, threshold를 정한 calibration run 참조를 포함한다.
3. **개발·보정·test 분리**: 모델·거리 선택은 개발셋, threshold는 calibration, 마지막1회 평가는 점수를 보지 않은 test에서 수행한다.
   test 결과를 보고 설정을 바꾸면 그 자료는 개발셋으로 내리고 새로운 test를 확보한다. 실험의 재시도·실패도 보존한다.
4. **실제 후보**: PANNs 운영 상수·병합 규칙으로 생성한 SEG 후보를 사용한다. 정답 챕터의 시작/끝으로 잘라 성공한 부분을 고르는 조건은 별도 진단이다.
   정답 구간과의 대응 규칙(IoU/시각 오차·다중대응 처리)은 점수 조회 전에 후속 스펙에서 정의하고 테스트한다.
5. **거리 대조**: 공식 CLEWS raw 제곱유클리드/차원수와033 L2 cosine을 별도 조건으로 돌리고 raw 벡터/norm을 보존한다.
   공식 추천 길이 조합과 동일 시간·청크 budget 대조를 구분한다. 새 거리에서 .636281을 그대로 쓰지 않는다.
6. **분모 공개**: 자동채움 precision·전체 정답 곡 recall·후보 recall·중복/오합침·누락·NONE/BGM/talk 오수락을 함께 공개한다.
   실제 소요시간에는 다운로드·모델 로드·SEG·embedding·검색을 나눠 기록하고 전체 시간도 낸다.
   곡·가수·영상, 길이·MR/live·변형별 n을 명시한다. 클래스별 작은 n의100%를 성능 보장으로 쓰지 않는다.

## 새 영상 후보와 검수

사용자 요청에 따라 점수 조회 없이 다음 public metadata를 수집했고 공개챕터 영상 선정 방식은2026-11-17에 승인받았다.
기준은 기존033 미사용, 기존 채널의2026-09-25 이후 음악 관련 제목·8시간 미만 두 영상과 최신 토크 영상 한 개다.
8시간 제한은 검수/처리 예산이며 성능에 따른 선별이 아니다. 같은 채널이라 가수 간 일반화까지 보장하지 않는다.

| 후보 | 제안 역할(확정 아님) | 길이 | 챕터 |
|---|---|---:|---:|
| [MNGY0OSDY0I](https://www.youtube.com/watch?v=MNGY0OSDY0I), 10/09 후열 노래방 | calibration 후보 |19545초|23|
| [iStEwGIhjDo](https://www.youtube.com/watch?v=iStEwGIhjDo), 10/03 엄슈타인 콘서트 | test 후보 |23697초|32|
| [cEcuK4Wb7FI](https://www.youtube.com/watch?v=cEcuK4Wb7FI), 11/15 소통 | test 음성 후보 |7769초|7|

[취득 manifest](experiments/candidates/manifest.json)와 개별JSON에 source URL·시간·원본/정규형SHA·선정 이유를 보존했다.
Git의 줄바꿈 변환과 무관하게 대조하도록 개별JSON은 sorted-key/compact UTF-8·끝 개행 없는 정규형이다.
원본 CLI 출력도 E: candidates에 남겨뒀다. 수집한 것은 선택한 public metadata이며 YouTube API 원문 전체와 같다는 뜻은 아니다.

[검수용 CSV](experiments/candidates/review-template.csv)는62개 챕터의 출처·시각·YouTube seek 링크를 제공한다.
`label`(singing/talk/bgm/uncertain), 실제 가창 경계·expected_song_id 또는 none, 검수자·시각·근거를 채운다.
chapter 제목을 곡 정답으로 자동 승인하지 않는다. 한 챕터 안의 토크/노래 전환도 별도 구간으로 나눠야 한다.
프로토콜용 최종 라벨에는 원본 row에서 파생된 stable id를 두고 검수 기록·snapshot SHA를 연결한다.

034 선정 당시 세 후보는 모두 unreviewed였고 음원 다운로드·인식 점수 조회 전이었다.
037에서는 사용자 요청에 따라 실제 분석과 예측 노출을 진행했으므로 현재는 세 영상 모두 assisted_review다.
독립 test로 재사용하지 않으며 당시 manifest/CSV는 이력으로 보존한다. 위의037 절이 현재 검수 절차다.
독립 정답과 실제 SEG 대응 성능 검증 전에는 서비스 정확도를 확정하지 않는다.
034·037 도구/자동 분석 완료를 서비스 검증 완료로 바꾸지 않는다.
