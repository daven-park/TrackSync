---
id: "033"
title: 곡 인식 임베딩 모델 비교 스파이크 (Discogs-VINet · CQTNet · CLEWS vs chroma@0)
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, NFR-04]
depends_on: ["019", "032"]
---

# 033 곡 인식 임베딩 모델 비교 스파이크

## 배경
020(곡 인식)은 임베딩 모델을 정해야 시작할 수 있다. 지금 카탈로그 인덱스는 12차원 chroma 평균(`features/chroma.py`,
`chroma@0`)이라 커버곡을 가르지 못한다(recognition.md "한계"). 032가 사람이 확인한 정답표
(`data/spike-017/answers.csv`, 53행: `song_id` 46 · `none` 6 · `skip` 1)를 만들었으므로 실제 데이터로 후보를 잴 수 있다.

사용자 결정(2026-11-17): 바로 구현하지 않고 **비교 스파이크로 먼저 고른다**. 후보는 **Discogs-VINet**(raraz15/Discogs-VINet,
MIT, 가중치가 저장소에 있음), **CQTNet**(MIT; Sony CLEWS Zenodo 레코드 15045900의 `cqtnet.zip` 1.6GB, 같은 MIT 레코드),
**CLEWS**(sony/clews, MIT; 같은 Zenodo 레코드의 `clews.zip` 8.7GB), 기준선은 `chroma@0`. CLEWS는 처음에 디스크(16GB M1) 때문에 뺐다가,
실행을 **GPU 컴퓨터(GTX 1080 Ti 11GB VRAM, 용량 넉넉)**로 옮기면서 다시 넣었다(사용자 결정 2026-11-17). CoverHunter(공식 저장소에 LICENSE 없음)·
MOVE(AGPL-3.0)는 라이선스로 뺐다(2026-11-16 LICENSE 파일·Zenodo 레코드 직접 확인). T1–T2는 맥에서 끝냈고 T3부터는 GPU 컴퓨터에서 한다
([HANDOFF.md](HANDOFF.md)). 추론 장치는 cuda(없으면 cpu).

EDA(2026-11-17)로 확인한 데이터 성격:
- 쿼리는 **사람이 부른 커버**(스트리머 라이브), 레퍼런스는 **원곡 iTunes 30초 프리뷰**. 챕터 길이 중앙값 279초 — 앞뒤 멘트가 섞인다.
- 영상 A·B(유람)는 노래방 MR 반주로 보이고(PANNs 악기 확률 ≈0), D(PJX 3인)는 챕터 제목에 🎸/🎹가 있으면 라이브 기타·피아노
  반주다(악기 확률 0.15~0.26). 3인이 번갈아 부르고 말소리가 많다. 난이도 B < A < D로 예상.
- 변형: `-1key`(키 변경) 1, English ver. 2, 휘파람·리믹스 1, 스타일 흉내(…st, …효과, 목 풀린 ver.) 3.
- 정답 표본이 작다(챕터 46, 고유 곡 40). top-1 95% 신뢰구간 폭이 ±14%p 안팎이라 그보다 작은 차이는 우열로 보지 않는다.

**카탈로그 전제 문제**: 032 재빌드 뒤 아티스트 확장(`origin = artist`)에 다른 가수의 커버가 9곡 들어왔다
(`Kawaikutegomen … [Cover]` 8곡, `敗北の少年 covered by nao.` 1곡). 아티스트당 3곡 상한이 트랙의 `artistId`(커버한 사람)마다 따로
세지기 때문이다. 커버곡 모델은 같은 곡의 커버를 원곡만큼 가깝게 놓도록 학습됐으므로, 이 곡들이 있으면 맞힌 답이 다른 `song_id`라
오답으로 채점된다. 그래서 비교 전에 확장 규칙을 고친다.

이 스펙은 **실험**이다. 산출물은 (1) 카탈로그 확장 규칙 수정과 재빌드, (2) 재사용할 채점 로직(테스트 포함), (3) 측정 수치와
결정이 적힌 `data/spike-033/results.json`과 DESIGN.md 3장이다. 모델을 `FeatureExtractor`/`Recognizer`로 끼우는 일은 020이 한다.

## 사용자 스토리
- 020을 구현할 개발자로서, 어느 임베딩 모델을 어떤 청크 설정과 자동 채움 임계값으로 쓸지와 그 근거 수치를 문서에서 바로 읽고 싶다.
- 021을 할 개발자로서, 같은 정답표와 같은 채점 코드로 모델을 바꿔 가며 다시 잴 수 있기를 원한다.

## 요구사항
- R1. **아티스트 확장은 그 아티스트 본인의 곡만.** `origin = artist` 후보는 확장 대상 아티스트의 iTunes `artistId`와 트랙의
  `artistId`가 같을 때만 넣는다. 다른 출처(stream·seed·chart)는 그대로다. (FR-15)
- R2. **재빌드.** `data/catalog-build/` 캐시로 카탈로그를 다시 만들고(400곡 유지), 정답표를 다시 만든다. 스트림 곡의 `song_id`는
  바뀌지 않아야 하고, 빠지고 들어온 곡을 spec.md "실행 결과"에 적는다. (FR-15)
- R3. **정답표 읽기.** `answers.csv`를 읽어 챕터마다 (영상, 시작, 끝, 챕터, 정답)으로 돌려준다. 정답은 `song_id`·`none`·`skip` 셋 중 하나다.
- R4. **청크 창.** 길이 `duration`인 오디오를 창 `window`·간격 `hop`으로 나눈 (시작, 끝) 목록을 만든다. 마지막 창은 끝에 맞추고,
  `duration < window`면 창 하나 `(0, duration)`이다.
- R5. **곡 점수.** 쿼리 청크 벡터들과 레퍼런스 청크 벡터들(곡 id가 붙음)에서, 곡마다 "쿼리 청크 × 그 곡 청크" 코사인의 최댓값을 곡
  점수로 내고 점수 내림차순으로 돌려준다.
- R6. **순위 지표.** 정답이 `song_id`인 쿼리들로 top-1·top-5·MRR을 낸다. `none`·`skip`은 넣지 않는다.
- R7. **거절 지표.** "1위가 정답인 쿼리의 1위 점수"(양성)와 "카탈로그에 정답이 없는 쿼리의 1위 점수"(음성)로 AUC를 내고, 정밀도가
  0.9 이상이 되는 가장 낮은 임계값과 그때의 채움 비율(양성 중 임계값 이상 비율)을 낸다. 음성은 `none` 쿼리와, 정답이 `song_id`인
  쿼리마다 **그 정답 곡을 뺀 인덱스로 다시 잰 1위 점수**(leave-one-out)다. 양성이나 음성이 비면 AUC·임계값은 `null`.
- R8. **실행.** 네 모델(`chroma@0`, Discogs-VINet, CQTNet, CLEWS) × 정답표 쿼리 전부를 같은 청크 설정으로 잰다. 레퍼런스는 카탈로그 400곡
  프리뷰다. 모델마다 R6·R7 수치, 영상별(A·B·D)·반주별(D의 🎸/🎹 챕터 = `live`, 그 밖 = `mr`)·변형별(`plain`/`modified`) 나눈 top-1,
  인덱스 빌드 시간, 쿼리 오디오 1분당 처리 시간, 장치(cpu/mps/cuda)·GPU 이름을 `data/spike-033/results.json`에 남긴다. (FR-15)
  청크 기본값은 창 20초·간격 10초. 모델 저장소가 권장하는 청크 길이가 있으면 그 모델만 그것을 쓰고 results에 적는다.
- R9. **결정 규칙(미리 정함).** 승자 = top-1이 가장 높은 후보 모델. 단 `chroma@0`보다 top-1이 **0.15 이상** 높아야 한다.
  두 후보의 top-1 차가 0.05 미만이면 쿼리 1분당 처리 시간이 짧은 쪽. 아무 후보도 조건을 넘지 못하면 "선택 없음"으로 기록하고
  020은 ML 보류로 남긴다. 재측정은 청크 설정 한 번 바꾸기(예: 창 30초)까지만 허용하고 시도마다 `runs`에 남긴다.
  R7의 임계값은 020의 시작값으로 기록할 뿐 선택 조건이 아니다.
- R10. **기록.** DESIGN.md 3장 "곡 인식 임베딩 모델"에 수치 표·선택·탈락 사유·한계(같은 쿼리로 청크를 고름, 표본 크기,
  노래방 MR 편향)를 적고, recognition.md·specs/README.md(033 Done, 020 다음 차례와 모델)를 갱신한다.
- R11. **원곡 오디오 미보관.** 프리뷰는 임베딩 직후 지운다(019 `build_catalog_index`와 같은 방식). 영상 오디오·체크포인트·청크
  벡터는 gitignore 아래(`data/spike-017/audio/`, `data/spike-033/`)에만 둔다. 커밋하는 것은 `results.json`뿐이다. (NFR-04)
- R12. **경계.** 채점 모듈은 numpy·pydantic·표준 라이브러리만 쓰고 `setlister.api`·`ingest`·`db`를 import하지 않는다. torch와 모델 코드는
  `scripts/spike_033.py`와 gitignore된 모델 디렉터리에서만 쓴다.

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 확장 대상 아티스트 id 1과 그 곡 목록에 `artistId` 1인 곡 2개·`artistId` 2인 커버 1개, When 아티스트 확장 후보를 고른다, Then `artistId` 1인 곡만 남는다 | R1 | unit |
| AC-2 | Given stream·seed·chart 후보의 `artistId`가 확장 아티스트와 다름, When `assemble_catalog`, Then 그 후보들은 그대로 들어간다 (기존 테스트 유지) | R1 | unit |
| AC-3 | Given 재빌드한 카탈로그, Then 400곡이고, 제목에 `[Cover]`·`covered by`가 있는 `artist` 곡이 없고, 032의 스트림 곡 41개 `song_id`가 모두 있으며, 다시 만든 `answers.csv`가 032와 같은 53행·같은 정답이다 | R2 | 문서 (spec-verify에서 확인) |
| AC-4 | Given `video_id,start,end,chapter,song_id` CSV(`song_id`·`none`·`skip` 행), When 정답표를 읽는다, Then 행마다 같은 값이 돌아오고 정답 종류가 셋으로 갈린다 | R3 | unit |
| AC-5 | Given `duration` 45·`window` 20·`hop` 10, When 청크 창, Then `(0,20) (10,30) (20,40) (25,45)`. `duration` 12면 `(0,12)` 하나 (parametrize) | R4 | unit |
| AC-6 | Given 쿼리 청크 2개와 곡 a 청크 2개·곡 b 청크 1개(코사인 값을 아는 단위 벡터), When 곡 점수, Then 곡마다 최댓값이고 점수 내림차순이다 | R5 | unit |
| AC-7 | Given 정답 순위가 1·3·없음(top-5 밖)인 세 쿼리와 `none` 쿼리 하나, When 순위 지표, Then top-1 = 1/3, top-5 = 2/3, MRR = (1 + 1/3 + 0)/3 이고 `none`은 세지 않는다 | R6 | unit |
| AC-8 | Given 양성 점수 [0.9, 0.8]과 음성 점수 [0.85, 0.3], When 거절 지표, Then AUC = 0.75, 정밀도 0.9 이상 최저 임계값 = 0.9, 채움 비율 = 0.5. 음성이 비면 AUC·임계값이 `null` | R7 | unit |
| AC-9 | Given 곡 점수와 정답 곡, When leave-one-out 1위 점수, Then 정답 곡을 뺀 나머지 중 최댓값이다 | R7 | unit |
| AC-10 | Given 채점 모듈 소스, Then `setlister.api`·`setlister.ingest`·`setlister.db`·`torch`를 import하지 않는다 | R12 | unit |
| AC-11 | Given 스파이크 실행 뒤, Then `data/spike-033/results.json`에 네 모델의 R6·R7 수치·영상별·반주별·변형별 top-1·빌드 시간·분당 처리 시간·장치·청크 설정과 `chosen`·`runs`가 있고, DESIGN.md 3장·recognition.md·specs/README.md가 그 결정으로 갱신돼 있으며, git에 오디오·벡터·체크포인트 파일이 없다 | R8, R9, R10, R11 | 문서 (spec-verify에서 확인) |

## 계약
[contract.md](contract.md). 도메인 계약: [docs/contracts/domains/recognition.md](../../docs/contracts/domains/recognition.md).

## 데이터 변경
없음 (DB 스키마 그대로). `data/catalog.csv`·`catalog.meta.json`·`data/spike-017/answers.csv`를 다시 만들고
`data/spike-033/results.json`을 더한다.

## 범위 밖
- 모델을 `FeatureExtractor`·`Recognizer`로 구현하고 파이프라인에 끼우기, 결과 화면 신뢰도 표시 — 020.
- 학습·파인튜닝, 홀드아웃 영상 평가, 임계값 확정 — 021.
- CoverHunter·MOVE 실행. Sony가 재학습한 `bytecover2x`·`coverhunterc`·`dvinetp` 체크포인트(같은 Zenodo 레코드).
- 카탈로그 밖 4곡(이런밤·이밤의 끝을 잡고·몸매·Aqua Man) 찾기, 장르 확장.

## 미결 사항
없음. 실행 중 판단(모델이 끝내 돌지 않음 등)은 아래 규칙으로 정한다.
- 후보 모델 하나가 가중치·코드 문제로 돌지 않으면 그 모델을 "실행 불가"로 사유와 함께 기록하고 나머지로 R9를 적용한다.
- 모델 코드에 필요한 패키지가 `ml` 그룹에 없으면 pyproject·uv.lock을 바꾸지 않는다. GPU 컴퓨터의 별도 venv(`.venv-gpu`, HANDOFF.md)에만 설치하고 results의 `extraPackages`에 적는다.
- CLEWS가 VRAM(11GB)에 안 들어가면 배치·청크 수를 줄여 다시 하고, 그래도 안 되면 CPU로 돈다. CPU로 쿼리 1분당 60초를 넘기면 "실행 불가(속도)"로 기록한다.

## 실행 결과

### T2 카탈로그 재빌드 (2026-11-17, 맥, `data/catalog-build/` 캐시 사용)
- 400곡 유지. 출처별 stream 41 · seed 30 · chart 97 · artist 232 (032와 같은 수). `notFound` 4곡 그대로.
- **119곡 교체(모두 `artist`, 034 독립 감사에서 기존120을 정정)**. `c3d2e7c..92c68eb` CSV의 제거/추가는119/119이며 공통ID 행 변경은 없다.
  빠진 목록은 `Kawaikutegomen` 관련8트랙과 `敗北の少年 covered by nao.`1트랙, 그 밖110트랙이다.
  나머지에는 다른 artistId의 공동명의·피처링 트랙이 있다(예: `Baauer - Temple (feat. M.I.A. & G-DRAGON)`, `헤이즈 - 만추 (feat. 크러쉬)`).
  Kawaikutegomen8개 전부의 제목에 `[Cover]`가 있는 것은 아니며 artistId 동일성은 작품·녹음의 원곡 여부를 엄밀히 판정하지 않는다.
  들어온 곡은 차트 아티스트 본인의 곡(TWICE·세븐틴·BIGBANG·레드벨벳·아이브 등)이다. R1의 "본인 곡만" 규칙이 의도한 결과다.
- 같은 아티스트 오답 후보는 줄었다(예: Crush·PENOMECO 피처링 곡이 빠짐). 본인 곡은 남는다.
- 남은 주의점: `Epikase Orchestra`의 K-pop 기악 편곡 3곡이 들어왔다(본인 트랙이라 규칙에 안 걸림). 기악이라 가창 커버와 헷갈릴 가능성은 낮지만
  채점 결과에서 이 곡들이 상위에 자주 오면 results에 적는다.
- `data/spike-017/answers.csv`는 바뀌지 않았다(`git diff` 비어 있음): 53행, `song_id` 46 · `none` 6 · `skip` 1.

### T7 Windows 실행 준비와 캐시 스모크 (2026-11-17)
- 실제 환경: Windows 10, GTX 1080 8GB, 드라이버 582.28. 기본 검증 venv와 GPU venv·대용량 캐시는 E:에 분리했다.
- GPU venv는 torch·torchaudio 2.7.1+cu126. `sm_61`, CUDA 행렬곱·합성곱(CPU 결과 대조), STFT·NumPy 텐서 왕복을 확인했다.
- chroma 기준선 프리뷰 5곡 → `refs.npz` (10, 12), 영상 A 첫 챕터 → `queries.npz` (19, 12).
  각 벡터의 L2 norm 1, id/index 길이 일치와 작업 디렉터리에 프리뷰·챕터 WAV가 남지 않음을 확인했다.
- 곡·챕터별 캐시와 카탈로그·정답표 해시로 재개한다. `--phase`·`--limit`·`--video`로 실행을 나눈다.
  모델 사이에 재사용할 영상 오디오는 E:에만 두고 실험 종료 시 `--cleanup-audio`로 삭제한다.
- Windows 선행 검증 정렬 뒤 기본 pytest 523 passed, 5 deselected·라인/브랜치 100%, Vitest 227 passed·네 지표 100%,
  프로덕션 빌드와 Playwright 28 passed. 이는 환경·T7 확인이며 아래 최종 spec-verify는 T11 뒤에 수행한다.

### T8 VINet·CQTNet 스모크 (2026-11-17, GTX 1080)
- Discogs-VINet 공식 ISMIR2024 코드(`3029d61c6f8e6ef9991acd2f0e4743e748134d9a`)와 포함된 가중치를 사용했다.
  프리뷰 1곡에서 CUDA로 (1, 512) 벡터를 생성했다. Essentia는 오디오 I/O만 ffmpeg·soundfile로 대체하고 CQT 전처리는 그대로 따랐다.
- Sony 코드(`517de18676e08799b51c6597a0f2af61f7a70799`), Zenodo `cqtnet.zip`의 DVI best 가중치·YAML을 사용했다.
  필요한 ZIP 멤버만 나눠 받고 크기·CRC를 확인했다. CUDA에서 (1, 300) 벡터를 생성했다.
- 두 벡터 모두 L2 norm 1이고 임시 프리뷰·WAV는 남지 않았다. 체크포인트 SHA-256·코드 커밋·추가 패키지는 캐시에 기록한다.
- 기본 창은 공식 문맥을 따라 VINet 약 185.76초·CQTNet 150초, hop 10초다. 결과의 모델별 chunk에 실제 길이와 패딩을 명시한다.
  수동 `--window`는 이 기본값을 덮어쓴다. 전체 측정·모델 선택은 아직 T10 전이다.

### T9 CLEWS 스모크 (2026-11-17, GTX 1080)
- Zenodo `clews.zip`의 DVI best 가중치(2,372,927,734바이트)·공식 YAML·LICENSE를 준비했다.
  필요한 멤버만 재개 가능한 범위 요청으로 받고, 압축 해제 크기와 ZIP CRC를 확인했다.
- 공식 OmegaConf 로더로 과학 표기 숫자(`1e-6`)를 읽고 가중치를 엄격하게 로드했다.
  CUDA·FP32·창 하나씩 추론으로 프리뷰 1곡에서 (2, 1024) 벡터를 생성했다. L2 norm은 1과 0.99999994였다.
- PyTorch CUDA 최대 할당 1,023,947,264바이트(976.5MiB), 최대 예약 1,216,348,160바이트(1,160MiB).
  드라이버·CUDA 컨텍스트 메모리는 이 카운터에 포함되지 않는다. 8GB 카드에서 스모크가 통과해 CPU 전환은 하지 않았다.
- 설정 로더 수정 뒤 CQTNet도 실제 프리뷰로 재검증했다. 기본 pytest 523 passed, 5 deselected·라인/브랜치 100%.

### T10 전체 비교와 결정 (2026-11-17, GTX 1080 8GB)

- 네 모델 모두 레퍼런스 400곡(누락 0)과 평가 챕터 52개(SONG 46·NONE 6)를 완료했다. SKIP 1개는 제외했다.
- `w20h10` 한 번만 실행했다. 결과를 보고 청크를 재조정하지 않았다. VINet·CQTNet의 창은 R8에 따라 공식 설정을 사용했다.
- 모든 신경망은 CUDA·FP32·창 하나씩 실행했다. 모델 코드·체크포인트·설정 해시, 패키지 버전과 영상별·반주별·변형별 결과는
  `data/spike-033/results.json`에 기록했다. `decisionReady: true`다.

| 모델 | top-1 | top-5 | MRR | AUC | 임계값 | 채움 비율 | 쿼리 초/분 | 인덱스 초 | 장치 | 창/간격(초) |
|---|---|---|---|---|---|---|---|---|---|---|
| chroma@0 | 0.1522 (7/46) | 0.2609 (12/46) | 0.2080 | 0.9780 | 0.999470353 | 0.2857 | 1.366 | 312.61 | cpu | 20.00/10 |
| discogs-vinet | 0.3913 (18/46) | 0.5435 (25/46) | 0.4948 | 0.7436 | 0.681155801 | 0.0556 | 0.847 | 110.22 | cuda | 185.76/10 |
| cqtnet | 0.6957 (32/46) | 0.8913 (41/46) | 0.7732 | 0.8912 | 0.407185256 | 0.7500 | 0.402 | 123.54 | cuda | 150.00/10 |
| clews | 0.9783 (45/46) | 1.0000 (46/46) | 0.9891 | 0.9974 | 0.636280835 | 1.0000 | 0.469 | 111.16 | cuda | 20.00/10 |

- **선택: CLEWS DVI best, 창 20초·간격 10초**. R9 기준선 대비 +0.8261로 +0.15 조건을 넘고,
  다음 후보 CQTNet과도 0.2826 차이여서 속도 동률 규칙을 적용하지 않았다.
  020의 임계값 시작값은 **0.6362808346748352**다. R7 채움 비율 1.0은 올바른 1위 양성 45개 중 45개이며 전체 SONG 재현율과 다르다.
- CLEWS의 유일한 오답은 A의 `Daniel Caesar - Best Part | 휘파람 + 지흔브 리믹스`(정답 2위)다.
  A 18/19·B 6/6·D 21/21, MR 38/39·live 7/7, plain 40/40·modified 5/6이었다.
- Epikase Orchestra 기악 편곡 3곡은 네 모델 모두 1위로 나온 적이 없다. 카탈로그·정답표·pyproject·uv.lock은 인계 시점 이후 변경하지 않았다.
- 프리뷰와 챕터 WAV는 매 항목 뒤 삭제했고, 세 영상 원본 오디오도 전체 측정 뒤 삭제했다(info.json만 유지).
  벡터·모델은 E:의 gitignore 경로에만 있다. CUDA 최대 할당/예약은 CLEWS 976.5/1160MiB다(컨텍스트 메모리 제외).
- 같은 46개 SONG(고유 40곡)으로 모델·임계값을 정한 개발 평가다. MR 39개에 편향되어 있고 live는 7개뿐이다.
  D도 이번 모델 선택에 포함했으므로 인식 홀드아웃이 아니다. 독립 평가와 임계값 확정은 021에서 한다.

### 034 독립 감사 보완(기존 결과 수치는 유지)

- 현재 캐시로45/46과 모든52질의 순위·점수를 재현했다. 사후 정답표 수정이나 정답id로 벡터를 만드는 경로는 찾지 못했다.
- 실제52질의에 기존 threshold를 적용하면 정답45·오답1 수락, NONE6 거절이다. fill1.0은 이미1위를 맞힌45개 중45개다.
- 공식 CLEWS는 raw 제곱유클리드/차원수를 쓰지만033은 정규화 cosine으로 검색했다. 계약에는 맞으나 공식 성능 재현은 아니다.
  raw norm이 캐시에 없어 공식 거리 대조에는 새 임베딩이 필요하며 그때 기존 cosine threshold는 재사용하지 않는다.
- 평가 챕터는 중앙281.5초다. CLEWS 첫20초만24/46·중간20초25/46·마지막20초5/46으로 전체챕터 max와 차이가 난다.
  단일 창에는 토크가 섞여 있고 새 독립 검증이 아니므로 짧은 가창 구간 정확도라는 주장도 하지 않는다.
- 과거 API 응답과 음원 hash·독립 청취 검수 기록은 없어 전체 데이터 생성 과정을 완전 재현하지 못했다.
  정답CSV는 최초커밋과 Git blob이 동일하고 챕터/타임스탬프는 보존info와 일치하지만 검수된 절대표준 정답이라고 단정하지 않는다.
- [034 감사 원문](../034-experiment-provenance/audit/overview.md)에 세 에이전트의 근거와 후속 검증 프로토콜을 보존했다.

## 검증 기록

2026-11-17, Windows 10·GTX 1080 8GB. 구현 검증 범위 `a077797..f4a8e17` (첫 구현 T1의 부모부터).
이번 Windows 흐름은 `b9be16b..f4a8e17`다. T1–T11과 Windows 선행 태스크가 모두 체크·커밋됐고, 검증 시작 시 작업 트리가 깨끗했다.

고정 순서: backend ruff check → format check(245 files) → mypy(55 source files) → unit → integration → coverage → e2e,
frontend lint → typecheck → Vitest → build → Playwright. 전 단계 exit 0.

```text
============== 353 passed, 175 deselected, 8 warnings in 13.32s ===============
=============== 170 passed, 358 deselected, 2 warnings in 9.62s ===============
========== 4 passed, 1 skipped, 523 deselected, 2 warnings in 9.68s ===========
```

백엔드 커버리지 원문:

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

프론트엔드 Vitest 원문:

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

Playwright 원문 통과 수:

```text
  28 passed (1.6m)
```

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


계약 대조: `recognition_eval`의 타입·동점 song_id 정렬·누락 rank·양성/음성·경계값이 contract.md와 일치한다.
채점 모듈은 numpy·pydantic·표준 라이브러리만 의존한다. 새 코드에 `Any`·맨 컬렉션·type ignore·도메인→API 의존·단일 구현용 추상화가 없다.
API·DB 스키마·제품 화면 변경은 없다. 모델별 공식 창 예외, FP32·짧은 입력 패딩, 타이밍 범위, 실패/진행 중 결과와 선택 보류를 계약에 명시했다.
pyproject.toml·uv.lock·카탈로그·정답표는 인계 이후 불변이다.

기본 DB를 읽기 전용으로 확인한 결과 sources=[]였고, 3000·8000·8099가 비어 있을 때 E2E를 시작했다.
백엔드는 `data/e2e.db`·`data/e2e-sources`·stub 설정으로 실행했다. 자체 서버는 테스트 종료 후 정리됐다.
기존 PANNs 실모델 E2E 1개는 체크포인트 미설치로 SKIP이며 그 모델의 실추론은 이번 PC에서 확인하지 못했다.
033의 VINet·CQTNet·CLEWS는 실제 CUDA 전체 평가를 완료했다.

033은 UI 변경 스펙이 아니어서 별도의 수동 라이트·다크 화면 스크린샷을 만들지 않았다.
기존 화면 회귀는 Playwright 28개(375px·1280px 썸네일, 클립보드·편집·로그인·진행·내역 등)로 확인했다.
모델 일반화·독립 홀드아웃·운영 임계값·학습 데이터 중복은 021에서 확인할 일이며 이번 완료 범위에 포함하지 않는다.
