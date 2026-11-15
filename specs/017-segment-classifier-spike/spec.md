---
id: "017"
title: 노래/토크 구간 분류기 선택 스파이크 (PANNs vs librosa 휴리스틱)
status: Done
milestone: M3
domains: [SEG]
prd: [FR-14, NFR-07]
depends_on: ["015"]
---

# 017 노래/토크 구간 분류기 선택 스파이크

## 배경
015가 구간 분류 파이프라인(저장·병합·후보 생성)을 만들었지만 분류기 자리는 스텁이다 — `ingest`의
`ChunkProcessor`로 끼우는 `SegmentClassifier = Callable[[str], list[SegmentSpan]]`
([segmentation.md](../../docs/contracts/domains/segmentation.md) 포트)에 실제 모델이 없어서, 노래 구간 자동 탐지(FR-14)가
아직 동작하지 않는다. DESIGN.md 3장 "구간 분류기 선택"은 휴리스틱(librosa) · inaSpeechSegmenter · PANNs/YAMNet을 실제
라이브 클립으로 비교해 결정을 기록하기로 했고, 이 스펙이 그 스파이크다.

사용자 결정(2026-11-14): PANNs CNN14를 1순위로, librosa 휴리스틱을 기준선으로 실제 비교한다. inaSpeechSegmenter와
YAMNet은 돌리지 않고 탈락 사유만 기록한다 — 전자는 speech/music/noise 세 라벨뿐이라 `singing`·`bgm`을 가르지 못하고,
둘 다 TensorFlow 의존이라 PyTorch 하나로 017~021을 맞추는 방침과 어긋난다. 정답 라벨은 Claude가 만든다(아래 약한 라벨).
추론 환경은 Mac CPU/MPS.

이 스펙은 **실험**이다. 산출물은 (1) 재사용 가능한 평가·변환 로직(테스트 포함), (2) 평가셋(라벨 CSV), (3) 측정 수치와
결정이 적힌 DESIGN.md 3장이다. 분류기를 파이프라인에 끼우는 일은 018이 한다.

## 사용자 스토리
- 018을 구현할 개발자로서, 어느 분류기를 어떤 임계값으로 쓸지와 그 근거 수치를 문서에서 바로 읽고 싶다.
- 021을 할 개발자로서, 같은 평가셋과 같은 지표 코드로 모델을 바꿔 가며 다시 잴 수 있기를 원한다.

## 요구사항
- R1. **평가셋.** 아래 세 영상의 업로더 챕터와 원곡 길이에서 만든 약한 라벨(`singing` / `talk` / `bgm` / 불확실)을
  `data/spike-017/labels/<videoId>.csv`로 두고, 출처와 규칙을 `data/spike-017/manifest.json`에 남긴다. 오디오는 커밋하지
  않는다(`data/spike-017/audio/`는 gitignore). (FR-14)
- R2. **약한 라벨 생성 규칙은 코드다.** 챕터 목록 + 라벨 규칙 + 원곡 길이 → 라벨 구간. 곡 챕터는 챕터 시작부터 원곡 길이만큼이
  `singing`, 양 끝 15초는 불확실, 원곡 길이를 모르면 챕터 끝 60초가 불확실. 키워드 규칙으로 `talk`·`bgm`·불확실을 정하고,
  어느 규칙에도 안 걸리면 불확실. 불확실 구간은 채점에서 뺀다. (FR-14)
- R3. **기준선 휴리스틱 분류기** (`heuristic@0`): librosa 특징(스펙트럼 평탄도, 조화 성분 비율)으로 1초 프레임마다 `singing`
  또는 `talk`를 내고, 프레임 라벨을 구간으로 묶어 `SegmentSpan` 목록으로 돌려준다. `humming`·`bgm`은 내지 않는다. (FR-14)
- R4. **PANNs 어댑터.** AudioSet 527 클래스의 프레임별 확률 → 우리 4라벨 규칙(`singing` > `humming` > `bgm` > `talk` 순으로
  판정, 임계값은 인자)과 신뢰도. 이 변환과 프레임→구간 변환은 `src/`에 두고 테스트한다. 모델 로드·추론(torch,
  `panns-inference`)은 스파이크 스크립트에만 둔다 — `ml` 그룹에 torch를 넣지 않는다(CI의 Linux 빌드가 CUDA 휠을 끌어와
  수 GB가 된다. 018에서 CPU 인덱스를 고정해 해결). (FR-14)
- R5. **지표.** 1초 프레임 혼동 행렬(정답 3라벨 × 예측 4라벨), `singing` 정밀도·재현율, **후보 재현율**(라벨된 곡 핵심 구간 중
  015의 `candidate_spans(merge_segments(...))`가 낸 후보와 50% 이상 겹치는 비율), **토크 시간당 거짓 후보 수**(후보 중 길이의
  50% 이상이 `talk` 프레임인 것), 600초 청크당 처리 시간. (FR-14, NFR-07)
- R6. **결정 기록.** 두 분류기의 R5 수치, 선택한 분류기와 임계값, 탈락 후보의 사유, 라벨의 한계를 DESIGN.md 3장
  "구간 분류기 선택"에 적고, segmentation.md ML 경계 표와 specs/README.md ML 보류 표를 갱신한다. 결과 수치 파일
  `data/spike-017/results.json`도 커밋한다. (FR-14)
- R7. **결정 규칙.** 토크 시간당 거짓 후보가 1.0 이하인 분류기 중 후보 재현율이 높은 쪽을 고른다. 둘 다 조건을 못 넘으면
  임계값을 조정해 다시 재고, 그래도 안 되면 멈추고 보고한다. 같으면 처리 시간이 짧은 쪽. (FR-14)
  (2026-11-15 보완) 후보 재현율이 0인 설정은 선택으로 치지 않는다. 어느 설정도 못 넘으면 가장 가까운 분류기를 조건부로 고르고,
  조건(임계값·병합 간격·후보 규칙)은 018 요구로 넘긴다. 캐시된 확률로 하는 오프라인 재채점은 R7 run이 아니라 보충 자료다.

### 평가셋

| id | 영상 | 길이 | 쓰는 이유 | 라벨 출처 |
|---|---|---|---|---|
| A | `0LG-tokJBaI` [26.05.22] 게릴라 노래 방송 \| 유람 다시보기 | 2:05:32 | 곡별 챕터 28개(`아티스트 - 곡명`). 노래방 형식의 기본 사례 | 챕터 + 원곡 길이 |
| B | `Yq579UGqkAU` [26.09.25] Drowning 커버곡 공개 + 유람콘 노래방 \| 유람 다시보기 | 2:02:59 | 곡 사이 "중간 멘트" 챕터(순수 `talk`), 긴 저챗 블록, 스튜디오 녹음 재생("COVER 최초 공개" = `bgm`) | 챕터 + 원곡 길이 |
| C | `ck7vtNHI8mw` 《2025.07.27》 새벽 저챗, 숨래방 \| 숨끼 다시보기 | 1:44:44 | 다른 스트리머·마이크. "저챗" 챕터 세 개(합 약 73분)는 순수 `talk` → 거짓 후보 측정. "숨래방" 챕터는 곡 타임스탬프가 없어 불확실 | 챕터 |

원곡 길이는 iTunes Search API(1순위, `country=KR`)와 MusicBrainz(2순위)에서 가져와 manifest에 기록한다. 찾지 못한 곡은
R2의 "원곡 길이 모름" 규칙을 쓴다.

**라벨의 한계** (DESIGN.md에도 적는다): 챕터 시작이 실제 가창 시작과 수 초 다를 수 있고, 다시 부른 곡(A의 `Popcorn / -1key`)은
챕터 길이가 원곡보다 길다. 그래서 경계 15초를 빼고 채점하며, 경계 F1 같은 정밀 경계 지표는 쓰지 않는다. `humming`은 라벨이
없어 측정하지 않는다(예측에 나오면 혼동 행렬 열에만 보인다).

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 1초 간격 프레임 라벨 `[singing, singing, talk, talk, talk, singing]`과 모델 이름, When `spans_from_frame_labels`, Then `[0,2) singing`, `[2,5) talk`, `[5,6) singing` 세 구간이고 모두 그 모델 이름이다. 신뢰도 목록을 주면 구간 신뢰도는 그 구간 프레임의 평균, 안 주면 None | R3, R4 | unit |
| AC-2 | Given 빈 프레임 라벨, Then 빈 목록. Given 길이가 다른 라벨·신뢰도 목록, Then `ValueError` | R3, R4 | unit |
| AC-3 | Given AudioSet 클래스 이름 목록과 프레임별 확률 행렬, When `labels_from_audioset`(임계값 기본값), Then 가창 점수가 임계값 이상이고 말소리 점수 이상인 프레임은 `singing`, 아니고 허밍이 임계값 이상이면 `humming`, 아니고 음악이 임계값 이상이고 말소리가 임계값 미만이면 `bgm`, 나머지는 `talk`. 신뢰도는 이긴 라벨의 점수(`talk`는 말소리 점수) (parametrize, 분기마다 한 행) | R4 | unit |
| AC-4 | Given 필요한 클래스 이름(예: `Singing`)이 빠진 클래스 목록, When `labels_from_audioset`, Then `ValueError`에 빠진 이름이 들어 있다 | R4 | unit |
| AC-5 | Given 22050Hz 합성 오디오(앞 3초 220Hz 배음 톤 + 비브라토, 뒤 3초 백색 잡음), When `heuristic_frame_labels`, Then 앞 프레임은 모두 `singing`, 뒤 프레임은 모두 `talk` | R3 | unit |
| AC-6 | Given 그 합성 오디오를 tmp wav로 저장, When `heuristic_classifier(path)`, Then 구간이 0초부터 끝까지 빈틈없이 이어지고, 모델은 `heuristic@0`, 라벨은 `singing`·`talk`뿐 | R3 | unit |
| AC-7 | Given 챕터 `[0,300) "방송 시작"`, `[300,600) "이무진 - 에피소드"`, `[600,900) "중간 멘트"`, `[900,1100) "X - Y"`와 원곡 길이 `{에피소드: 205}`, 규칙(곡 패턴 `아티스트 - 곡명`, `중간 멘트`→talk, `방송 시작`→불확실), When `weak_labels`, Then `[315,490) singing`(300+15 ~ 300+205−15), `[600,900) talk`, 원곡 길이를 모르는 `X - Y`는 `[915,1040) singing`(끝 60초 불확실), 나머지는 불확실(결과에 없음) | R2 | unit |
| AC-8 | Given 곡 챕터 길이가 원곡 길이+15초보다 짧음(바로 다음 곡), Then singing 끝은 챕터 끝−15초 | R2 | unit |
| AC-9 | Given 라벨 구간 목록, When CSV로 쓰고 다시 읽으면, Then 같은 목록 (`start,end,label` 헤더, 소수 셋째 자리) | R1 | unit |
| AC-10 | Given 정답 `[0,100) singing`, `[100,200) talk`와 예측 구간 `[0,90) singing`, `[90,200) talk`, When `frame_metrics`, Then 혼동 행렬 singing→singing 90, singing→talk 10, talk→talk 100, 정밀도 1.0, 재현율 0.9. 예측이 없는 프레임은 `talk`로 친다. 불확실 프레임(정답에 없음)은 세지 않는다 | R5 | unit |
| AC-11 | Given 정답 곡 핵심 구간 두 개(`[0,200)`, `[300,500)`)와 `talk [500,4100)`, 예측 구간에서 후보가 `[10,190)`(첫 곡과 90% 겹침)와 `[1000,1040)`(talk 안) 두 개, When `candidate_metrics`, Then 후보 재현율 0.5, 거짓 후보 1개, 토크 시간 1.0h → 시간당 1.0 | R5 | unit |
| AC-12 | Given `src/setlister/ingest`·`api`·`db`, Then `setlister.segmentation.audioset`·`heuristic`·`setlister.pipeline` import가 없다 (API 서버와 수집은 ML 라이브러리 없이 import된다 — 022 AC-4 가드가 numpy·librosa를 이미 막고, 이 AC는 새 모듈을 명시한다) | R4 | unit |
| AC-13 | Given 세 영상의 오디오를 받아 스파이크 스크립트를 돌린 뒤, Then `data/spike-017/results.json`에 두 분류기 × 세 영상의 R5 수치와 처리 시간이 있고, DESIGN.md 3장에 그 표·선택·임계값·탈락 사유·라벨 한계가 적혀 있으며, segmentation.md ML 경계 표와 specs/README.md가 017 완료·018 모델 확정으로 갱신돼 있다 | R6, R7 | 문서 (spec-verify에서 확인) |

## 계약
[contract.md](contract.md). 도메인 계약: [segmentation.md](../../docs/contracts/domains/segmentation.md).

## 데이터 변경
없음(DB 스키마 변경 없음). 저장소에 `data/spike-017/{manifest.json, labels/*.csv, results.json}`이 추가된다.

## 범위 밖
- 분류기를 `ChunkProcessor`로 끼우고 스텁을 교체하는 것, 상수(`MERGE_GAP_SECONDS`·`MIN_CANDIDATE_SECONDS`) 재조정 — 018.
- inaSpeechSegmenter·YAMNet 실행 비교, 보컬 분리(Demucs) — 사유만 기록.
- `singing`과 `bgm`의 정밀 분리(원곡 음원 그대로 재생 감지) — 020에서 정확 일치 핑거프린트로.
- 사람이 들은 정답 라벨, 경계 정밀도 지표 — 021의 실데이터 평가셋.
- `torch`를 pyproject 의존성에 넣는 것 — 018.

## 미결 사항
없음.

## 검증 기록

- 날짜: 2026-11-15. 커밋 범위: `81ece79..HEAD` (구현 T1~T13은 `916e26f..` 이후).
- 백엔드: ruff·format·mypy 통과. 유닛 218 passed, 통합 161 passed, 전체 `379 passed, 4 deselected`, TOTAL 1392 stmts / 202 branches, 커버리지 100.00% (`Required test coverage of 100% reached`). 백엔드 e2e `4 passed`.
- 프론트엔드(무변경): lint·typecheck 통과, Vitest `31 files, 210 passed`, 구문·분기·함수·라인 100%, `next build` 성공, Playwright `25 passed`.
- 화면 없는 스펙이라 화면 확인 없음.

| AC | 테스트 | 결과 |
|---|---|---|
| AC-1, AC-2 | tests/test_segment_frames.py (2개) | 통과 |
| AC-3, AC-4 | tests/test_segment_audioset.py (12개) | 통과 |
| AC-5 | tests/test_segment_heuristic.py::test_heuristic_frame_labels_separates_a_tone_from_noise | 통과 |
| AC-6 | tests/test_segment_heuristic.py::test_heuristic_classifier_covers_the_whole_file_with_singing_and_talk | 통과 |
| AC-7 | tests/test_segment_eval_labels.py::test_weak_labels_core_keywords_and_unknown_durations, tests/test_spike_manifest.py (A·B·C) | 통과 |
| AC-8 | tests/test_segment_eval_labels.py::test_weak_labels_cut_the_core_at_the_chapter_end_for_a_short_chapter | 통과 |
| AC-9 | tests/test_segment_eval_labels.py::test_labels_csv_round_trips_with_three_decimals | 통과 |
| AC-10 | tests/test_segment_eval_metrics.py::test_frame_metrics_counts_a_confusion_matrix_over_labeled_frames_only | 통과 |
| AC-11 | tests/test_segment_eval_metrics.py::test_candidate_metrics_counts_recall_and_false_candidates_per_talk_hour | 통과 |
| AC-12 | tests/test_architecture.py::test_api_ingest_and_db_do_not_import_the_classifier_or_eval_modules | 통과 |
| AC-13 | 문서: data/spike-017/results.json(두 분류기 × 세 영상, `runs` 3개, `supplementary`), DESIGN.md 3장, segmentation.md ML 경계 표, specs/README.md | 확인 |

계약 대조: 인터페이스 시그니처·파일 배치가 contract.md와 같다. 스크립트 동작(FLAC 생략, 청크 캐시, `--rescore`, `durationsNotFound`, `supplementary`)은 contract.md에 반영했다. 이 스펙의 src diff에 `Any`·`# type: ignore`·도메인의 `setlister.api` import·pyproject 변경이 없다.

R7 결과: 어느 설정도 통과하지 못했다. PANNs CNN14를 조건부로 선택하고 조건을 018 요구로 넘겼다 (DESIGN.md 3장, R7 보완 참고).
