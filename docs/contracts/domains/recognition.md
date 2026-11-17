# 도메인 계약 — REC 곡 인식 (ML 보류, 초안)

**책임**: 노래 구간이 어떤 곡인지 맞히고, 트랙의 곡명·아티스트·신뢰도를 채운다. 방식은 커버곡 인식
(DESIGN.md 3장).
**상태**: **레퍼런스 카탈로그(019)는 구현됨**: `data/catalog.csv` 400곡 + 로컬 임베딩 인덱스(chroma@0). 스트리머 곡은 사람이 확인한 교정 파일로 고쳤고(032) 020 정답표가 있다. 임베딩 모델은 [033](../../../specs/033-embedding-bakeoff/spec.md) 비교 스파이크(Discogs-VINet·CQTNet vs chroma@0)로 고른다. `Recognizer`·후보 곡명 채움(020)과 평가(021)는 **ML 보류**이며
아래 "포트"·"규칙"은 다른 도메인이 미리 맞춰 둘 수 있게 정한 초안이다.

## 레퍼런스 카탈로그 (019)

| 항목 | 내용 |
|---|---|
| 범위 | K-pop 차트 중심 400곡 (`TARGET_SIZE`). 출처 순서: 스트리머가 부른 곡(`stream`, 스파이크 매니페스트) → 시드 30곡(`seed`) → Apple Music KR 인기곡 100(`chart`) → 위 아티스트의 다른 곡 아티스트당 3곡(`artist`) |
| 원곡 오디오 | iTunes Search API 30초 프리뷰(무인증). 받자마자 임베딩하고 **오디오는 지운다** (DESIGN.md 9·10장) |
| 파일 | `data/catalog.csv` (`song_id,title,artist,itunes_track_id,duration_seconds,origin`, 커밋), `data/catalog.meta.json` (커밋: 출처별 수·`notFound`), `data/catalog-build/` (외부 응답 캐시, gitignore), `data/reference_index.{vectors.npy,ids.json,meta.json}` (gitignore) |
| 곡 ID | 시드 곡은 시드 id(`s001`…), 그 외 `it<itunes_track_id>`. `seed` CLI가 `songs`에 적재(`python -m setlister.api.seed`) |
| 인덱스 meta | `model`(`chroma@0` 등 `FeatureExtractor.model`), `dim`, `builtAt`, `count`, `missing`. 모델이 바뀌면 처음부터 다시 만든다 — 020이 모델을 바꾸면 인덱스를 다시 빌드 |
| 명령 | `uv run python -m setlister.catalog.build` → `python -m setlister.api.seed` → `python -m setlister.pipeline.build_catalog_index` (정답표: `python -m setlister.catalog.answers`) |
| 스트림 곡 교정 (032) | `data/catalog_stream_overrides.csv`(`chapter,itunes_track_id,note`, 커밋): 스트림 곡 키 → iTunes 곡 id 또는 `none`. 빌드가 검색 대신 이 id를 쓴다(US 스토어 조회 먼저, 없으면 KR). 없는 키·id는 빌드가 멈춘다. 다시 빌드해도 같은 카탈로그가 나온다 |
| 020 정답표 (032) | `data/spike-017/answers.csv`(`video_id,start,end,chapter,song_id`, 커밋): 영상 A·B·D 곡 챕터마다 카탈로그 `song_id` / `none`(카탈로그에 없음) / `skip`(매시업, 채점 제외). `python -m setlister.catalog.answers`. 챕터 시작·끝은 `data/spike-017/audio/*.info.json`(gitignore)에서 온다 |
| 한계 | 12차원 chroma 평균 기준선이라 인식 정확도는 낮다(측정은 021). 스트리머 곡 47개 중 iTunes에 없는 4곡(솔리드 이밤의 끝을 잡고, 빈지노 Aqua Man, 박화요비 이런밤, 박재범 몸매)은 카탈로그에 없다. 아티스트 확장에는 커버·피처링 곡이 섞인다 |

## 용어

| 용어 | 뜻 |
|---|---|
| 레퍼런스 카탈로그 | 맞힐 수 있는 원곡 목록 (`songs`) + 각 곡의 임베딩 인덱스 |
| 임베딩 | 오디오를 고정 길이 벡터로 바꾼 것. 같은 곡의 커버끼리 가깝도록 |
| 후보(Candidate) | 구간 하나에 대한 곡 추정 하나와 점수 |

## 포트 (초안)

```python
class Candidate(NamedTuple):
    song_id: str
    score: float          # 0~1, 높을수록 확신

Recognizer = Callable[[str, float, float], list[Candidate]]
    # (오디오 경로, 영상 기준 시작, 끝) → 점수 내림차순 Top-K

def apply_top_candidate(session, track: TrackRecord, candidates: list[Candidate]) -> None
    # 1위 후보로 title/artist/song_id/confidence 채우고 method = embedding
```

## 규칙 (초안)

- 인식은 `title = null`인 후보 트랙에만 적용한다. 사람이 곡명을 넣은 트랙은 덮어쓰지 않는다.
- 1위 점수가 임계값 미만이면 곡명을 채우지 않고 후보로 남긴다 (임계값은 평가 후 결정).
- 처리 시점: 오디오가 지워지기 전(004의 정리 전)이어야 한다 → ING의 끝 상태 처리 안에서 SEG 다음 단계.

## 재사용할 기존 코드

| 모듈 | 용도 |
|---|---|
| `features/chroma.py` | 실오디오 chroma 베이스라인 임베딩 (`model = "chroma@0"`) |
| `features/datacos_loader.py` | 사전 추출 특징 로더 |
| `index/vector_store.py` | 코사인 최근접 검색 |
| `pipeline/build_reference_db.py` | 레퍼런스 인덱스 구축 (사전 추출 특징) |
| `pipeline/build_catalog_index.py` | 카탈로그 프리뷰 → 임베딩 인덱스 (019, 오디오는 바로 삭제) |
| `pipeline/evaluate.py` | 검색 정확도 평가 |

## ML 보류 스펙

| ID | 내용 | 막힌 이유 |
|---|---|---|
| 019 | 레퍼런스 카탈로그 (K-pop 400곡, iTunes 프리뷰 → 임베딩만 보관) — **완료(2026-11-16)**, [019](../../../specs/019-reference-catalog/spec.md) | (해소) |
| 020 | `Recognizer` 구현 + 후보 트랙 곡명 채움 + 결과 화면 신뢰도 표시 | 019, 임베딩 모델 |
| 021 | 실데이터 평가셋, 임베딩 모델 개선(CQTNet/ByteCover류) | 020 |
