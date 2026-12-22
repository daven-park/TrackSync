# 091 설계 조사 — 음량 파형과 타임라인

기준: HEAD `9d066fbbc4e8d1fcd07220c77a544a9f455d6b22`, 브랜치 `feature/waveform-visualization`, 조사일 2026-12-22.
이 문서는 근거 기록이다. 확정 동작은 [spec.md](spec.md)·[contract.md](contract.md)를 따른다.

## 1. 지금 코드 (관측)

| 위치 | 관측 |
|---|---|
| `src/setlister/ingest/loudness.py:10-14` | `RMS_FILTER` = ffmpeg `asetnsamples=n=22050` → `astats reset=1` → 1초(22050 표본) 프레임마다 `Overall.RMS_level`(dBFS) |
| `src/setlister/ingest/loudness.py:17-36` `loudness_per_second` | `-inf`·`nan` → `SILENCE_DBFS=-60`. 값 `L = round(clamp((dBFS + 60) / 60, 0, 1) × 100)` — **0~100 정수, 1칸 = 0.6dB**, `L=0`은 "−60dBFS 이하"(검열값) |
| `src/setlister/ingest/loudness.py:39-46` `stitch_loudness` | 청크 겹침은 다음 청크 값. 길이 = `ceil(마지막 end)` |
| `src/setlister/ingest/pipeline.py:170-181` `finalize_source` | 오디오 삭제 전 `SourceLoudnessRecord`에 저장. 청크 파일이 하나라도 없으면 저장 생략 |
| `src/setlister/api/schemas.py:206` | `TimelineOut.loudness: list[int] \| None` (082) |
| `frontend/src/lib/segments.ts:31-36` `downsampleMax` | 보이는 구간 값을 막대 수로 나눠 **최댓값**. 6시간 = 21,846초 / 240막대 ≈ 91초가 막대 하나 |
| `frontend/src/lib/segments.ts:38-40` `labelAt` | `segments` 배열 순서상 처음 덮는 라벨 하나 — 겹친 라벨은 버려진다 |
| `frontend/src/lib/segments.ts:44-58` `segmentShares` | 분모 = Σ구간 길이(중복 포함) → D(092)가 배타·합집합 분모로 바꾸자고 제안 |
| `frontend/src/components/segment-timeline.tsx:10-12` | 배율 `1·2·4·8` 고정. 8×에서도 6시간 영상은 막대당 약 11초 |
| `segment-timeline.tsx:34` | `downsampleMax(loudness.slice(...), 240)` — 막대 수가 화면 폭과 무관하게 240 |
| `segment-timeline.tsx:65-78` | 클릭 = 즉시 `onSeek`. 드래그·키보드 탐색 없음. 호버 말풍선은 라벨 하나와 시각만 |
| `segment-timeline.tsx:83-85` | 막대 높이 = 값 그대로(`max(2, v)`), 색 = 막대 가운데 시각의 `labelAt` |
| `segment-timeline.tsx:100-107` | 커서 = `currentTime`. 지난 구간 강조 없음 |
| `segment-timeline.tsx:109-119` | 곡명 있는 트랙 마커 버튼 `"{곡명} {시각}"` |
| `frontend/src/components/video-player.tsx:49-53` | `PLAYING`일 때만 500ms 폴링. 일시정지·종료 상태는 전달되지 않음 → B(090) 1.4가 `Playback` 상태로 확장 |
| `frontend/src/components/result-area.tsx:156,159` | 유튜브면 `currentTime`·`onSeek` 연결, 업로드면 `currentTime={null}`·`onSeek` 없음 |

## 2. 집계 방식 비교 — 입력·정규화·목적 구분

**입력**: 저장된 1초 값 `L[k]`(0~100 정수, `k`초 칸 `[k, k+1)`). 원본 오디오는 없다(004). 따라서 모든 방식은 **같은 1초 값의 재집계**이며
1초보다 세밀한 모양은 만들 수 없다.

| 방식 | 정의 (막대 하나 = 1초 칸 n개) | 무엇을 보여 주나 | 치우침 |
|---|---|---|---|
| 최댓값 (082 현재) | `max(L)` | 그 구간의 가장 큰 1초 | 위로 치우침. 짧은 큰 소리 하나가 91초를 대표 |
| 중앙값 | 선형 보간 P50 | 그 구간의 "대부분의 시간" 크기 | 짧은 노래 시작·박수가 사라짐 |
| RMS (에너지 평균) | `L→dB=0.6L−60→p=10^(dB/10)`, `mean(p)`를 다시 dB→L | 그 구간 전체의 **실제 평균 음량**. 1초 RMS들의 제곱 평균은 구간 전체 RMS와 같다(표본 수가 같은 1초 칸) | `L=0` 칸은 −60dB로 계산 → 실제보다 약간 큼(검열값). 정수 반올림 ±0.3dB |
| 백분위수 P95 | 선형 보간 P95 | 튀는 값 몇 개는 무시한 "큰 쪽" | 최댓값보다 덜 치우침 |
| 상대 정규화 | 위 값 v를 방송 전체 1초 값의 `P5`~`P95`로 늘림 `clamp((v−P5)/(P95−P5))×100` | 방송 안 **상대** 대비 | 방송끼리 높이를 비교할 수 없음. 표시 변환일 뿐 값은 바뀌지 않음 |

목적 구분:
- **계산 증거**(evidence): 같은 1초 배열과 같은 막대 수로 다섯 방식의 막대 값 분포(P5·P50·P95)를 낸다. 결정을 위한 자료이고 화면에 보이지 않는다.
- **표시**(display): 화면 막대 높이 하나를 고른다. 원본 1초 값은 바뀌지 않고, 말풍선은 항상 원본 1초 값을 보인다.
- **분류**: 높이와 별개. 막대 색과 분류 띠로만 보인다(높이에 분류를 섞지 않는다).

인계서 관측값(분석 ID 1, 1초 값 21,846개, 막대 240개): 원본 P5·P50·P95 = 49·71·84, 최댓값 막대 74·83·88, 중앙값 막대 60·72·82.
최댓값 방식은 P5가 원본보다 25 높다 — 조용한 구간(대화 사이·대기)이 화면에서 사라진다는 뜻이다. RMS·P95 값과 상대 정규화 결과는 아직 없다.
이 수치는 **재조회 전 인계 관측값**이며 091 검증 때 같은 함수로 다시 계산해 차이를 기록한다(contract.md "계산 증거").

## 3. 렌더링 — 기존 SVG vs 외부 라이브러리

출처: [WaveSurfer bars](https://wavesurfer.xyz/examples/bars/), [regions](https://wavesurfer.xyz/examples/regions/),
[wavesurfer.js README](https://github.com/katspaugh/wavesurfer.js), [BBC Peaks.js README](https://github.com/bbc/peaks.js),
[bundlephobia wavesurfer.js](https://bundlephobia.com/package/wavesurfer.js), [bundlephobia peaks.js](https://bundlephobia.com/package/peaks.js). 2026-12-22 조회.

| 항목 | 기존 SVG (자체) | wavesurfer.js | Peaks.js |
|---|---|---|---|
| 버전·라이선스 | — | v8(8.1.2), BSD-3-Clause | 4.0.0, **LGPL-3.0** (개발이 codeberg로 이전) |
| 크기 (min+gz) | 0 (의존성 없음) | 14.8kB, 의존성 없음 | 23.2kB + 피어 의존성 Konva·waveform-data |
| 미리 계산한 값 | 그대로 사용 | "pre-decoded peaks and duration"으로 스트리밍 지원(README FAQ) | audiowaveform `.dat`/`.json`(8비트) 형식 필요 → 1초 값을 변환해야 함 |
| 개요/상세 | 직접 구현 | Minimap 플러그인 | overview·zoomview 내장 |
| 구간·마커 | 직접 구현 | Regions·Timeline·Hover 플러그인 | segments·points 내장 |
| YouTube 플레이어 재사용 | props(`currentTime`·`onSeek`)로 이미 연결 | 자체 미디어 요소 중심. 외부 플레이어 연결 방법은 README에서 **확인 못 함** | README 예시는 모두 `mediaElement`. 사용자 정의 플레이어 어댑터는 **확인 못 함**(doc/API.md 미조회) |
| 그리기 | SVG `rect` — jsdom에서 역할·클래스로 테스트 가능 | Shadow DOM, 캔버스 그리기(사용자 정의 렌더 함수 예시) | Konva 캔버스 |
| 100% 커버리지(5.3) | 지금 상태로 유지됨 | 캔버스·Shadow DOM을 jsdom에서 흉내 내야 함 | 같음 + Konva |
| 테마 토큰 | Tailwind `fill-*` 클래스(075·079) | 색을 JS 값으로 넘김 → 라이트·다크 토큰을 CSS 변수에서 읽어 와야 함 | 같음 |
| 공용 파일 | 없음 | `package.json`·락파일(총괄 소유) | 같음 + LGPL 고지 검토 |

1초 데이터 규모: 6시간 = 21,846값. 화면 막대는 개요 ≤ 360개 + 상세 ≤ 600개 = 최대 약 960 `rect` — SVG로 충분하다.
**권장: 기존 SVG 유지.** 외부 라이브러리는 0.1초 해상도(아래 4절)로 점이 10배가 될 때 캔버스가 필요한지 다시 본다. 그때도 라이선스상 wavesurfer.js(BSD)를 먼저 본다.

## 4. 0.1초 해상도 — 후속 검토 (이 스펙 밖)

| 항목 | 1초 (지금) | 0.1초 |
|---|---|---|
| 6시간 값 개수 | 21,846 | 약 218,460 |
| JSON 크기(값당 약 3바이트) | 약 65~90kB | 약 0.65~0.9MB / 작업, SQLite JSON 열 |
| `/timeline` 응답 | 지금 그대로 | 한 번에 보내면 결과 화면 첫 응답이 10배 → 범위 조회 API(`?from&to`) 또는 별도 엔드포인트 필요(공용 `schemas.py`·라우터) |
| ffmpeg 비용 | `asetnsamples=22050` | `n=2205`. 해독이 주 비용이라 처리 시간 증가는 작을 것으로 **추정**(실측 필요) |
| 과거 작업 | — | 오디오를 지웠으므로 다시 계산 불가(004) — 새 작업부터 |
| 효과 | 상세 1분 보기에 막대 60개 | 600개 — 노래 시작·박자 모양. 구간 경계 확인에 도움이 되는지는 미검증 |

후속 조건: 091을 1초 데이터로 쓰고 사용자가 상세 1분 보기에서 "경계가 안 보인다"고 확인할 때. 그때 비용(처리 시간 실측, DB 크기, 응답 시간)을 재고 별도 스펙으로 연다.
담당 후보: 계산 `ingest/loudness.py`(C), 저장 DB 모델(총괄), API(총괄), 파이프라인 호출(A).

## 5. 다른 담당과의 연결점

- **B(090)**: `Playback`·`PlayerCommand`를 `lib/player.ts`(B 소유)에 둔다. C는 지금 props `currentTime`·`onSeek(seconds)`를 유지하고,
  드래그 중에는 **C 안의 미리보기만** 움직이다가 놓을 때 `onSeek`을 한 번 부른다(총괄 지시 2026-12-22). 따라서 090의 `play:false` 탐색 제안은 C에 필요 없다.
  따라가기 모드가 재생 상태를 알아야 하므로 C는 선택 prop `playbackStatus`(B의 `Playback["status"]` 타입)를 받는다 — 넘기는 줄은 `result-area.tsx`(B 소유).
- **D(092)**: 배타 우선순위 `singing → humming → bgm → talk`는 파생 집계에만. 분류 띠는 겹침을 보존(라벨마다 한 줄), 음량 높이는 그대로.
  C는 D가 `segments.ts`에 더할 `exclusiveLabelAt`·`labelsAt`·`segmentCoverage`·`percentOf`를 import만 한다(092 6절).
