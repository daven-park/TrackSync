# 도메인 계약 — REC 곡 인식 (ML 보류, 초안)

**책임**: 노래 구간이 어떤 곡인지 맞히고, 트랙의 곡명·아티스트·신뢰도를 채운다. 방식은 커버곡 인식
(DESIGN.md 3장).
**상태**: **ML 보류.** 레퍼런스 매칭 골격(F-1, `features/`, `index/`, `pipeline/`)만 구현돼 있다. 아래는 다른
도메인이 미리 맞춰 둘 수 있게 정한 초안이며, 실제 스펙(019~021) 작성 때 확정한다.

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
| `features/chroma.py` | 실오디오 chroma 베이스라인 임베딩 |
| `features/datacos_loader.py` | 사전 추출 특징 로더 |
| `index/vector_store.py` | 코사인 최근접 검색 |
| `pipeline/build_reference_db.py` | 레퍼런스 인덱스 구축 |
| `pipeline/evaluate.py` | 검색 정확도 평가 |

## ML 보류 스펙

| ID | 내용 | 막힌 이유 |
|---|---|---|
| 019 | 레퍼런스 카탈로그 (K-pop 400곡, iTunes 프리뷰 → 임베딩만 보관) — 진행 중, [019](../../../specs/019-reference-catalog/spec.md) | (결정됨 2026-11-14) |
| 020 | `Recognizer` 구현 + 후보 트랙 곡명 채움 + 결과 화면 신뢰도 표시 | 019, 임베딩 모델 |
| 021 | 실데이터 평가셋, 임베딩 모델 개선(CQTNet/ByteCover류) | 020 |
