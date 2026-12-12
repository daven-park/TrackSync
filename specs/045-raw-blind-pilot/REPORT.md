# 045 봉인 판정과 raw 거리 파일럿 결과

사람이 봉인한 12창을 확인하고, 고정 405곡의 새 CLEWS raw 벡터를 GTX1080에서 추출했다.
보정 결과가 거리 겹침으로 실패했으며, 독립 test에는 known 양성이 없어 곡 식별 정확도를 추정할 수 없다.
서비스 자동 채움 승인 근거는 확보하지 못했다. 모델 학습이나 서비스 동작 변경은 하지 않았다.

## 사람 판정과 분모

12/12창에 buschanny의 직접 청취·예측 미열람 선언이 있다. 이는 사람의 선언을 기록한 것이며
에이전트가 오디오를 직접 듣거나 별도 검수자가 정답을 재검증했다는 뜻은 아니다.
원본 target·expected_song_id·제목·가수와 봉인 bytes를 바꾸지 않았다.

| 분류 | calibration 6창 | test 6창 |
|---|---:|---:|
| 고정 카탈로그에 엄격 일치한 known | 1 | 0 |
| 목록 밖 선언 + 엄격 제목/가수 미발견 | 4 | 2 |
| 명시적 비가창 | 0 | 3 |
| 미확정, 정확도 분모에서 제외 | 1 | 1 |
| 서로 다른 선언 곡명·가수 쌍 | 4 | 2 |

calibration의 Oasis 두 창은 같은 곡이다. 4개의 밖 선언 창을 독립된 4곡으로 세지 않는다.
Shawn Mendes의 There's Nothing Holdin' Me Back은 사람이 목록 밖으로 선택했지만 동결 목록의
it1440892573과 제목·가수가 유일하게 일치해 파생 known으로 연결했다. 검색 UI의 발견 여부와
고정 목록 포함 여부를 구분했다. 다른 언어·별칭·feat/version 제거로 정답을 맞추지 않았다.
test 밖 선언은 장기하/부럽지가 않어, Khalid/Talk (feat. Disclosure)이며 고정 목록에 엄격 일치가 없다.
unknown은 모든 별칭까지 완전히 조사한 음악 작품 부재가 아니라 위의 선언 기반 조건이다.

## 거리와 의사결정

정규화 전 float32 raw의 제곱유클리드/1024를 float64로 계산했다. 동일 raw를 L2 정규화한 cosine도
대조했다. 공식 torch nsqeuc 대조 최대 절대오차는 5.355039163212894e-7이었다.
raw norm은 reference 전체에서 36.4770~63.9806으로, 단위 벡터가 아니다.

| 보정 근거 | raw 거리(작을수록 가까움) |
|---|---:|
| known 1창의 정답이면서 1위 | 1.4824802881 |
| Oasis 밖 선언 첫 창의 가장 가까운 후보 | 1.6376213014 |
| Oasis 밖 선언 둘째 창의 가장 가까운 후보 | 1.4797969988 |
| 타이푼/사랑을 주세요 밖 선언 창 | 2.6664183654 |
| 싸이/연예인 밖 선언 창 | 2.6131667469 |

outside 최소 거리가 known 거리보다 작다. 사전에 정한 strict gap 규칙에 따라 threshold=null,
reject_all=true, reason=overlap으로 고정했다. test를 보고 임계값이나 곡 목록을 바꾸지 않았다.

| 측정 | raw pilot | 기존 cosine 임계값 0.6362808347 |
|---|---:|---:|
| calibration known 순위 1위 | 1/1 | 1/1 |
| calibration known 자동 수락 | 0/1 | 0/1 |
| calibration 밖 선언 오수락 | 0/4 | 0/4 |
| test known 순위/수락 정확도 | 계산 불가(n=0) | 계산 불가(n=0) |
| test 밖 선언 오수락 | 0/2 | 0/2 |
| test 비가창 오수락 | 0/3 | 0/3 |
| test 수락 결과의 precision | 계산 불가(수락 0) | 계산 불가(수락 0) |

순위 비교는 같은 벡터/곡/창을 사용한다. operating point는 raw의 이번 calibration 기준과
cosine의 과거 033 기준으로 다르므로 두 정책의 우열 비교로 쓰지 않는다.
양성 1/1의 1위를 일반적인 100% 성능으로 쓰거나 모두 거절한 정책의 음성 오수락 0을 정확도 100%로 쓰지 않는다.

## 동결·실행·재현

- 원본 봉인 SHA: `488c17040963b7456c0c675781013c6babea430363c2a181691f004b600dc426`.
- packet SHA: `7b28a0ec5b7b05386f0207e700dc4341cd338e74a6ad7e0db75c2cc248ee5cba`.
- protocol SHA: `70f0a82766b11df5777c021beb138e5dccf02cefd64eb8d85abf16d36c570028`.
- configuration lock SHA: `72708433a0f1424ae08ad081a99b549f063bb07940a1d3d8f79cebbed49142fd`.
- test result SHA: `0de261645fe9a09ca09d731c6fa450a8d2a4e539fcfd06839d97e11453c9ed90`.
- E:/TrackSync/experiments/review-045에 원본 사본·provider 응답·코드/모델 hash·raw/norm·전체405순위·제외 사유·시간·receipt를 보존한다.
- 405개 provider ID는 정답 열람 뒤 추가하지 않았고 모두 추출했다(KR393, US12); 810 reference창과 query12창이다.
- 실패 0, 부분 완료 후 SHA 검증 재개. 모델 checkpoint 2.37GB·config·공식 코드·전처리·GPU 환경을 고정했다.
- 20초 요청 창은 디코드 후 19.9930초였다. ffmpeg 성공 종료 및 유한 raw를 확인했지만 Opus header 경고를 로그에 보존했다.
  원본 오디오와 비트 단위로 정확히 같은 절단을 보장하지 않는다. 다운로드/디코드 오디오 SHA를 남기고 즉시 삭제했다.
- 실제 단계별 시간은 parts 메타데이터와 provenance/phase-timings.json에 있다. 초기 로드/JIT·전체 hash 확인과
  따뜻한 배치의 embedding 시간을 혼합해 서비스 지연 시간으로 표시하지 않는다. 전체 서비스/SEG 시간은 측정하지 않았다.
- test는 lock 이후에 열어 한 번 계산했다. 다시 실행하면 동일 결과를 재사용하고 scoring_reexecuted=false를 반환한다.
  이 test는 소비됐으므로 다음 조건을 개발·보정하는 데 사용할 수 있어도 새 독립 test로 재사용할 수 없다.

## 관측과 후속 작업

045의 새 MLflow run, calibration/test 각 6행의 선언 기반 Dataset, 12개 recorded_output trace와
서비스 준비 한계 trace/Issue를 만든다. 실제 추론은 별도 수행했고 MLflow 게시 trace의 길이는 추론 시간이 아니다.
044 준비 Dataset의 빈 expectations와 과거 준비 run은 그대로 유지한다. MLflow receipt가 run·Dataset·Issue ID를 제공한다.
E의 evidence와 MLflow SQLite 온라인 사본·artifact 및 로컬 Git bundle을 F에 SHA 검증 백업한다.

이12창을 다시 검수하거나 미확정2창을 반드시 확정할 필요는 없다. 미확정2창을 전부 known으로 만들어도
독립 양성 표본 부족을 해결하기 어렵고 원래 봉인을 고치면 비교 이력이 흐려진다.
서비스 검증을 계속하려면 모델 점수와 분리해 고정 목록에 포함될 가능성이 높은 새로운 가창 창을 먼저 수집하고,
사람이 실제 곡명/가수를 확인한 새 calibration/test가 필요하다. 공개 챕터는 선정 참고일 뿐 정답으로 승인하지 않는다.
이는 양성 검증을 위한 층화 수집이며 실제 서비스 곡 분포/전체 방송 정확도와 구분해야 한다.
필요 양성 수와 서비스 허용 오수락/자동 채움 비율은 제품 품질 기준으로 별도 확정한다.
현재 pilot 실패를 근거 없이 우회하거나, 원래 test 정답에 맞춰 카탈로그를 늘린 뒤 같은 test에서 성능 향상을 주장하지 않는다.
020/021 연결·연속 SEG 경계/재현율 검증·모델 학습은 이번 범위 밖이다.
