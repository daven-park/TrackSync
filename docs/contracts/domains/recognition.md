# 도메인 계약 — REC 곡 인식 (개발 비교 완료, 서비스 검증 전 초안)

**책임**: 노래 구간이 어떤 곡인지 맞히고, 트랙의 곡명·아티스트·신뢰도를 채운다. 방식은 커버곡 인식
(DESIGN.md 3장).
**상태**: **레퍼런스 카탈로그(019)는 구현됨**: `data/catalog.csv` 400곡 + 로컬 임베딩 인덱스(chroma@0).
스트리머 곡 교정·정답표(032), 아티스트 본인 곡만 확장하는 규칙과 네 모델 비교(033)를 완료했다.
[033 결과](../../../data/spike-033/results.json)는 개발셋에서 **CLEWS DVI best + L2 cosine, 창 20초·간격 10초**, 자동 채움 임계값 시작값
**0.6362808346748352**를 선택했다(SONG top-1 45/46, top-5 46/46, GTX 1080 CUDA).
`Recognizer`·후보 곡명 채움(020)과 독립 평가(021)는 아직 구현하지 않았다. 020은 사용자 결정 뒤 스펙부터 정의하며
선택한 모델로 인덱스를 다시 만든다. 아래 "포트"·"규칙"은 그 구현을 위한 초안이다.

## 로컬 자동 채움 (020)

[020 계약](../../../specs/020-local-recognition/contract.md)의 별도 루프백 실행에서 070의 검증된 번들로 새 SEG 후보의 첫 20초를 인식한다. 최고 곡별 cosine이 고정 문턱 이상일 때 제목과 아티스트를 채우며 method는 embedding, confidence는 null이다. 운영 인식과 독립 평가는 별도 범위다.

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
| 한계 | 운영 인덱스는 아직 12차원 chroma 평균 기준선이다. 033의 CLEWS 결과는 실험용 별도 청크 인덱스에서 측정했다. 스트리머 곡 47개 중 iTunes에 없는 4곡(솔리드 이밤의 끝을 잡고, 빈지노 Aqua Man, 박화요비 이런밤, 박재범 몸매)은 카탈로그에 없다. 033은 다른 artistId의 커버·피처링 곡을 제외했지만 본인 명의 기악 편곡은 남는다 |

## 033 결정과 평가 한계

사용자 요청에 따른 독립 감사 후 [034](../../../specs/034-experiment-provenance/spec.md)에서 실험 입력 snapshot·MLflow 계보·검증 프로토콜을 만든다.
CLEWS는 개발셋 우선 후보이며 운영 검증 완료가 아니다. 공식 CLEWS raw Euclidean과 033의 L2 cosine을 별도 조건으로 기록하고,
개발/보정/독립 test 영상을 분리한다. 미검수 test는 거절하며 실제 SEG 후보의 미검출·분할·BGM 오류는 후속 서비스 평가에서 다룬다.
공식 CLEWS는 raw 제곱유클리드/차원수다. 거리 변경 후에는 기존 cosine threshold를 재사용하지 않는다.
034의 protocol 검수 상태·참조 검사는 선언 형식 검사이며 실제 청취의 증명은 아니다.
실제52개에 기존threshold를 적용한 정답45·오답1 수락/NONE6거절을 성공조건부 fill45/45와 별개로 보고한다.

- CLEWS는 chroma@0 대비 top-1 +0.8261, CQTNet 대비 +0.2826으로 사전 R9 규칙에 따라 선택됐다.
  비교한 네 모델의 수치·탈락 사유·처리 시간은 [DESIGN.md 3장](../../../DESIGN.md#곡-인식-임베딩-모델)에 있다.
- 46 SONG(40곡)·6 NONE·1 SKIP의 같은 정답표로 모델과 임계값을 골랐다. D도 인식 선택에 포함해 독립 홀드아웃이 아니다.
  MR 39개·live 7개라 편향이 있다. R7 채움 비율 1.0은 올바른 1위 45개 중 비율이며 운영 정밀도를 보장하지 않는다.
- 임계값은 020의 시작값이다. 실제 SEG 후보에 연결한 결과와 독립 영상의 자동 채움 정밀도·재현율은 021에서 검증한다.
  033은 운영 파이프라인·API·DB 스키마를 바꾸지 않았다.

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
- 1위 점수가 임계값 미만이면 곡명을 채우지 않고 후보로 남긴다 (033 시작값 0.6362808346748352, 독립 평가 후 확정).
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
| `pipeline/recognition_eval.py` | 정답표·청크 창·곡별 최고 코사인·순위·leave-one-out 거절 지표 (numpy·pydantic·표준 라이브러리만) |

## 069 연구 종료와 현재 적용 상태

연구 기준은 CLEWS DVI best/raw 보존·L2 cosine이며 서비스 자동채움95%는 미입증이다.
새 고정8창의 수락2/2·known채움2/2·전체가창2/6을 운영 성능으로 확대하지 않는다.
069 시점에는 020·021을 보류했다. 연구 종료와 서비스 통합 완료를 구분한다.
[종료 범위·근거](../../../BRANCH-CLOSEOUT.md) · [069 실측](../../../specs/069-sealed-fresh-pilot-evaluation/REPORT.md).

## ML 보류 스펙

| ID | 내용 | 막힌 이유 |
|---|---|---|
| 019 | 레퍼런스 카탈로그 (K-pop 400곡, iTunes 프리뷰 → 임베딩만 보관) — **완료(2026-11-16)**, [019](../../../specs/019-reference-catalog/spec.md) | (해소) |
| 020 | `Recognizer` 구현 + 후보 트랙 곡명 채움 + 결과 화면 신뢰도 표시 | 019·033 완료, CLEWS 연구후보. 069 서비스95% 미입증; 모델·데이터 결정 뒤 스펙 정의 |
| 021 | 실데이터 평가셋, 임베딩 모델 개선(CQTNet/ByteCover류) | 020 |
