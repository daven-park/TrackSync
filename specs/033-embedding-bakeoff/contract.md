# 033 계약 — 임베딩 모델 비교 스파이크

API·화면 없음. 내부 인터페이스와 데이터 파일 형식만 정한다. 카탈로그·정답표 형식은
[recognition.md](../../docs/contracts/domains/recognition.md)의 019·032 행을 따른다.

## 내부 인터페이스

### 아티스트 확장 후보 — `src/setlister/catalog/build.py`

```python
def artist_finds(tracks: Sequence[ItunesTrack], artist_id: int) -> list[Found]
    # `usable(t, "")`이고 `t.artistId == artist_id`인 트랙만 `Found(t, CatalogOrigin.ARTIST, None)`으로, 순서 그대로.
    # main의 아티스트 확장 루프가 지금의 리스트 컴프리헨션 대신 이것을 쓴다. assemble_catalog는 바꾸지 않는다.
```

### 채점 — `src/setlister/pipeline/recognition_eval.py` (numpy + pydantic + 표준 라이브러리, `ml` 그룹)

```python
class AnswerKind(StrEnum):
    SONG = "song"      # 정답이 카탈로그 song_id
    NONE = "none"      # 카탈로그에 정답 없음
    SKIP = "skip"      # 채점 제외 (매시업)

class Answer(BaseModel):  # frozen
    video_id: str
    start: float
    end: float
    chapter: str
    kind: AnswerKind
    song_id: str | None   # kind == SONG일 때만 값

def load_answers(path: Path) -> list[Answer]
    # answers.csv(`video_id,start,end,chapter,song_id`)의 행 순서 그대로. song_id 칸이 `none`/`skip`이면 그 kind, 그 밖은 SONG.

def chunk_windows(duration: float, *, window: float, hop: float) -> list[tuple[float, float]]
    # start = 0, hop, 2·hop … 중 start + window <= duration인 창. 마지막 창 끝이 duration보다 작으면 (duration - window, duration)을 더한다.
    # duration < window면 [(0, duration)]. window·hop <= 0 또는 duration <= 0이면 ValueError.

def song_scores(
    query: npt.NDArray[np.float32],        # (q, d) 쿼리 청크 벡터, L2 정규화됨
    references: npt.NDArray[np.float32],   # (r, d) 레퍼런스 청크 벡터, L2 정규화됨
    reference_ids: Sequence[str],          # 길이 r, 청크마다 song_id (같은 곡이 여러 번 나옴)
) -> list[tuple[str, float]]
    # 곡마다 max(query @ references[곡 청크].T). 점수 내림차순, 같으면 song_id 오름차순.

def rank_of(scores: Sequence[tuple[str, float]], song_id: str) -> int | None   # 1부터, 없으면 None

def rank_metrics(ranks: Sequence[int | None]) -> RankMetrics
    # SONG 쿼리들의 정답 순위로 top1, top5, mrr (순위 없음 = 역수 0). 빈 입력 → 모두 None.

def best_without(scores: Sequence[tuple[str, float]], song_id: str) -> float | None
    # song_id를 뺀 1위 점수 (leave-one-out 음성). 남는 곡이 없으면 None.

def rejection_metrics(positives: Sequence[float], negatives: Sequence[float], *, precision: float = 0.9) -> RejectionMetrics
    # auc = P(양성 > 음성) + 0.5·P(같음). threshold = 관측 점수 중 "점수 >= t인 것의 정밀도 >= precision"을 만족하는 가장 낮은 t,
    # fill = 양성 중 t 이상 비율. 양성이나 음성이 비면 auc·threshold·fill 모두 None. 만족하는 t가 없으면 threshold·fill None.

class RankMetrics(BaseModel):       # frozen
    n: int
    top1: float | None
    top5: float | None
    mrr: float | None

class RejectionMetrics(BaseModel):  # frozen
    positives: int
    negatives: int
    auc: float | None
    threshold: float | None
    fill: float | None
```

`Any`·맨 컬렉션 금지. numpy 반환값은 `float(...)`·`npt.NDArray[np.float32]`로 감싼다.

### 스파이크 스크립트 — `scripts/spike_033.py` (mypy·커버리지 밖, ruff 적용)

```
python scripts/spike_033.py --model chroma|vinet|cqtnet|clews [--window 20 --hop 10] [--run-label …] [--device cuda|cpu|mps]
python scripts/spike_033.py --report          # 캐시된 벡터로 results.json만 다시 계산 (네트워크·추론 없음)
python scripts/spike_033.py --model chroma --phase references --limit 25  # 완료된 곡을 건너뛰고 다음 25곡
python scripts/spike_033.py --model chroma --phase queries --video A --limit 10
python scripts/spike_033.py --cleanup-audio    # 모든 모델 실행 뒤 영상 오디오만 삭제
```

`--phase all|references|queries`(기본 all), `--limit`(한 번에 처리할 항목 수), `--video A|B|D`로
10분 이내의 재개 가능한 실행으로 나눈다. 청크 벡터와 처리 시간은 항목마다 저장하고 합친 `refs.npz`·`queries.npz`도 갱신한다.
카탈로그·정답표 해시가 달라진 캐시는 재사용하지 않는다. `chroma@0`의 실제 장치는 요청 장치와 관계없이 cpu다.
`--window`를 생략하면 기본 20초를 쓰되, Discogs-VINet은 공식 ISMIR2024 청크 문맥(8000 CQT 프레임,
`8000 * 512 / 22050`초), CQTNet은 Sony DVI 설정의 기본 150초를 따른다. CLEWS는 기본 20초다.
`--window 30`처럼 명시하면 모델별 기본 길이를 덮어쓴다. hop 기본 10초는 유지한다.
모델별 실제 창·짧은 입력의 공식 패딩 방식·체크포인트 해시·코드 커밋을 결과에 적는다.
GTX 1080은 FP32·창 하나씩 추론한다. Essentia가 담당하던 VINet의 오디오 로딩은 이미 디코드한 mono 22050Hz WAV를
soundfile로 읽고, CQT→float16 왕복→8000 프레임 패딩→20배 평균 다운샘플→정규화는 공식 코드를 그대로 따른다.
Sony 모델은 Zenodo의 `dvi-<model>/checkpoint_best.ckpt`와 `configuration.yaml`을 쓴다.
필요한 ZIP 멤버만 범위 요청으로 받아도 되며, 크기·ZIP CRC를 검증하고 체크포인트 SHA-256을 기록한다.
불필요한 SHS·last 체크포인트와 코드 백업 전체는 받지 않는다. LICENSE는 각 모델 디렉터리에 둔다.
`--checkpoint <경로>`로 준비한 체크포인트 위치를 명시할 수도 있다.
기본 코드 경로는 `models/discogs-vinet`(공식 ISMIR2024 태그), `models/sony-clews`다.
기본 체크포인트는 전자의 `logs/checkpoints/Discogs-VINet/model_checkpoint.pth`,
`models/cqtnet/dvi-cqtnet/checkpoint_best.ckpt`, `models/clews/dvi-clews/checkpoint_best.ckpt`다.
각 체크포인트 옆의 공식 YAML을 검증해 읽고 가중치를 엄격하게 로드한다. 메모리 매핑으로 옵티마이저 텐서의 불필요한 메모리 적재를 피한다.

단계 (모델마다, 단계별 캐시로 중단 후 재개):
1. 디스크 여유 5GB 미만이면 멈춘다. `clews` 모델 준비 전에는 25GB 미만이면 멈춘다.
2. **모델 준비** — `data/spike-033/models/<model>/`(gitignore)에 코드·가중치. Discogs-VINet은 `git clone https://github.com/raraz15/Discogs-VINet`,
   CQTNet은 Zenodo 레코드 15045900의 `cqtnet.zip`(CLEWS 저장소의 CQTNet 재학습 기준선; 로더는 sony/clews 코드를 따름),
   CLEWS는 `git clone https://github.com/sony/clews` + 같은 레코드의 `clews.zip`. 압축은 풀고 zip은 지운다. 각 디렉터리에 LICENSE를 둔다.
3. **레퍼런스** — `data/catalog.csv` 400곡의 프리뷰 URL을 019 `build_catalog_index.main`과 같은 방식(KR 조회, 없으면 US)으로 얻고, 곡마다 받기 →
   `decode_to_wav` → 청크 임베딩 → **즉시 삭제**. 벡터는 `data/spike-033/vectors/<model>/<run>/refs.npz`(`vectors`, `ids`).
4. **쿼리** — 영상 A·B·D 오디오를 017 `ensure_audio`와 같은 yt-dlp 다운로드·기존 파일 재사용 방식(`data/spike-017/audio/`)으로 받고,
   `answers.csv`의 `skip` 아닌 챕터를 ffmpeg로 잘라 모노로 디코드 → 청크 임베딩. 벡터는 `…/queries.npz`(`vectors`, `chapter_index`).
   영상 오디오는 모델 사이에서 재사용하고 실험이 끝나면 `--cleanup-audio`로 지운다(info.json은 남김).
   프리뷰·챕터 wav는 항목별 임시 디렉터리를 빠져나올 때 바로 지운다. 인덱스 시간은 다운로드·디코드·임베딩을,
   쿼리 처리 시간은 챕터 디코드·임베딩을 포함한다(영상 다운로드는 제외). 두 시간 모두 항목별 벡터 캐시 저장을 포함하고,
   모델·가중치 준비와 프리뷰 URL 메타데이터 조회는 제외한다.
5. **채점** — `song_scores` → SONG 쿼리 `rank_of`·`rank_metrics`, 양성(1위가 정답인 SONG 쿼리의 1위 점수)·음성(NONE 쿼리의 1위 점수 +
   SONG 쿼리마다 `best_without`) → `rejection_metrics`. 영상별·반주별·변형별 top-1을 함께 낸다.

모델 어댑터(스크립트 안, 모델마다 함수 하나): `embed(wav: Path, windows: list[tuple[float, float]]) -> npt.NDArray[np.float32]` (창마다 L2 정규화 벡터).
`chroma@0`은 `ChromaFeatureExtractor`와 같은 계산(chroma_cqt 평균)을 창마다 한다.

쿼리 분류 (스크립트 안 규칙, results에 그대로 적는다):
- 반주: 영상 D이고 챕터 제목에 `🎸` 또는 `🎹`가 있으면 `live`, 그 밖은 `mr`.
- 변형: 챕터 제목이 `-\d\s*key`, `ver\.`, `english`, `remix`, `리믹스`, `휘파람`, `st\b`, `효과`, `A/S`, `세팅 테스트` 중 하나와 맞으면(대소문자 무시) `modified`, 아니면 `plain`.

## 데이터 파일

### `data/spike-033/results.json` (커밋)

`--report`는 네트워크·추론 없이 캐시에서 다시 계산한다. 진행 중에는 `decisionReady: false`와
모델별 `status: incomplete | not_run`·사유를 적고 선택하지 않는다. 최종 커밋은 기준선 전체 측정과
각 후보의 전체 측정 또는 명시적인 실행 불가(`status: unavailable`) 기록이 준비돼 `decisionReady: true`일 때 한다.
카탈로그·정답표 해시와 refs의 곡 id·queries의 챕터 index가 상태 파일의 완료 항목과 일치해야 한다.
`measuredAt`(UTC), `missingReasons`, `provenance`(코드·설정·체크포인트 해시),
`peakCudaBytes`·`peakCudaReservedBytes`도 남긴다. 인덱스 시간에는 실패한 프리뷰 시도 시간도 포함한다.
run의 window/hop은 요청한 설정이며, 실제 모델별 창은 각 모델의 chunk에 적는다.

```json
{
  "catalog": {"count": 400, "builtAt": "…"},
  "answers": {"song": 46, "none": 6, "skip": 1},
  "runs": [
    {
      "label": "w20h10",
      "window": 20, "hop": 10,
      "models": {
        "chroma@0": {
          "device": "cpu", "gpu": null, "chunk": {"window": 20, "hop": 10, "note": null},
          "rank": {"n": 46, "top1": 0.0, "top5": 0.0, "mrr": 0.0},
          "rejection": {"positives": 0, "negatives": 0, "auc": null, "threshold": null, "fill": null},
          "top1By": {"video": {"A": 0.0, "B": 0.0, "D": 0.0}, "accompaniment": {"mr": 0.0, "live": 0.0}, "variant": {"plain": 0.0, "modified": 0.0}},
          "indexSeconds": 0.0, "secondsPerQueryMinute": 0.0, "missing": [],
          "extraPackages": []
        },
        "discogs-vinet": {"…": "같은 형식, 실행 불가면 {\"error\": \"사유\"}"},
        "cqtnet": {"…": "같은 형식"},
        "clews": {"…": "같은 형식"}
      }
    }
  ],
  "perQuery": {"<run>/<model>": [{"chapter": "…", "answer": "it…", "rank": 1, "top1": "it…", "score": 0.0, "accompaniment": "mr", "variant": "plain"}]},
  "chosen": {"model": "discogs-vinet | cqtnet | clews | null", "run": "w20h10", "reason": "…", "threshold": 0.0}
}
```

### gitignore에 더할 것

```
data/spike-033/*
!data/spike-033/results.json
```
