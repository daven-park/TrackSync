# 096 기능 계약

1~5절은 **확정**이며 T1~T4의 기준이다. 시간·집계 정의는 [092 contract.md](../092-segmentation-evaluation/contract.md) 1~3절을 그대로 쓴다.
이 스펙은 API 응답·DB 모델·마이그레이션·파이프라인·프런트엔드·의존성을 바꾸지 않는다. 새 파일은 아래 모듈 하나와 테스트뿐이다.

모듈: `src/setlister/pipeline/segment_audit.py`(순수 Python + 표준 `sqlite3`·`hashlib`·`json`·`argparse`).
`setlister.ingest`·`setlister.api`·`subprocess`·`socket`·`urllib`·`httpx`·`shutil`·`numpy`를 import하지 않는다.
`setlister.db.models`(열거형)와 `setlister.segmentation.coverage`·`setlister.segmentation.spans`만 import한다. `setlister.db.database`는 쓰지 않는다.

## 1. 읽기 전용 열기 (R1~R3)

```python
class AuditInputError(Exception): ...           # 입력 거부. 메시지는 f"{path.name}: {사유}"뿐(절대 경로 없음)

READABLE_COLUMNS: Mapping[str, frozenset[str]] = {
    "sources": frozenset({"id", "status", "platform", "duration_seconds", "created_at", "updated_at"}),
    "chunks": frozenset({"source_id", "chunk_index", "status", "attempt_count", "start_time", "end_time"}),
    "segments": frozenset({"id", "source_id", "chunk_index", "start_time", "end_time", "label", "confidence", "model"}),
    "source_loudness": frozenset({"source_id", "values"}),
    "sqlite_master": frozenset({"type", "name", "sql"}),
    "sqlite_schema": frozenset({"type", "name", "sql"}),
}
READABLE_FUNCTIONS = frozenset({"json_valid", "json_type", "json_array_length", "CURRENT_TIMESTAMP"})

def open_readonly(path: Path) -> sqlite3.Connection
```

`open_readonly` 순서(바꾸지 않는다). `name = path.name`, `resolved = path.resolve()`. 거부는 모두 `AuditInputError(f"{name}: {사유}")`이고
`raise ... from None`으로 원인 예외(절대 경로가 들어 있을 수 있음)를 잇지 않는다. 1~5단계는 파일을 만들거나 쓰지 않고, SQLite 연결을 열지 않는다.

1. **일반 파일**: `path.is_file()`이 거짓(없음·디렉터리) → 사유 `"not a regular file"`.
2. **옆 파일**: `path`와 `resolved` 각각에 `-wal`·`-shm`·`-journal`을 붙인 경로(`Path(f"{p}{suffix}")`, 최대 6개) 중 하나라도 있다
   (`os.path.lexists`) → 사유 `"sidecar file present"`. 체크포인트되지 않은 내용이 있을 수 있는 사본이다.
3. **활성 DB**(헤더를 읽기 전에 검사한다. 활성 DB는 바이트 하나도 열지 않는다):
   - 환경 변수 `SETLISTER_DATABASE_URL`이 `sqlite:///`로 시작하고 그 경로(`?` 앞)가 있는 파일이며 `os.path.samefile(path, 그 경로)` → 사유 `"configured database"`.
   - 현재 작업 디렉터리 기준 `data/setlister.db`가 있고 `os.path.samefile(path, 그 경로)` → 사유 `"default database"`.
4. **고정 헤더만 읽기**: `with resolved.open("rb") as file: header = file.read(100)`. 이 `open`·`read`가 `OSError` → 사유 `"unreadable"`.
   `rb` 외의 모드, 100바이트를 넘는 읽기, `mmap`·잠금·`seek` 뒤 다른 위치 읽기를 하지 않는다.
5. **헤더 검사**([SQLite 파일 형식](https://sqlite.org/fileformat.html#file_format_version_numbers): 0~15바이트 서명, 18바이트 쓰기 버전, 19바이트 읽기 버전.
   1 = 롤백 저널(legacy), 2 = WAL):
   - `len(header) < 100`(빈 파일 포함) 또는 `header[:16] != b"SQLite format 3\x00"` → 사유 `"not a SQLite database header"`.
   - `header[18] == 2` 또는 `header[19] == 2` → 사유 `"WAL-mode database; make a rollback-journal backup"`(옆 파일이 없어도 거부).
   - 그 밖에 `(header[18], header[19]) != (1, 1)` → 사유 `"unsupported file format version"`.
6. `sqlite3.connect(resolved.as_uri() + "?mode=ro", uri=True)`.
7. `PRAGMA query_only = ON` 실행.
8. `connection.set_authorizer(_authorize)`. 이 뒤로는 PRAGMA를 실행하지 않는다.

6~8단계에서 예외가 나면 연결을 닫고 다시 올린다.

**왜 WAL 헤더를 거부하는가.** [SQLite WAL 문서](https://sqlite.org/wal.html#read_only_databases)대로 WAL 형식 DB는 `mode=ro`여도 `-shm`·`-wal`을 만들 수 있으면 만든다.
096-T1 시제품(SQLite 3.49.1)에서 옆 파일 없이 WAL 형식으로 저장된 사본을 이 순서로 열자 SELECT 한 번에 `audit.db-shm`·`audit.db-wal`이 생겼다(입력 SHA-256은 불변).
디렉터리 보존(AC-1)을 지키는 유일한 방법은 SQLite 연결 전에 헤더로 거부하는 것이다. 또 옆 파일 없는 WAL 파일은 체크포인트되지 않은 내용을 빠뜨린
**맨 파일 복사본**일 수 있어 받지 않는다. `immutable=1` URI는 쓰지 않는다(바뀔 수 있는 파일을 바뀌지 않는다고 속이는 것이라 결과가 틀릴 수 있다).

**입력 전제.** 입력은 운영자가 만든 **로컬의 고정된 단일 파일 사본**이다. 다른 프로세스가 쓰는 파일, 공유·네트워크 경로, 활성 DB는 대상이 아니다.
2~5단계와 6단계 사이의 경쟁(검사 뒤 파일이 바뀜)은 이 전제로 배제하며 코드는 막지 않는다.

**운영자 사본 절차(롤백 저널 형식 백업).** 원본은 바꾸지 않고, 원본과 **다른 디렉터리**에 SQLite 백업을 만든 뒤 **사본에서만** 저널 모드를 DELETE로 바꾼다.
파일 복사(`cp`·탐색기)는 쓰지 않는다. 아래는 합성 DB로 재현한 예시이며 테스트 도우미와 같은 절차다(실 DB·Dev에 쓰지 않는다).

```python
source = sqlite3.connect(src)  # src: 임시 디렉터리 A의 합성 WAL DB(헤더 18·19 = 2, 옆 파일 없음)
copy = sqlite3.connect(dst)  # dst: 임시 디렉터리 B. 아직 없음
source.backup(copy)  # 백업 직후 dst 헤더는 여전히 2·2
copy.execute("PRAGMA journal_mode=DELETE")  # 사본에서만 실행 → ('delete',), 헤더 1·1
copy.close()
source.close()
```

로컬 SQLite 3.49.1 결과: 백업 뒤 `src` SHA-256 불변·A 디렉터리 `['audit.db']`, B 디렉터리 `['audit.db']`·헤더 `(1, 1)`.
그 사본을 `mode=ro` + `query_only`로 열어 SELECT한 동안과 닫은 뒤 모두 B 디렉터리 `['audit.db']`, SHA-256 불변.
실제 운영 사본은 같은 절차를 `sqlite3` 명령줄 `.backup`으로 하고(`sqlite3 원본 ".backup 사본"` → `sqlite3 사본 "PRAGMA journal_mode=DELETE;"`),
이 작업은 Y1-Run의 총괄 승인 범위다.

`_authorize(action, arg1, arg2, db_name, trigger)`:

| action | 결과 |
| --- | --- |
| `SQLITE_SELECT` | `SQLITE_OK` |
| `SQLITE_READ` | `arg1`이 `READABLE_COLUMNS`에 있고 `arg2`가 그 집합에 있거나 빈 문자열이면 `SQLITE_OK`, 아니면 `SQLITE_DENY` |
| `SQLITE_FUNCTION` | `arg2`가 `READABLE_FUNCTIONS`에 있으면(대소문자까지 정확히 같은 문자열) `SQLITE_OK`, 아니면 `SQLITE_DENY` |
| 그 밖의 모든 action(INSERT·UPDATE·DELETE·CREATE*·DROP*·ALTER·ATTACH·DETACH·PRAGMA·TRANSACTION·`VACUUM INTO` 등) | `SQLITE_DENY` |

거부는 `sqlite3.DatabaseError`(또는 그 하위 `OperationalError`)로 나온다. 금지 열이 섞인 `SELECT * FROM sources`·`SELECT * FROM chunks`도 거부된다
(로컬 SQLite 3.49.1 시제품, 롤백 저널 형식 입력에서 확인: 고정 SQL 4개와 `sqlite_master` 조회는 통과, `chunks.audio_path`·`users.email`·`sources.title`은 거부, 입력 SHA-256 불변, 옆 파일 생성 없음). 모듈은 이 연결에 아래 2절의
고정 SQL만 실행하며 바깥에서 받은 SQL 문자열을 실행하는 공개 함수를 두지 않는다.

**`CURRENT_TIMESTAMP` 예외(T1 fix, PR #5 CI).** CI(Python 3.12.16, SQLite 3.55.0)에서 F096의 고정 SQL
`SELECT id, status, platform, duration_seconds, created_at, updated_at FROM sources`가 거부됐다. 이 버전은 `created_at`·`updated_at` 열의
`DEFAULT CURRENT_TIMESTAMP`를 열 읽기 때 권한 검사에 넘겨 `SQLITE_FUNCTION`(`arg2` 정확히 `"CURRENT_TIMESTAMP"`)을 두 번 부르고,
기존 `READABLE_FUNCTIONS`가 이를 막았다(로컬 3.49.1은 부르지 않음). 그래서 **정확한 문자열 `"CURRENT_TIMESTAMP"` 하나만** 더한다.
- 비교는 지금처럼 `arg2 in READABLE_FUNCTIONS`이다. 소문자 `"current_timestamp"`, `"CURRENT_DATE"`·`"CURRENT_TIME"`·`"datetime"`·`"now"`·`load_extension` 등
  다른 이름은 계속 `SQLITE_DENY`다. 대소문자 무시·접두 일치·`arg1`·`db_name`·`trigger`에 따른 분기를 넣지 않는다.
- `SQLITE_SELECT`·`SQLITE_READ`·그 밖의 action 규칙, `READABLE_COLUMNS`, `open_readonly` 순서, 고정 SQL, 사유 문자열은 그대로다.
- 이 함수는 쓰기·첨부·사적 열 읽기를 하지 않는다. 열 기본값은 저장된 값이 있으면 결과에 쓰이지 않으므로 읽은 값은 파일에 저장된 텍스트 그대로다.
  모듈의 고정 SQL은 `CURRENT_TIMESTAMP`를 직접 선택하지 않으며 리포트에 생성 시각을 넣지 않는다는 4절 규칙도 그대로다.

## 2. 소스 행 읽기 (R3~R5)

```python
class StoredSegment(BaseModel):            # frozen, extra="forbid"
    span: SegmentSpan
    chunk_index: int | None

class ChunkRow(BaseModel):                 # frozen, extra="forbid"
    chunk_index: int
    status: str
    attempt_count: int
    start_time: float | None
    end_time: float | None

Stage = Literal["post_merge", "pre_merge", "mixed", "empty"]

class SourceRows(BaseModel):               # frozen, extra="forbid"
    source_id: int
    status: str
    platform: str | None
    duration_seconds: float | None
    created_at: str | None                 # 저장된 텍스트 그대로
    updated_at: str | None
    stage: Stage
    models: dict[str, int]                 # 읽은 segments 행 전부(거부 행 포함)의 model별 행 수
    segments: tuple[StoredSegment, ...]    # (start_time, id) 순
    rejected: dict[str, int]               # {"invalid_span": n, "unknown_label": n}, 둘 다 항상 있음
    chunks: tuple[ChunkRow, ...]           # chunk_index 순
    loudness_length: int | None            # 행이 없거나 JSON 배열이 아니면 None
    loudness_unreadable: bool              # 행은 있는데 JSON 배열이 아님

def load_sources(connection: sqlite3.Connection, source_ids: Sequence[int] | None = None) -> list[SourceRows]
```

고정 SQL(열 이름을 나열한다. `*`를 쓰지 않는다):

```sql
SELECT id, status, platform, duration_seconds, created_at, updated_at FROM sources ORDER BY id;
SELECT id, source_id, chunk_index, start_time, end_time, label, confidence, model FROM segments ORDER BY source_id, start_time, id;
SELECT source_id, chunk_index, status, attempt_count, start_time, end_time FROM chunks ORDER BY source_id, chunk_index;
SELECT source_id, CASE WHEN json_valid("values") AND json_type("values") = 'array' THEN json_array_length("values") END FROM source_loudness;
```

- `source_ids`가 주어지면 그 id의 소스만 돌려준다(없는 id는 무시. 4절에서 따로 보고). 반환은 `source_id` 오름차순.
- 행 → `SegmentSpan(start, end, label, confidence, model)`. `label`이 `SegmentLabel` 값이 아니면 `unknown_label`, 그 밖에 `SegmentSpan` 검증이
  실패하면(`end ≤ start`, 음수 시작, 비유한, 점수 범위 밖, model 형식) `invalid_span`으로 세고 `segments`에서 뺀다.
- `stage`: 읽은 segments 행(거부 행 포함)이 없으면 `empty`, `chunk_index`가 모두 NULL이면 `post_merge`, 모두 값이 있으면 `pre_merge`, 섞이면 `mixed`.
- 위 SQL이 `sqlite3.OperationalError`(표·열 없음)를 내면 `AuditInputError("unsupported schema")`.

## 3. 소스 집계 (R4~R6)

```python
class DurationEvidence(BaseModel):         # frozen
    seconds: float | None                  # 저장 값 그대로
    status: Literal["valid", "missing", "invalid"]   # None → missing, ≤0·비유한 → invalid
    fraction: float | None                 # valid일 때 D − floor(D)
    matches_last_chunk_end: bool | None    # valid이고 청크가 있고 모든 청크 시각이 있을 때 |max(end_time) − D| ≤ 1e-9

class ChunkEvidence(BaseModel):            # frozen
    count: int
    by_status: dict[str, int]              # 키는 저장 문자열, 오름차순
    overlap_windows: tuple[tuple[float, float], ...] | None
    overlap_seconds: float | None
    failed_only_seconds: float | None

class Attribution(BaseModel):              # frozen
    cross_label_inside_overlap_seconds: float | None
    cross_label_outside_overlap_seconds: float | None
    same_label_inside_overlap_seconds: float | None
    same_label_outside_overlap_seconds: float | None

class SourceAudit(BaseModel):              # frozen
    source_id: int
    status: str
    platform: str | None
    created_at: str | None
    updated_at: str | None
    stage: Stage
    models: dict[str, int]
    segment_rows: int                      # 집계에 쓴 행 수 = len(segments)
    rejected: dict[str, int]
    duration: DurationEvidence
    coverage: SegmentCoverage
    shares: ShareComparison
    span_statistics: dict[SegmentLabel, LabelSpanStats]
    singing_score_histogram: ScoreHistogram
    chunks: ChunkEvidence
    attribution: Attribution
    loudness: LoudnessAlignment
    missing: tuple[str, ...]               # 사유 코드, 오름차순

def audit_source(rows: SourceRows) -> SourceAudit

# 공유 공개 함수 (108 총괄 D2·D3, 2026-12-23 추가. 096 값 정의는 그대로)
def failed_only_intervals(
    chunks: Sequence[ChunkRow], duration_seconds: float | None   # D는 segment_coverage가 검증한 값
) -> tuple[tuple[float, float], ...] | None                   # 서로소·시작 순·길이 양수. 청크 없음·시각 결측·D None → None
def failed_only_seconds(intervals: Sequence[tuple[float, float]]) -> float   # 길이 합, () → 0.0
def window_coverages(
    spans: Sequence[SegmentSpan], windows: Sequence[tuple[float, float]]
) -> tuple[SegmentCoverage, ...]                               # 창마다 자르고 당긴 구간의 segment_coverage
```

계산(092 함수 재사용, spans = `[s.span for s in rows.segments]`, D = `rows.duration_seconds`):

- `coverage = segment_coverage(spans, D)`, `shares = compare_shares(coverage)`, `span_statistics = span_statistics(spans)`,
  `singing_score_histogram = score_histogram([s.confidence for s in spans if s.label is SegmentLabel.SINGING])`,
  `loudness = loudness_alignment(rows.loudness_length, D)`.
- **겹침 창**: D가 valid이고 청크가 1개 이상이며 모든 청크에 `start_time`·`end_time`이 있을 때만 계산한다(아니면 `overlap_windows`·`overlap_seconds`·
  `failed_only_seconds`와 `Attribution` 네 값이 모두 None). 모든 청크 쌍 i<j의 교집합 `[max(s), min(e))` 중 길이가 양수인 것을 `[0, D)`로 자르고,
  합집합으로 합쳐(맞닿으면 합침) 시작 순으로 낸다. `overlap_seconds` = 창 길이 합.
- `failed_only_seconds` = |(`failed` 청크 범위의 합집합) − (`done` 청크 범위의 합집합)| ∩ `[0, D)`. 다른 상태 청크는 무시한다.
  `ChunkEvidence.failed_only_seconds`는 `failed_only_intervals` → `failed_only_seconds`로 계산하고, 108 어댑터도 같은 함수를 쓴다([108 contract](../108-tracking-segment-facts/contract.md) 3.1절).
- **창 안·밖 겹침**: 창 `[a, b)`마다 그 창과 겹치는 구간을 `[a, b)`로 자르고 `a`만큼 당긴 `SegmentSpan` 목록으로 `segment_coverage(…, b − a)`를 부른다. 이 창별 계산이 `window_coverages`다.
  `*_inside_overlap_seconds` = 창별 `cross_label_duplicate_seconds`(또는 `same_label_duplicate_seconds`)의 합. `*_outside_*` = coverage 전체 값 − inside.
  창이 없으면(빈 튜플) inside 0.0, outside = 전체 값.
- **해석(리포트 소비자용, 코드는 숫자만 낸다)**: 한 청크 안의 구간은 겹치지 않으므로(`frames.py:12`) 병합 전 행의 다른 라벨 겹침은 창 안에서만 생긴다.
  `post_merge`에서 `cross_label_outside`는 **병합 빈틈 메움이 만든 다른 라벨 겹침의 하한**, `cross_label_inside`는 청크 겹침과 빈틈 메움이 섞인 **미판정 몫**이다.
  `pre_merge`에서 `cross_label_outside`가 0보다 크면 가정이 깨진 것이다.
- `missing` 사유 코드(해당하는 것만, 오름차순): `chunk_times_missing`(청크 중 시각 없는 것이 있음), `chunks_missing`(청크 행 없음),
  `duration_invalid`, `duration_missing`, `loudness_missing`(음량 행 없음), `loudness_unreadable`.

## 4. 리포트와 CLI (R6, R7)

```python
REPORT_SCHEMA = "096.1"

class InputProvenance(BaseModel):          # frozen
    file_name: str                         # path.name만
    sha256: str                            # 입력 파일 바이트의 SHA-256(소문자 hex)
    size_bytes: int
    schema_sha256: str                     # sqlite_master의 (type, name, sql or "")를 type·name 순으로 "\t" 연결·"\n" 연결한 UTF-8의 SHA-256
    read_mode: Literal["sqlite mode=ro + query_only + authorizer allowlist"]

class Determinability(BaseModel):          # frozen
    from_rows: tuple[str, ...]
    needs_telemetry: tuple[str, ...]

class AuditReport(BaseModel):              # frozen
    report_schema: Literal["096.1"]
    coverage_contract: Literal["092"]
    input: InputProvenance
    source_ids: tuple[int, ...] | None     # --source-id 필터(오름차순, 중복 제거). 없으면 None
    source_ids_not_found: tuple[int, ...]
    determinability: dict[str, Determinability]   # 키 "H1", "H2", "H3", 값은 아래 DETERMINABILITY 그대로
    sources: tuple[SourceAudit, ...]

def build_report(path: Path, source_ids: Sequence[int] | None = None) -> AuditReport
def render_report(report: AuditReport) -> str
    # json.dumps(report.model_dump(mode="json"), sort_keys=True, indent=2, ensure_ascii=False) + "\n"
def main(argv: Sequence[str] | None = None) -> int
```

- `build_report`는 파일 해시를 계산한 뒤 `open_readonly`로 열고, 끝나면 연결을 닫는다(`with closing(...)`).
- CLI: `uv run --no-sync python -m setlister.pipeline.segment_audit DB [--source-id N ...] [--out PATH]`.
  `--out`이 없으면 표준 출력. `--out`이 이미 있거나 입력과 같은 파일이면 쓰지 않고 종료 코드 2. 쓰기는 `open(out, "x", encoding="utf-8", newline="\n")`.
  `AuditInputError`도 메시지(파일 이름만)를 표준 오류에 쓰고 종료 코드 2. 성공은 0. `if __name__ == "__main__":`만 `# pragma: no cover`.
- 출력에 생성 시각·절대 경로·호스트·사용자 이름·금지 열 값이 없다.

`DETERMINABILITY`(문자열 그대로 복사):

| 키 | from_rows | needs_telemetry |
| --- | --- | --- |
| H1 | `"coverage.raw_seconds and coverage.labels.*.raw of the stored rows"`, `"stage: whether the stored rows are post_merge"` | `"the aggregation query behind the handoff totals"`, `"raw seconds before merging for finished analyses"` |
| H2 | `"coverage.out_of_range_seconds"`, `"attribution.cross_label_outside_overlap_seconds as a lower bound of merge gap filling"`, `"attribution.*_inside_overlap_seconds as the undetermined share"`, `"chunks.failed_only_seconds"` | `"pre_merge coverage recorded at finalize (092 X1-A)"`, `"the split of inside-overlap time between chunk overlap and gap filling"` |
| H3 | `"loudness.actual, loudness.expected and loudness.delta"`, `"duration.fraction"`, `"duration.matches_last_chunk_end"` | `"whether duration_seconds was probed or derived from the last chunk"` |

## 5. 고정 입력 F096

테스트 도우미 `tests/segment_audit_fixture.py`의 `write_f096(path: Path) -> None`이 만든다. `make_engine(f"sqlite:///{path.as_posix()}")` →
`Base.metadata.create_all` → ORM으로 행 추가·커밋 → `engine.dispose()`. 알 수 없는 라벨 행 하나만 ORM이 막으므로 표준 `sqlite3`로 따로 넣는다(테스트 쓰기).
모든 `sources.created_at`·`updated_at` = `datetime(2026, 1, 1, 0, 0)` → 저장 텍스트 `"2026-01-01 00:00:00.000000"`. 모든 소스의 `user_id` = 7.
`users`에 id 7, google_sub `"private-sub-096"`, email `"private-096@example.invalid"`, created_at 위와 같은 한 행. 소스마다 `title="PRIVATE-TITLE-096"`, `source_url="https://example.invalid/private-096"`,
`thumbnail_url="https://example.invalid/thumb-096"`, `channel_name="PRIVATE-CHANNEL-096"`, 모든 청크 `audio_path="C:/private-096/chunk.wav"`.
모든 구간 model은 S2만 `"heuristic@0"`, 나머지 `"panns@1"`. 점수는 적힌 것 외에 None.

| 소스 | status · platform · D | segments (`chunk_index`) | chunks `[start, end)` 상태 | 음량 |
| --- | --- | --- | --- | --- |
| S1 id 1 | done · youtube · 25.4 | 092 F1 8개 전부 NULL. singing 0–5 점수 0.9, singing 8–30 점수 0.42 | 0 `[0, 15)` done, 1 `[10, 25.4)` done | `[0] * 26` |
| S2 id 2 | done · NULL · NULL | singing 0–5, talk 5–10 (NULL) | 없음 | 없음 |
| S3 id 3 | partial · upload · 20.0 | singing 0–12 점수 0.7 (NULL) | 0 `[0, 15)` done, 1 `[10, 20)` failed | 없음 |
| S4 id 4 | segmenting · youtube · 12.0 | talk 0–10 (0), singing 8–12 (1), 거부: talk 5–5 (0), 라벨 `"music"` 0–1 (1, 표준 sqlite3로 삽입) | 0 `[0, 10)` done, 1 `[8, 12.5)` done | `{"a": 1}`(배열 아님) |
| S5 id 5 | done · youtube · 10.0 | singing 0–4 (NULL), talk 4–8 (0) | 없음 | 없음 |
| S6 id 6 | failed · youtube · 30.0 | 없음 | 0 `[0, 30)` failed | 없음 |

기대값(092 함수로 계산·S1은 092 F1과 같음, `pytest.approx(abs=1e-9)`):

| 소스 | stage · models · rejected | coverage 요점 | chunks · attribution | duration · loudness · missing |
| --- | --- | --- | --- | --- |
| S1 | post_merge · `{"panns@1": 8}` · 0/0 | raw 39.0, covered 23.9, uncl 1.5, multi 6.5, cross 8.5, same 1.0, oor 5.6. exclusive singing 22.4·humming 0·bgm 1.0·talk 0.5 | windows `((10.0, 15.0),)`, overlap 5.0, failed 0.0. cross in 7.0·out 1.5, same in 1.0·out 0.0 | fraction 0.4, matches True · expected 26·actual 26·delta 0 · `()` |
| S2 | post_merge · `{"heuristic@0": 2}` · 0/0 | raw 10.0(singing 5·talk 5), 범위 의존 값 전부 None, shares legacy만 값 | count 0, 나머지 None, attribution 전부 None | status missing, fraction None, matches None · 셋 다 None · `("chunks_missing", "duration_missing", "loudness_missing")` |
| S3 | post_merge · `{"panns@1": 1}` · 0/0 | raw 12.0, covered 12.0, uncl 8.0, cross 0.0 | windows `((10.0, 15.0),)`, overlap 5.0, failed 5.0. 네 값 0.0 | fraction 0.0, matches True · expected 20·actual None·delta None · `("loudness_missing",)` |
| S4 | pre_merge · `{"panns@1": 4}` · invalid_span 1·unknown_label 1 | raw 14.0, covered 12.0, uncl 0.0, multi 2.0, cross 2.0. exclusive talk 8.0·singing 4.0 | windows `((8.0, 10.0),)`, overlap 2.0, failed 0.0. cross in 2.0·out 0.0, same 0.0·0.0 | fraction 0.0, matches False · expected 12·actual None · `("loudness_unreadable",)` |
| S5 | mixed · `{"panns@1": 2}` · 0/0 | raw 8.0, covered 8.0, uncl 2.0 | count 0, 나머지 None | fraction 0.0, matches None · expected 10 · `("chunks_missing", "loudness_missing")` |
| S6 | empty · `{}` · 0/0 | raw 0.0, covered 0.0, uncl 30.0, legacy None | windows `()`, overlap 0.0, failed 30.0. 네 값 0.0 | fraction 0.0, matches True · expected 30 · `("loudness_missing",)` |

S1 히스토그램 counts는 8번 칸 1(0.42)·18번 칸 1(0.9), missing 0. S3은 14번 칸 1(0.7). S4·S5·S6 singing 점수는 None만 있거나 없다(S4·S5 missing 1, S6 0).

## 6. 공용 파일 — 이 스펙에서 편집하지 않음

| 파일 | 이유 |
| --- | --- |
| `src/setlister/segmentation/coverage.py`, `spans.py`, `store.py` | 092 Done. import만 |
| `src/setlister/db/models.py`, `database.py`, 마이그레이션 | 스키마 변경 없음. 테스트 도우미만 `make_engine`·`Base`를 쓴다 |
| `src/setlister/ingest/pipeline.py` | A 소유(Y2-A) |
| `frontend/**`, `src/setlister/api/**` | B/C·총괄 소유(Y3-BC) |
| `specs/README.md`, `docs/contracts/**` | 총괄(Y4-Doc) |
| `pyproject.toml`, `uv.lock` | 새 의존성 없음 |
