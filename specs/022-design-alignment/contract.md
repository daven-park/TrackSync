# 022 계약

## API
외부 계약 변화 없음. 모든 응답의 상태 문자열 값이 그대로다 (`StrEnum`은 `str`이므로 JSON 직렬화 결과가 같다).

## 내부 인터페이스

```python
# setlister/db/database.py   ← api/database.py에서 이동 (내용 동일)
class Base(DeclarativeBase): ...
def make_engine(database_url: str | None = None) -> Engine
engine: Engine
SessionLocal: sessionmaker[Session]
def get_db() -> Generator[Session]

# setlister/db/models.py     ← api/models.py에서 이동 + enum
class SourceStatus(StrEnum):
    QUEUED = "queued"; DOWNLOADING = "downloading"; EXTRACTING_AUDIO = "extracting_audio"
    SEGMENTING = "segmenting"; DONE = "done"; PARTIAL = "partial"; FAILED = "failed"

class ChunkStatus(StrEnum):
    PENDING = "pending"; PROCESSING = "processing"; DONE = "done"; FAILED = "failed"

class Platform(StrEnum):
    YOUTUBE = "youtube"; UPLOAD = "upload"

class SourceRecord(Base):
    status: Mapped[SourceStatus]          # sqlalchemy.Enum(SourceStatus, native_enum=False,
    platform: Mapped[Platform | None]     #   values_callable=lambda e: [m.value for m in e])
class ChunkRecord(Base):
    status: Mapped[ChunkStatus]
```

- 옛 모듈 `setlister.api.models`·`setlister.api.database`는 **지운다** (재export 껍데기를 남기지 않는다). 모든 import와
  테스트의 monkeypatch 대상 문자열을 새 경로로 바꾼다.
- 상태 묶음 상수는 쓰는 모듈 하나에만 있으면 그 자리에 enum 튜플로 둔다 (`ingest/resume.py`의
  `INCOMPLETE_SOURCE_STATUSES`). 두 모듈 이상이 같은 묶음을 쓰면 `db/models.py`로 올린다.
- 소스 코드의 상태·플랫폼 비교·대입은 전부 enum 멤버로 한다. 테스트는 문자열 비교를 그대로 둬도 된다
  (`StrEnum == str`) — AC-8의 "기대값 수정 없음"을 지키기 위해.

## 의존성 (`pyproject.toml`)

```toml
[dependency-groups]
ml = ["librosa>=1.0.0", "numpy>=1.26"]

[tool.uv]
default-groups = ["dev", "ml"]      # 개발·테스트는 기본으로 ML 포함, 서버 배포는 --no-group ml
```

## 도구 설정

| 도구 | 설정 |
|---|---|
| mypy | `strict = true` (기존 개별 플래그는 strict에 포함되므로 정리) |
| ruff | `select`에 `ANN401` 추가. `[tool.ruff.lint.flake8-tidy-imports.banned-api]`에 `"typing.Any".msg = "Any 금지 — CONTRIBUTING.md 3.1"`, `select`에 `TID251` |
| numpy 주석 | `npt.NDArray[np.float32]` 등 dtype 명시 (`import numpy.typing as npt`) |
| ESLint | `rules: { "@typescript-eslint/no-explicit-any": "error" }` |

## 문서 갱신 (같은 스펙 안에서)
- `docs/erd.md`, `docs/contracts/domains/*.md`, CONTRIBUTING.md 4장 — `api/models.py`·`api/database.py` 경로 표기.
- Planned 스펙(006~016)의 contract.md·tasks.md에 있는 같은 경로 표기와 상태 문자열 표기를 새 경로·enum으로.
