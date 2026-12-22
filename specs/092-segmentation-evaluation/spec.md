---
status: Done
milestone: Post-MVP
domains: [SEG]
prd: [FR-14]
depends_on: [015, 018, 082]
---

# 092 — 가창 점수와 분류 시간 검증

Dev 분석 1의 분류별 합계(가창 14,390초, 대화 9,027초, BGM 4,549초, 허밍 2초, 합계 27,968초)는 영상 길이 21,845초보다
6,123초 길다. 이 차이는 구간 길이를 단순 합산한 결과이며, 실제로 몇 초가 여러 분류에 동시에 속하는지는 알 수 없다.
이 스펙은 구간 목록과 영상 길이에서 **원본 합계, 영상 범위로 자른 합계, 분류별 합집합, 전체 합집합, 서로 다른 분류가
겹친 시간, 중복 가산량, 미분류 시간**을 따로 계산하는 계약과 순수 함수를 만든다. A(MLflow 기록)·B/C(화면 표시)가
같은 정의를 쓰도록 단위·분모·결측 규칙을 고정한다.

**모델, 임계값(가창 0.05·대화 0.1), 평활화(1초), 병합 간격(10초), 최소 후보 길이(30초)는 바꾸지 않는다.** 정답 라벨과
검증 근거 없이 바꾸지 않는다는 지시에 따른 것이다. 이 스펙은 현재 동작을 측정하는 일만 한다.

## 조사 결과 (기준 `9d066fb`)

| 위치 | 관측 | 집계에 미치는 영향 |
| --- | --- | --- |
| `src/setlister/ingest/ffmpeg.py:43` `extract_and_chunk` | 600초 청크마다 15초를 뒤로 겹친다(`:67` `end = min(total, start + 600 + 15)`). 청크 시작은 항상 정수 `index*600` | 경계 36개 × 15초 = 최대 540초를 두 청크가 각각 분류한다. 라벨이 같으면 병합으로 사라지고, 다르면 다른 분류 간 겹침으로 남는다 |
| `src/setlister/segmentation/panns.py:64-73` `PannsScorer.__call__` | 30초 창마다 `ceil(len/32000)`개의 1초 프레임을 만든다(`:69`) | 마지막 청크 끝의 1초 미만 조각도 프레임 1개가 되어, 구간 끝이 영상 길이를 최대 1초 넘을 수 있다 |
| `src/setlister/segmentation/frames.py:12` `spans_from_frame_labels` | 프레임 i는 `[i, i+1)`. 청크 안에서는 빈틈 없이, 겹침 없이 모든 시간을 한 라벨로 덮는다 | 청크 안에는 미분류 시간이 없다. 미분류는 실패한 청크와 청크 사이 빈틈에서만 생긴다 |
| `src/setlister/segmentation/audioset.py:86-97` `labels_from_audioset` | 우선순위 singing → humming → bgm(음악 ≥ 0.5, 대화 < 0.1) → 나머지는 talk. talk가 묵음까지 받는다 | 프레임 단계에서는 배타적이다. `talk`는 "대화"보다 "그 밖의 모든 소리"에 가깝다 |
| `src/setlister/ingest/orchestrator.py:79-80` | 청크 상대 시간을 `to_source_spans`로 영상 시간으로 옮겨 청크별로 저장 | 청크 겹침 구간의 행이 그대로 쌓인다 |
| `src/setlister/segmentation/spans.py:72-86` `merge_segments` | 같은 라벨끼리 간격 10초 이하면 합친다. 합친 구간은 그 사이 빈틈까지 덮는다 | **다른 라벨의 짧은 구간(≤10초) 위를 같은 라벨 구간이 덮는다.** 합계 초과의 주원인이라는 것은 가설 H2(미확인)다. 저장 행만으로는 청크 겹침분과 구분할 수 없다 |
| `src/setlister/segmentation/spans.py:54-69` `_union` | 가중 평균의 분모 `total`(`:58`)이 겹친 원본 길이를 모두 더한다. 빈틈은 가중치에 들어가지 않는다 | 트랙 가창 점수는 "합쳐진 원본 프레임 구간의 길이 가중 평균"이다. 빈틈 시간은 평균에 반영되지 않는다. 정의를 그대로 유지한다(결정 기록) |
| `src/setlister/segmentation/store.py:58` `merge_stored_segments` | 끝 상태에서 청크별 행을 지우고 병합 결과(`chunk_index = NULL`)만 남긴다 | **병합 전 구간은 남지 않는다.** 과거 분석은 병합 뒤 행으로만 측정할 수 있다 |
| `src/setlister/ingest/loudness.py:39-46` `stitch_loudness` | 청크 i는 다음 청크 시작까지 `ceil(stop) - floor(start)`개 값을 낸다(`:44`). 겹침은 다음 청크에 준다 | 값 k는 영상 `[k, k+1)`. 전체 길이는 `ceil(duration)`. Dev 21,846개가 `ceil(D)`와 맞는지는 가설 H3(미확인) |
| `src/setlister/ingest/pipeline.py:106-107` | 업로드는 길이를 마지막 청크 끝으로 채운다. 그 전의 작업은 `duration_seconds`가 null일 수 있다 | 분모 결측 규칙이 필요하다 |
| `frontend/src/lib/segments.ts:44-57` `segmentShares` | 분모가 **구간 길이 합**이다. 겹침을 두 번 세고 미분류가 없다 | 화면 비율의 합은 늘 약 100%가 되지만, 분모가 영상 길이보다 길어 가창 비율이 실제보다 낮거나 높게 보일 수 있다 |
| `frontend/src/lib/segments.ts:38` `labelAt` | 시작 순으로 처음 맞는 구간의 라벨 | 겹친 시간의 색은 시작이 이른 구간이 정한다. 분류 우선순위와 무관하다 |
| `frontend/src/components/segment-timeline.tsx:83-85` | 막대마다 가운데 시각의 `labelAt`으로 색을 정한다 | C의 색상 규칙 전환은 후속 X2-BC |
| `docs/contracts/domains/segmentation.md:5` | "`panns@1`은 `bgm`을 내지 않는다" | Dev 분석 1에는 bgm 401개가 있다. 문서가 현재 임계값(대화 0.1)과 다르다. 공용 문서라 후속 X4-Doc |

## 범위와 완료 조건

이 스펙은 **백엔드 순수 모듈 `src/setlister/segmentation/coverage.py`의 T1~T4**로 끝난다. 완료 조건은 네 태스크가 로컬 합성
입력·임시 데이터만으로 RED → GREEN → VERIFY(라인·브랜치 커버리지 100%)를 통과하는 것이다. API, DB, 파이프라인, 프런트엔드,
Dev 데이터는 건드리지 않는다. A/B/C 연동, Dev 실측, 프런트엔드 함수와 읽기 전용 리포트는 아래 "후속 연동"으로 넘긴다.

### Dev 값에 대한 가설 (이 스펙에서 확인하지 않음)

- H1. 인계서의 분류별 합계 27,968초는 병합 뒤 저장 행의 `Σ(end − start)`, 즉 이 스펙의 `raw_seconds`와 같은 값일 것이다.
- H2. 합계 초과 6,123초의 주원인은 같은 라벨 10초 병합의 빈틈 메움이고, 청크 겹침(최대 540초)과 범위 밖 끝(1초 이내)은 작은 몫일 것이다.
  저장 행만으로는 둘을 나눌 수 없다.
- H3. 음량 21,846개는 `ceil(D)`와 같고, D는 21,845초와 21,846초 사이의 소수일 것이다.

셋 다 코드 읽기에서 나온 추정이다. 후속 Dev 읽기 전용 조회(X3-Dev)에서 재현하기 전까지 결론으로 쓰지 않는다.

## 요구사항

- R1. **구간 시간 집계(주 지표).** 구간 목록과 영상 길이 D에서 초 단위로 계산한다. 구간은 `[start, end)`(시작 포함, 끝 제외)다.
  주 지표는 **분류별 독립 합집합, 전체 합집합(분류된 시간), 다중 분류 시간(중첩)**이다. 함께 원본 합계, 범위로 자른 합계, 범위 밖 시간,
  같은 분류 중복, 다른 분류 중복, 전체 중복 가산량, 미분류 시간을 낸다. 계약의 항등식이 언제나 성립한다.
- R2. **배타 시간(별도 필드).** 분석 결과에만 적용하는 파생 계산이다. 겹친 시간은 분류기 규칙 순서 `singing > humming > bgm > talk`로
  한 분류에만 준다. 배타 시간의 합 + 미분류 = D. 분류기·병합 결과는 바꾸지 않는다.
- R3. **1초 정렬.** 음량 칸 k(`[k, k+1)`)마다 배타 라벨 하나 또는 미분류를 준다. 길이는 `ceil(D)`이며 음량 배열 길이와의 차이를 낸다.
- R4. **구간 구조와 점수 분포.** 분류별 구간 수, 길이 분포(P5·P50·P95), 30초 미만 구간 수, 가창 점수 히스토그램을 계산한다.
  점수는 "가창 분류 점수"(`_union`의 기존 길이 가중 평균)이며 노래한 시간 비율이나 곡명 정확도가 아니다.
- R5. **결측.** D가 없거나 0 이하이거나 유한하지 않으면 범위에 의존하는 값은 모두 `None`(평가 불가)이고 원본 합계만 준다. 0으로 채우지 않는다.
- R6. **기존 방식과 비교.** 기존 화면 방식(구간 길이 합 분모)과 D 분모 비율(배타, 합집합)을 같은 입력에서 나란히 낸다.
- R7. **계산량.** 집계는 경계 이벤트 정렬 한 번과 선형 스윕으로 O(n log n)이다. 구간마다 전체 구간을 다시 찾는 O(n²) 방식은 쓰지 않는다.

## 수용 기준

| AC | Given / When / Then | 티어 |
| --- | --- | --- |
| AC-1 | contract.md 4절 고정 입력 F1(D = 25.4) / 집계 / 전체 합집합 23.9, 다중 분류 6.5, 분류별 union singing 22.4·humming 0·bgm 3.0·talk 7.0, 원본 39.0, 자른 합 33.4, 범위 밖 5.6, 미분류 1.5, 같은 분류 중복 1.0, 다른 분류 중복 8.5, 중복 가산 9.5 | unit |
| AC-2 | F1과 계약 4절 경계 입력(맞닿음, 같은 라벨 3중, 세 라벨 1초, 범위 밖만, 빈 목록), 입력 순서를 섞은 F1 / 집계 / 계약의 기대값과 항등식 4개가 맞고 순서와 무관하게 같은 결과 | unit |
| AC-3 | D가 None·0·음수·무한대 / 집계 / 원본 합계만 값이 있고 범위 의존 값은 None | unit |
| AC-4 | F1 / 배타 시간 / singing 22.4, humming 0, bgm 1.0, talk 0.5, 합 + 미분류 1.5 = D | unit |
| AC-5 | F1 / 1초 라벨 / 길이 26, [5]·[7] = None, [6] = bgm, [4]·[8]·[25] = singing. 음량 길이 차이를 계약대로 보고 | unit |
| AC-6 | 계약의 길이·점수 입력 / 구조 통계 / 백분위수·짧은 구간 수·히스토그램이 계약 값과 같음 | unit |
| AC-7 | F1 / 비율 비교 / 기존 singing 27/39, 배타 singing 22.4/25.4, 합집합 talk 7/25.4, 미분류 1.5/25.4. 입력이 모자라면 해당 값 None | unit |

## 결정 기록

- 2026-12-22 총괄: 배타 계산은 분석 결과에만 적용하는 파생 계산이며 우선순위는 분류기 규칙 순서 `singing > humming > bgm > talk`.
- 2026-12-22 총괄: `_union`의 기존 길이 가중 정의(겹친 원본 길이 중복 포함, 빈틈 제외)와 모델·임계값·평활화·병합 간격·최소 후보 길이를 유지.
- 2026-12-22 총괄: 주 지표는 분류별 독립 합집합·전체 합집합·중첩이고 배타 시간은 별도 필드.

## 미결 사항

없음. 아래 후속 연동은 이 스펙의 완료 조건이 아니다.

## 후속 연동 (이 스펙 밖, 별도 검토)

| ID | 내용 | 연동 상대 | 출처 |
| --- | --- | --- | --- |
| X1-A | MLflow 기록 키·스키마 버전·결측 표기, 병합 전 측정 시점(`finalize_source`), 실패 청크 시간 분리 | A (`pipeline.py`) | contract.md 5절 |
| X2-BC | 프런트엔드 `segmentCoverage`·`exclusiveLabelAt`·`labelsAt`·`percentOf`(옛 T5), 범례·색·겹침 표시 규칙, `segment-timeline.tsx` 전환 | B/C | contract.md 6절 |
| X3-Dev | 저장된 분석의 읽기 전용 집계 리포트(옛 T6)와 Dev 분석 1 재조회로 H1~H3 확인 | 총괄·A | contract.md 5절, 위 가설 |
| X4-Doc | `docs/contracts/domains/segmentation.md:5`의 "`panns@1`은 bgm을 내지 않는다" 정정, 겹침·비율 규칙 반영 | 총괄(공용 문서) | 조사 결과 표 |

## 검증 기록

2026-12-22 · `da1de8a..d6dd822` (T1~T4) · spec-verify HEAD `a58da6d`. **Done** — 고정 파이프라인 7단계와 AC-1~AC-7 통과.

| 태스크 | 커밋 | 독립 검토 | 결과 |
| --- | --- | --- | --- |
| T1 (AC-1~AC-4) | `f459358` | 허용 두 경로·`agent_scope --range da1de8a..f459358` 종료 0·트레일러 2개. 경계 이벤트 스윕(같은 시각 이벤트 일괄 적용, 칸마다 재검색 없음)과 항등식이 계약과 같음. 임의 입력 3000건을 `Fraction` 기준과 대조해 최대 오차 5.7e-14 | 통과 |
| T2 (AC-5) | `e8022fe` | 허용 두 경로·scope 종료 0·트레일러 2개. 결측 5종 None, 절반 열린 칸 경계(7.5 → None), 마지막 부분 칸(D 2.25) 확인. T1은 내부 함수 추출만 | 통과 |
| T3 (AC-6) | `4b5bc34` | 허용 두 경로·scope 종료 0·트레일러 2개. 선형 보간 백분위수, `MIN_CANDIDATE_SECONDS − 1e-6` 짧은 구간 기준, 소수 리터럴 19개 경계, missing 수 확인. T1·T2 동작 유지 | 통과 |
| T4 (AC-7) | `d6dd822` | 허용 두 경로·`agent_scope --range f84b6e0..d6dd822` 종료 0·트레일러 2개. legacy = raw/Σraw(Σraw 0이면 None), exclusive·union·unclassified는 유효 D로 나눔, D 결측이면 세 값 None·legacy 유지, 라벨 값 하나라도 None이면 그 맵 None. 추가만 있고 T1~T3 동작 유지. (첫 시도는 C: 여유 246.9MiB로 되돌렸고, 공간 확보 뒤 재구현) | 통과 |

총괄 독립 재검증(HEAD `4b5bc34`, `PYTHONUTF8=1`): `uv run --no-sync ruff check .`, `uv run --no-sync ruff format --check .`,
`uv run --no-sync mypy`, `uv run --no-sync pytest -q` → `1229 passed, 8 deselected`, `TOTAL 4511 Stmts / 906 Branch, 100%`.
T1 검토 때는 Claude가 같은 분기에서 전체 VERIFY를 재실행해 `1217 passed`, 100%를 확인했다.

Claude T4 독립 재검증(HEAD `d6dd822`, `PYTHONUTF8=1`, 같은 네 명령): ruff·format(691 files)·mypy(92 source files) 통과,
`tests/test_segment_coverage.py` 33 passed, 전체 기본 `pytest -q` → `1231 passed, 8 deselected`, `TOTAL 4531 Stmts / 912 Branch, 100%`
(`coverage.py` 174 Stmts / 50 Branch, 100%). 고정 포트 E2E 슬롯을 다른 워크스트림이 쓰고 있어 `-m e2e`·실제 데이터·설치·서버는 실행하지 않았다.

spec-verify(HEAD `a58da6d`, `PYTHONUTF8=1`, `uv run --no-sync`, 원문은 로컬 `.agent-reports/092-verify.md`):

- 사전 점검: 3000·8000·8099 LISTENING 없음. 저장 분석 DB를 읽기 전용으로 집계해 sources·chunks 0건(미완료 작업 없음).
- 고정 백엔드 파이프라인: ruff `All checks passed!` · format `691 files already formatted` · mypy `Success: no issues found in 92 source files` ·
  `-m unit` `915 passed, 324 deselected` · `-m integration` `323 passed, 916 deselected` · `pytest -q` `1231 passed, 8 deselected`,
  `TOTAL 4531 Stmts / 912 Branch, 100%`(`coverage.py` 174 / 50, 100%).
- e2e(`SETLISTER_DATABASE_URL=sqlite:///data/e2e.db`, `SETLISTER_DATA_ROOT=data/e2e-sources`, `-m e2e --no-cov -v`): `7 passed, 1 skipped`.
  skip은 기존 `test_e2e_panns`의 체크포인트 없음 조건(다운로드하지 않음). 종료 뒤 세 포트 해제 확인, 생성된 `data/e2e.db` 삭제.
- 프런트엔드는 바뀌지 않아 그 파이프라인은 해당 없음.

| AC | 테스트(`tests/test_segment_coverage.py`) | 결과 |
| --- | --- | --- |
| AC-1 | `test_segment_coverage_matches_fixture_f1` | 통과 |
| AC-2 | `test_segment_coverage_edge_inputs`, `_identities_hold`, `_ignores_input_order` | 통과 |
| AC-3 | `test_segment_coverage_missing_duration_keeps_raw_only` | 통과 |
| AC-4 | `test_segment_coverage_matches_fixture_f1`(exclusive), `_identities_hold`, `_lists_every_label` | 통과 |
| AC-5 | `test_second_labels_aligns_with_loudness_cells`, `_none_without_duration`, `test_loudness_alignment_reports_length_delta` | 통과 |
| AC-6 | `test_span_statistics_percentiles_and_short_spans`, `test_score_histogram_bins_by_decimal_edges` | 통과 |
| AC-7 | `test_compare_shares_reports_legacy_and_duration_ratios`, `_handles_missing_inputs` | 통과 |

계약 1~4절의 공개 이름 14개가 모두 `coverage.py`에 있고 값·결측 규칙은 위 태스크별 검토에서 대조했다.
후속 연동 X1~X4와 contract.md 5~7절의 A/B/C 공용 계약 제안은 이 스펙 밖이며 그대로 둔다(공용 `specs/README.md` 갱신은 총괄 조율).
