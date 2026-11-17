# 034 계약

앱 API·DB·화면 변화 없음. 실험 코드는 `scripts/track_034.py`, 재사용할 순수 로직은
`src/setlister/pipeline/experiment_tracking.py`다. 앱은 MLflow에 의존하지 않는다.

## 입력 사본

```python
class InputSnapshot(BaseModel):  # frozen, extra forbid
    role: str
    source: str
    path: str  # SHA-256/filename, snapshot root 기준
    sha256: str
    size: int


def snapshot_input(root: Path, source: Path, destination: Path, *, role: str) -> InputSnapshot: ...
```

허용 확장자 `.csv .json .yaml .yml .md .txt`, 이름 `.env`/`.env.*`는 대소문자와 무관하게 읽기 전에 거절한다.
source의 resolved path는 root 내부여야 한다. destination은 입력 root 밖이어도 된다(E: artifact snapshot).
동일 hash/이름 경로의 기존 사본은 크기·hash를 검증해 재사용한다. 변조돼 있으면 ValueError, 덮어쓰지 않는다.
원본을 읽은 바이트를 그대로 저장하므로 복사와 hash 계산 사이에 다시 읽어 다른 버전이 섞이지 않는다.

## 프로토콜

```python
class DatasetRole(StrEnum):
    DEVELOPMENT = "development"
    CALIBRATION = "calibration"
    TEST = "test"


class ReviewStatus(StrEnum):
    UNREVIEWED = "unreviewed"
    REVIEWED = "reviewed"


class EvaluationSplit(BaseModel):  # frozen
    role: DatasetRole
    video_ids: list[str]
    review_status: ReviewStatus
    label_snapshot_sha256: str  # 64자리 소문자 hex
    review_evidence: str | None = None  # 검수 기록 artifact/문서 참조


class EvaluationProtocol(BaseModel):  # frozen
    name: str
    version: int
    hypothesis: str
    distance: str
    window: float
    hop: float
    unit: str
    evaluation_config_sha256: str  # catalog/model/checkpoint/distance/threshold 등 동결 설정 artifact의 hash
    calibration_reference: str  # 임계값을 정한 split/run 또는 legacy 기록 참조
    splits: list[EvaluationSplit]


def validate_protocol(protocol: EvaluationProtocol) -> str: ...  # canonical JSON SHA-256
```

중복 role/영상ID, 빈 영상ID, split 간 영상 중복, unreviewed test, 양수가 아닌 window/hop은 ValueError로 거절한다.
빈 split 목록은 데이터 미설정으로 거절하고 development만 있는 legacy import는 허용한다.
reviewed split은 비어 있지 않은 review_evidence를 요구한다. hash 필드는64자리 hex이며 설정·라벨 사본을 연결한다.
이는 검수 선언의 형식 검사이지 실제로 사람이 청취했다는 보장은 아니다. test 지표 기록 경로는 이번 스크립트에 제공하지 않는다.
동일 protocol은 dict key 순서와 무관한 정규 JSON(sort_keys, UTF-8, compact separators)으로 digest를 만든다.

## 실제 수락 지표

```python
class QueryOutcome(BaseModel):  # frozen
    expected_song_id: str | None  # None = NONE
    predicted_song_id: str
    accepted: bool


class ServiceMetrics(BaseModel):  # frozen
    total: int
    song_queries: int
    none_queries: int
    correct_accepted: int
    incorrect_accepted: int
    rejected: int
    accepted_precision: float | None
    correct_song_recall: float | None
    none_rejection: float | None


def service_metrics(outcomes: Sequence[QueryOutcome]) -> ServiceMetrics: ...
```

정답 song을 수락한 경우만 correct_accepted다. NONE의 수락도 오답이다. 분모는 수락 수, 전체 SONG 수, 전체 NONE 수로 각각 계산한다.
이 함수는 후보 단위 지표이며 미검출 곡·경계 대응을 포함한 end-to-end 지표는 아니다.

## MLflow 실행

MLflow 3.18.0을 GPU용 환경에 고정한다. 앱 lock은 변경하지 않는다.
기존 패키지를 constraints로 고정해 추가하고 GPU 추론 환경의 호환성을 확인한다.

```text
.venv-gpu/Scripts/python.exe scripts/track_034.py --import-033 --storage E:/TrackSync/experiments
```

SQLite `mlflow/metadata.db`, artifact `mlflow/artifacts`, 입력 snapshot staging `snapshots/`는 storage 아래에 둔다.
실험명은 `TrackSync/recognition-validation`이다. MLflow에 manifest/protocol·카탈로그·정답 CSV·결과 JSON·코드·감사 문서를
명시적으로 열거해 artifact로 저장한다. 모델 가중치 본체는 hash와 출처를 기록하고 run마다 중복 복사하지 않는다.
log_input만으로 snapshot을 대신하지 않는다. 환경변수 값이나 .env는 수집하지 않는다.
MLflow import 전에 `MLFLOW_DISABLE_TELEMETRY=true`를 적용하고 자동 계측은 켜지 않는다.

legacy import tags: `run_kind=legacy_import`, `dataset_role=development`, `provenance_complete=false`,
`source_revision=285339c`, `source_spec=033`이다. 당시 run을 재실행한 것처럼 시각을 소급하지 않는다.
metrics는 `development.<model>.*`로 저장하고 분모 있는 서비스 지표도 별도 이름으로 남긴다. R7 fill을 accuracy로 바꾸지 않는다.
누락 근거는 당시 API 응답, source/decode audio hash, 독립 청취 검수, adapter 실행 시점 hash다.
manifest에 수집 시각·현재 Git revision/dirty 상태·패키지 버전·source hash·누락을 기록한다.
쿼리별 artifact는 정답 CSV의 stable row index·실제 video_id·label snapshot SHA·split role를 포함한다.
원래 결과의 챕터/정답/순서가 CSV와 일치하는지 대조한 뒤 저장한다. 개발 결과를 test로 지정하는 CLI 옵션은 없다.

run 종료 후 MLflow client로 run과 artifact를 가져와 다운로드한 입력 snapshot과 manifest의 SHA-256이 일치하는지 확인한다.
같은 입력을 다시 import하면 별도 run으로 남기고 과거 run을 바꾸지 않는다. run id와 storage URI를 로컬 실행 영수증에 기록한다.
