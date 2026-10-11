# 개발 컨벤션

이 문서는 setlister 코드베이스에 기능을 추가할 때 지켜야 할 규칙을 정리한다. 전체 제품
설계는 [DESIGN.md](DESIGN.md), 현재 구현 상태는 [README.md](README.md) 참고.

## 1. 개발 환경 설정

```bash
uv sync --all-groups     # 런타임 + 개발 + ML(`ml` 그룹: librosa, numpy) 의존성 설치
uv run pre-commit install  # 커밋 전 자동 검증 훅 등록 (최초 1회)
```

이후 커밋할 때마다 `ruff format` → `ruff check --fix` → `mypy` → `pytest`가 자동으로 돈다.
훅이 실패하면 커밋이 막힌다 — 임의로 `--no-verify`로 우회하지 말고 원인을 고칠 것.

## 2. 검증 도구

| 도구 | 역할 | 수동 실행 |
|---|---|---|
| `ruff format` | 코드 포매팅 | `uv run ruff format .` |
| `ruff check` | 린팅 (import 정렬, pyflakes, pyupgrade, bugbear, `Any` 금지 `ANN401`·`TID251` 등) | `uv run ruff check .` |
| `mypy` | 정적 타입 검사 (`strict = true`) | `uv run mypy` |
| `pytest` | 테스트 (unit+integration, 라인+브랜치 커버리지 100% 게이트 포함) | `uv run pytest` |

네 가지 모두 `.github/workflows/ci.yml`에서 push/PR마다 자동 실행된다. 로컬에서
pre-commit 훅을 통과했다면 CI도 통과해야 정상이다. `uv run pytest`는 기본으로
100% 미만이면 실패한다 — 테스트 티어/커버리지 정책 전체는 5장 참고.

## 3. 코드 스타일

- **타입 힌트 필수**. `mypy`가 `strict`로 강제한다. 서드파티 오디오
  라이브러리(librosa, soundfile)처럼 타입 스텁이 없는 경우만 `pyproject.toml`의
  `[[tool.mypy.overrides]]`에 예외로 등록한다.
- **`from __future__ import annotations`** 를 모든 모듈 상단에 둔다 (`str | None`
  같은 최신 타입 문법을 3.12 미만 런타임에서도 안전하게 쓰기 위함 — 지금은 3.12
  고정이라 필수는 아니지만 통일성을 위해 유지).
- **데이터 모델은 pydantic `BaseModel`로 표현**한다 (`catalog/models.py`,
  `pipeline/evaluate.py`의 `EvalResult` 참고). `frozen=True` + `extra="forbid"`가
  기본값 — 불변으로 두고, 모르는 필드가 섞여 들어오면 조용히 무시하지 않고
  에러를 낸다. mypy는 코드가 *선언한* 타입만 정적으로 검사할 뿐, CSV/JSON처럼
  외부에서 들어오는 *실제 값*이 그 타입과 맞는지는 런타임에 아무도 확인하지
  않는다 — pydantic이 그 자리를 채운다. 외부 데이터(CSV row, JSON record, OAuth
  응답 등)를 모델에 넣을 때는 필드를 하나씩 꺼내 옮기지 말고 `Model(**raw_dict)`
  또는 `Model.model_validate(raw)`로 통째로 검증한다 (`catalog/seed_catalog.py`,
  `api/auth.py`의 `parse_google_profile` 참고) — 그래야 어떤 필드가 왜 잘못됐는지
  pydantic이 구체적으로 알려준다. 로직 없는 순수 내부 계산 결과처럼 외부 데이터와
  무관한 경우에만 stdlib `@dataclass`를 써도 된다.
- **교체 지점의 인터페이스는 `typing.Protocol`**(구조적 타입)로 정의한다 — 상속 없이 함수·클래스 모두
  만족시킬 수 있고, 프로세스 경계를 넘는 모듈 최상위 함수에도 맞는다. 구현체끼리 **공유 코드**가 있을 때만
  `abc.ABC` + 추상 메서드를 쓴다 (`features/base.py`의 `FeatureExtractor`). 기준은 3.1.
- **주석/docstring은 "왜"가 비자명할 때만** 남긴다. 코드가 "무엇을" 하는지는 이름으로
  드러나야 한다. 모듈 docstring은 그 컴포넌트를 다른 방식으로 오해하기 쉬운 지점
  (예: 합성 데이터인지 실제 오디오인지, 어떤 한계가 있는지)을 짚을 때만 작성한다 —
  `features/synthetic.py`, `features/chroma.py` 참고.
- **줄 길이 110자**, 나머지 포맷은 `ruff format`이 강제하므로 수동으로 맞추지 않는다.
- **테스트 프레임워크가 못 다루는 부분은 얇은 래퍼로 분리한다.** CLI
  스크립트의 `main()`, 백그라운드 작업의 세션 배선, `async` 서버 컴포넌트처럼
  "프레임워크 접착 코드"와 "실제 로직"이 섞이면 테스트가 힘들어진다 — 로직을
  순수 함수/동기 컴포넌트로 뽑고, 얇게 남은 래퍼만 프레임워크 경계로 남긴다.
  예: `pipeline/evaluate.py`의 `main()` vs `evaluate()`, `api/seed.py`의
  `main()` vs `seed()`, `ingest/pipeline.py`의 `run_youtube_job`(세션 배선)
  vs `process_youtube_job`(핵심 로직, `Session`을 인자로 받아 테스트 쉬움),
  프론트엔드의 async 서버 컴포넌트(데이터 fetch 래퍼) vs 그 안에서 뽑아낸 동기 컴포넌트·fetch 함수(테스트함).
- **에러 메시지는 구체적 식별자 + 이유를 담는다.** `"실패했습니다"`처럼 뭉뚱그리지
  않고, 어떤 대상이 왜 실패했는지 f-string으로 박아 넣는다 — 로그만 보고
  원인을 좁힐 수 있어야 한다. 예: `f"no source_path set for performance
  {performance.performance_id!r}"`, `f"ffmpeg failed on chunk {index} of
  {video_path!r}: {result.stderr.strip()}"`. 재시도 가능한 실패(네트워크 등)와
  재시도해도 똑같이 실패하는 것(손상된 입력, 잘못된 인자)을 구분할 수 있게
  메시지를 쓴다 — 5.4의 mock 테스트가 정확히 이 구분을 검증한다.

### 3.1 설계 원칙 — 객체 지향 · SOLID · 모델 확장성 · 타입

한 줄 요약: **실제로 바뀔 곳에만 경계를 두고, 그 경계는 타입으로 못 박는다.** 확장성은 미리 만든 추상화의
개수가 아니라 "바꿀 때 고칠 파일의 개수"로 잰다.

**객체 지향 — 무엇을 클래스로 만드나**
- 상태와 불변식을 함께 지키는 것은 클래스 (`index/vector_store.py`의 `VectorStore`: 벡터와 id 목록의 길이가
  항상 같다). 상태 없는 변환은 모듈 함수 (`ingest/ffmpeg.py`의 `extract_and_chunk`).
- 데이터는 불변 값 객체 — pydantic `BaseModel(frozen=True)` 또는 `@dataclass(frozen=True)` (3장).
- 도메인 상태값·분류값은 `enum.StrEnum`으로 한 곳에 정의한다. `"segmenting"`, `"done"` 같은 문자열 리터럴을
  여러 파일에 흩뿌리지 않는다 — 오타를 mypy가 잡을 수 있어야 한다.

**SOLID — 이 저장소에서의 적용 기준**

| 원칙 | 여기서 뜻하는 것 | 예 |
|---|---|---|
| S 단일 책임 | 모듈·클래스 하나 = 바뀌는 이유 하나. 라우터는 HTTP ↔ 도메인 변환만, 도메인 규칙은 도메인 패키지에 | `ffmpeg.py`(오디오 변환) / `youtube.py`(다운로드) / `pipeline.py`(작업 상태 흐름) |
| O 개방-폐쇄 | 새 모델·처리기·백엔드는 기존 코드를 고치지 않고 **끼운다** | `ChunkProcessor`, `FeatureExtractor` |
| L 리스코프 치환 | 구현체를 바꿔도 호출자가 분기하지 않는다. 같은 입력·출력·예외 계약을 지킨다. `isinstance`로 구현체를 가르는 코드 금지 | 스텁 처리기 ↔ 구간 분류기 |
| I 인터페이스 분리 | Protocol은 호출자가 실제로 쓰는 메서드만 담는다. 큰 인터페이스 하나보다 작은 것 여럿 | |
| D 의존성 역전 | 의존 방향은 `api → 도메인(ingest·features·index) → db·외부 어댑터`. 도메인은 FastAPI·`setlister.api`를 import하지 않는다. 구체 구현은 진입점(`run_*_job`, lifespan, CLI `main`)에서 골라 넣는다 | |

- **단, 구현이 하나뿐인 추상화는 만들지 않는다** — 인터페이스·팩토리·DI 컨테이너·설정 항목은 두 번째 구현이
  실제로 생길 때 만든다 (YAGNI). 예외는 **ML 모델 자리**: 017~021에서 교체가 예정돼 있으므로 처음부터
  Protocol 뒤에 둔다.

**모델 확장성 (ML/DL)**
- 모델은 Protocol 뒤에 둔다. 입력은 wav 경로 또는 `npt.NDArray[np.float32]`, 출력은 불변 결과 타입
  (라벨은 `StrEnum`, 시각은 원본 영상 기준 초 `float`, 신뢰도는 0~1 `float`). 결과에 **모델 이름·버전**을
  남겨 같은 입력의 결과를 재현·비교할 수 있게 한다.
- 모델 교체는 진입점에서 어떤 구현을 넣느냐만 바꾸는 일이어야 한다. 파이프라인·저장·재처리 코드는 그대로.
- 모델이 쓰는 무거운 라이브러리(librosa, torch 등)는 의존성 그룹 `ml`에 두고, import는 그 구현 모듈 안에서만
  한다. **API 서버와 수집 파이프라인은 ML 라이브러리 없이 import돼야 한다.**
- 프로세스 풀을 거치므로 처리기는 피클 가능한 모듈 최상위 함수(또는 피클 가능한 객체)여야 하고, 결과도
  피클 가능해야 한다 (`ingest/orchestrator.py`).

**타입 — 애매한 타입 금지**
- Python: mypy **strict**. `typing.Any`는 쓰지 않는다 — ruff `ANN401`(인자·반환의 `Any`)과 `TID251`(`typing.Any`
  import 금지)이 막는다. `object`로 우회하거나 `# type: ignore`로 덮지 않는다.
- 맨 컬렉션 금지: `dict` → `dict[str, int]`, `list` → `list[ChunkRecord]`. numpy 배열은 dtype까지
  (`npt.NDArray[np.float32]`), 맨 `np.ndarray` 금지.
- 외부에서 들어오는 값(JSON, CSV, subprocess 출력, 타입 스텁 없는 라이브러리의 반환값)은 **경계에서 바로**
  pydantic 모델·`TypedDict`로 검증해 좁힌다. `cast()`는 런타임 검증 직후에만, 이유 주석과 함께.
- 타입 스텁 없는 서드파티는 `[[tool.mypy.overrides]]`에 등록하고, 그 반환값은 우리 코드로 들어오는 즉시
  구체 타입으로 바꾼다 (`Any`가 안으로 번지지 않게).
- TypeScript: `strict`. `any` 금지(`@typescript-eslint/no-explicit-any`: error). `as` 단언은 런타임 검증 뒤에만,
  API 응답은 타입 가드로 좁힌다. `@ts-ignore` 금지 — 꼭 필요하면 `@ts-expect-error` + 사유.

**커버리지 100%는 설계 원칙과 같이 간다.** 모든 기능은 라인·브랜치 100%(프론트엔드는 함수·구문까지) 테스트로
덮는다 — 5.3. 경계를 Protocol과 작은 함수로 나누는 이유 중 하나가 바로 각 분기를 따로 테스트할 수 있게 하는 것이다.

## 4. 프로젝트 구조 컨벤션

```
src/setlister/
  catalog/    # 곡/퍼포먼스 데이터 모델, 카탈로그 적재
  features/   # FeatureExtractor 구현체 (오디오/사전추출특징 -> 임베딩)
  index/      # 임베딩 저장 및 검색 (VectorStore)
  pipeline/   # 위 컴포넌트들을 엮는 CLI/오케스트레이션 스크립트
  db/         # SQLAlchemy 연결(database.py)과 ORM 모델·상태 enum(models.py)
  ingest/     # 영상 수집·청크 처리 (db에 의존, api를 import하지 않는다)
  segmentation/ # 구간 분류 결과(SegmentSpan)와 모델과 무관한 규칙: 오프셋·병합·후보 (ML 모델 자리는 ingest의 처리기)
  tracklist/  # 트랙 목록 규칙과 후보 트랙 (db·segmentation에 의존, api를 import하지 않는다)
  api/        # FastAPI 서버 (라우터, 스키마, 인증) -- 위 계층들을 웹으로 노출
frontend/     # Next.js 앱 (App Router). api/ 서버를 서버 컴포넌트에서 fetch
```

- 새 기능은 이 계층 중 어디에 속하는지 먼저 정하고 그 안에 추가한다. 계층을
  넘나드는 의존성은 `pipeline/`이나 `api/`에서만 조립한다 (예: `features`가
  `pipeline`이나 `api`를 import하지 않는다).
- 새 `FeatureExtractor` 구현체를 추가할 때는 `features/base.py`의 `FeatureExtractor`
  를 상속하고, docstring에 "무엇을 근사/대체하는 스텁인지, 실제 한계가 무엇인지"를
  명시한다 (합성 데이터 vs 실제 오디오 베이스라인 vs 프로덕션 모델을 항상 구분).
- CLI 스크립트는 `argparse` + `main()` + `if __name__ == "__main__":` 패턴을
  따른다 (`pipeline/evaluate.py`, `pipeline/build_reference_db.py` 참고).
- **`api/`는 지금 SQLite + FastAPI `BackgroundTasks` 수준으로 가볍게 유지한다.**
  Postgres/Redis/Celery(DESIGN.md 원래 아키텍처)는 실제로 큐에 넣을 만한 무거운
  비동기 작업(구간 분류/곡 인식, DESIGN.md 6장 M3~M4)이 연결되기 전까지는
  들이지 않는다 -- 지금 들이면 검증할 실 작업 없이 인프라만 늘어난다.
- 프론트엔드는 **인증이 필요 없는 공개 데이터는 서버 컴포넌트에서 백엔드를 직접
  fetch**하는 걸 기본으로 한다 (지금 화면 중 이런 것은 없다 — 홈은 009부터 클라이언트
  컴포넌트 `SubmitPanel`을 품은 동기 서버 컴포넌트다). Next.js 서버
  프로세스가 FastAPI에 직접 요청하므로 브라우저발 CORS 제약을 받지 않는다.
  **로그인 이후의 인증된 요청은 클라이언트 컴포넌트에서 `fetch(..., { credentials:
  "include" })`로 직접 호출**한다 (`frontend/src/app/login/page.tsx` 참고) --
  세션이 브라우저 쿠키로 관리되므로 서버 컴포넌트의 서버-서버 fetch로는 쿠키가
  전달되지 않는다. 이 경계(공개=서버 컴포넌트, 인증됨=클라이언트 컴포넌트)를
  넘는 새 상호작용이 생기기 전까지는 그 외의 곳에 `'use client'`를 앞당겨
  도입하지 않는다.
- **화면은 [DESIGN.md 11장](DESIGN.md#11-ui-설계)과 [docs/design/](docs/design/)의 토큰을 따른다.**
  색은 `globals.css`에 정의한 토큰(CSS 변수 / Tailwind 테마 클래스)으로만 쓰고 hex 값을 컴포넌트에
  직접 쓰지 않는다 — 다크/라이트 전환이 토큰 값 교체만으로 되게 하기 위함. 타임스탬프와 수치는
  JetBrains Mono + `tabular-nums` (2026-10-11 014에서 갱신: 모노는 트랙 행의 시각·댓글 미리보기에만. 헤더 메타 줄 같은 한글이 섞인 수치 줄은 본문 폰트 + `tabular-nums`). 11장의 "MVP에 포함" 열에 없는 와이어프레임 요소는 만들지 않고,
  와이어프레임의 예시 수치(정확도·사용자 수 등)는 화면에 쓰지 않는다.

### 4.1 API 엔드포인트 컨벤션

- **리소스 하나당 라우터 파일 하나**: `api/routers/<리소스>.py`에 만들고
  `api/main.py`에서 `app.include_router(...)`로 등록한다 (`routers/songs.py`,
  `routers/auth.py`, `routers/jobs.py` 참고). 새 리소스를 추가할 때마다
  이 두 곳(라우터 파일 + main.py 등록)을 같이 고친다.
- **응답은 항상 `api/schemas.py`의 pydantic 모델을 `response_model=`로
  선언**한다 — 라우터 함수가 dict를 직접 반환하지 않는다. 외부 REST 계약이
  camelCase를 요구하면(`jobId` 등) `Field(alias="jobId")` +
  `model_config = ConfigDict(populate_by_name=True)`로 맞추고, 생성할 때는
  **alias 쪽 키워드로 생성자를 호출**한다 (`JobCreatedOut(jobId=...)`) —
  `populate_by_name=True`가 있어도 mypy는 alias 시그니처만 인정한다
  (`routers/jobs.py`에서 실제로 이 반대로 했다가 mypy가 잡아낸 사례 있음).
- **상태 코드는 의미로 고른다**: 새 리소스 생성(비동기 작업 포함) `202`,
  인증 안 됨 `401`, 요청 자체는 맞지만 정책상 거부(용량 초과 등) `413`,
  존재하지 않는 리소스 조회 `404`. 임의로 `200`/`400`으로 뭉뚱그리지 않는다.
- **백그라운드 작업은 자기 세션을 직접 연다.** `BackgroundTasks`로 넘기는
  함수는 요청이 끝난 뒤에 실행되므로 `Depends(get_db)`(요청 스코프)를 못
  쓴다. 대신 두 계층으로 쪼갠다 — `Session`을 인자로 받는 테스트하기 쉬운
  핵심 함수(예: `process_youtube_job`)와, `SessionLocal()`로 세션을 직접
  열어 그 핵심 함수를 호출하는 얇은 래퍼(`run_youtube_job`). `BackgroundTasks.
  add_task(...)`에는 후자를 넘긴다 (`ingest/pipeline.py` 참고).
- **`Source`/`Chunk`의 상태값은 `db/models.py`의 `SourceStatus`·`ChunkStatus`·`Platform`
  (`StrEnum`)이 유일한 정답이다.** 코드에서는 문자열 리터럴 대신 항상 enum 멤버를 쓴다 (mypy가
  오타를 잡는다). DB에는 아래 값이 그대로 문자열로 저장된다 (DESIGN.md 7장 근거).

  | 대상 | 값 |
  |---|---|
  | `Source.status` | `queued` → `downloading` → `extracting_audio` → `segmenting` → `done` \| `partial` \| `failed` |
  | `Chunk.status` | `pending` → `processing` → `done` \| `failed` |

### 로컬 개발 서버 실행

```bash
cp .env.example .env   # 최초 1회: SETLISTER_JWT_SECRET(필수)·GOOGLE_CLIENT_ID 등 채워넣기 (.env.example 참고)

uv run python -m setlister.api.seed          # 최초 1회: SQLite에 카탈로그 적재
uv run uvicorn setlister.api.main:app --reload --port 8000 --env-file .env
pnpm --dir frontend dev                        # http://localhost:3000
```

Google 로그인을 로컬에서 실제로 테스트하려면 [Google Cloud Console](https://console.cloud.google.com/)에서
OAuth 클라이언트를 만들고, 리다이렉트 URI로 `http://localhost:8000/auth/google/callback`을
등록해야 한다. `SETLISTER_JWT_SECRET`은 필수다 — 없거나 32바이트 미만이면 서버가 시작을 거부한다
(`openssl rand -hex 32`로 만든다). Google 값이 비어 있으면 서버는 뜨지만 Google 로그인은 동작하지 않는다.

## 5. 테스트 컨벤션

- 테스트는 `tests/`에 `test_<모듈명>.py`로 둔다. 소스 트리 구조를 그대로
  따라가지 않아도 되지만, 파일 하나가 검증하는 대상은 명확해야 한다.
- 테스트 함수명은 **행동을 서술하는 문장**으로 짓는다
  (`test_identical_audio_scores_near_one`처럼) — `test_1`, `test_extract` 같은
  이름은 지양한다.
- 저작권이 있는 실제 음원을 테스트 픽스처로 커밋하지 않는다. 오디오가 필요한
  테스트는 `tests/test_chroma.py`처럼 합성 신호(사인파 등)를 그 자리에서
  생성해서 쓴다.
- 새 `FeatureExtractor`나 `VectorStore` 백엔드를 추가하면, 최소한 다음을
  검증하는 테스트를 함께 추가한다.
  1. 정상 입력에서 기대한 shape/정규화 상태의 벡터가 나오는가
  2. 같은 대상을 비교하면 유사도가 높고, 명백히 다른 대상은 낮게 나오는가
     (`evaluate.py`의 top-1/top-5, `test_chroma.py`의 동일곡/이조/다른음 비교
     패턴을 따른다)

### 5.1 TDD 워크플로우 — 기능 구현보다 테스트를 먼저 쓴다

새 기능이나 버그 수정은 항상 이 순서로 진행한다. 순서를 건너뛰지 않는다.

0. **기능 작업은 SDD 흐름으로 한다** — 스펙 정의 → 태스크 정의 → 구현 → 검증 ([specs/README.md](specs/README.md),
   `sdd` 스킬이 자동으로 이어서 실행). 이 절의 1~6번은 그 중 "구현" 단계에서 **태스크 하나**에 적용한다.
   태스크는 스펙의 `tasks.md`에서 위에서부터 하나씩 고른다. 태스크 하나 = 한 문장 동작 하나 = 테스트 함수
   1~2개 = 소스 파일 1~2개 = 커밋 1개다. 진행 중에 선행 작업이 필요하다고 드러나면 **그 자리에서 멈추고**
   새 태스크를 현재 태스크 앞에 추가한 뒤, 그것부터 이 절차대로 끝내고(커밋까지) 돌아온다. 현재 태스크 안에서
   범위를 넓히지 않는다. 구현이 계약(`contract.md`, `docs/contracts/`)과 달라져야 하면 계약을 먼저 고친다.
1. **테스트 파일을 만들기 전에 5.2 표를 보고 티어(unit/integration/e2e)를
   먼저 정한다.** 애매하면 표의 판단 기준(외부 I/O 유무, `TestClient` 사용
   여부)으로 판단하고, 그래도 표와 실제로 하려는 것이 안 맞으면 **코드를
   쓰기 전에 표부터 고친다** (문서와 실제 관행이 어긋난 채로 진행하지
   않는다).
2. 정한 티어를 파일 최상단에 `pytestmark = pytest.mark.<티어>`로 명시하고,
   실패하는 테스트를 작성한다 (대상 코드가 아직 없거나 의도한 대로 동작하지
   않아 red 상태여야 한다).
3. 그 테스트를 통과시키는 최소한의 구현을 한다.
4. 필요하면 테스트를 그린으로 유지한 채 리팩터링한다.
5. **클래스/모듈 하나를 마칠 때마다** — 전체 스위트가 아니라 최소한 해당 대상의
   테스트를 실행해 통과를 확인하고(`uv run pytest tests/test_<모듈>.py -v`),
   그 다음 클래스/모듈로 넘어간다. 여러 개를 한꺼번에 짜놓고 나중에 몰아서
   돌리지 않는다. 이 실행 시점에 `tests/conftest.py`의 수집 훅이 1번에서
   정한 티어 표기가 실제로 있는지, `TestClient`를 쓰면서 `unit`으로만
   마킹하지 않았는지 자동으로 검사한다 — 위반이면 이 단계에서 막히므로
   6번으로 못 넘어간다.
6. 통과했을 때만 다음 클래스/모듈 또는 다음 태스크로 넘어간다.

### 5.2 테스트 티어와 고정 실행 순서

| 티어 | 마커 | 특징 | 예시 |
|---|---|---|---|
| Unit | `pytestmark = pytest.mark.unit` | 외부 I/O 없음(tmp 파일, in-memory SQLite 제외) — 실제 네트워크/서브프로세스/파일 기반 DB 없음 | `test_vector_store.py`, `test_ingestion_models.py`, `test_resume.py` |
| Integration | `pytestmark = pytest.mark.integration` | FastAPI `TestClient`처럼 여러 컴포넌트(HTTP 라우팅+ORM+인증 등)가 함께 동작 | `test_auth.py`, `test_startup_recovery.py` |
| E2E | `pytestmark = pytest.mark.e2e` | 실제로 띄운 프로세스/서버를 진짜 네트워크로 두드림 | `test_e2e_server.py` |

**in-memory SQLite(`sqlite:///:memory:`)는 unit으로 친다.** 실제 파일 I/O나
네트워크가 없는 순수 메모리 연산이기 때문 — `Session`을 직접 만들어 SQLAlchemy
쿼리만 검증하는 테스트는 DB가 등장해도 unit이다. `TestClient`가 개입해서
HTTP 라우팅·의존성 주입·인증까지 함께 검증하는 순간부터 integration으로
분류한다. (이 구분이 ING-6(옛 Task 6)에서 한 번 어긋났었다 — ING-1에서 이미
이 기준으로 분류해놓고 문서에는 안 적어서, ING-6 계획에 "integration"이라고
잘못 적혀 있었다. 이제 여기 적었으니 다음부터는 이 표가 기준이다.)

5.1의 5번이 이 표를 지키는지 실제로 검사하는 지점이다. 검사 자체는
`tests/conftest.py`의 `pytest_collection_modifyitems` 훅이 하고, 그 훅이
정말로 (1) 마커 없는 파일과 (2) `TestClient`를 쓰면서 `unit`으로만 마킹된
파일을 막는지는 `tests/test_test_tier_enforcement.py`가 pytest의
`pytester` 픽스처로 검증한다.

이 훅이 필요했던 이유: `test_api_songs.py`가 티어 체계 도입 전에 만들어져
새 규칙을 소급 적용받지 못하고 마커 없이 남아 있었다(이 문서를 쓰는
도중 발견해 고쳤다). 새 검증 규칙을 도입할 때 "기존 파일에도 적용됐는지"를
사람이 따로 기억해서 확인하는 대신, 5.1의 순서 안에 검사 지점을 박아둔다.

세션이 바뀌어도 **항상 같은 순서**로 실행한다 (`test-pipeline` 스킬이 이 순서를 그대로 실행한다):

```bash
uv run ruff check .                        # 1. 린트
uv run ruff format --check .               # 2. 포맷
uv run mypy                                # 3. 타입 체크
uv run pytest -m unit --no-cov -v          # 4. 유닛
uv run pytest -m integration --no-cov -v   # 5. 통합
uv run pytest -q                           # 6. 유닛+통합 전체, 100% 커버리지 게이트 (기본 pytest 실행)
uv run pytest -m e2e --no-cov -v           # 7. e2e (느리고 실서버 필요 -- 항상 마지막)
```

### 5.3 커버리지 정책 — 라인 100% + 브랜치 100%

- **모든 기능 구현·버그 수정·리팩터링은 커버리지 100%를 유지한 채로만 커밋한다.** 백엔드는 라인·브랜치,
  프론트엔드는 라인·브랜치·함수·구문 전부 100%. 미달이면 그 태스크는 끝나지 않은 것이다 — 기준을 낮추거나
  제외 주석으로 메우지 않고, 빠진 분기의 테스트를 쓴다. 리팩터링은 기존 테스트가 동작을 고정한 상태에서 하고,
  새로 생긴 분기는 같은 커밋에서 테스트한다.
- `pyproject.toml`의 `addopts`가 `--cov-fail-under=100`을 기본 `pytest` 실행에
  강제한다. 브랜치 커버리지도 켜져 있으므로(`branch = true`) `if/else` 양쪽을
  모두 테스트해야 한다.
- 리포트는 파일(모듈) 단위로 라인/브랜치 수치가 나온다(`--cov-report=term-missing`).
  이 프로젝트는 파일당 클래스/함수가 적어 사실상 클래스별 수치로 봐도 된다.
- **100%를 숫자 맞추기로 채우지 않는다.** 트리비얼한 getter 테스트 대신, 실제
  분기(에러 케이스, 0/None 같은 경계값)를 검증하는 테스트를 쓴다.
- 예외적으로 제외 가능한 경우: `if __name__ == "__main__":` 가드 라인, 추상
  메서드 스텁 본문(`# pragma: no cover` 명시) — 그 외에는 남용하지 않는다.

### 5.4 외부 의존성(OAuth/네트워크/서브프로세스) 테스트 전략

실제 네트워크 호출이나 서브프로세스 실행 자체는 목(mock)으로 대체하고, "그
결과를 받아 우리 코드가 무엇을 하는가"를 검증한다. 실제 외부 서비스를 두드리는
건 e2e 티어의 역할이지 unit/integration의 역할이 아니다.

예: Google OAuth 콜백(`routers/auth.py`)은
`unittest.mock.patch.object(oauth.google, "authorize_access_token", new=AsyncMock(return_value=...))`
로 authlib의 실제 네트워크 호출을 대체하고, 그 뒤 로직(신규/기존 사용자 분기,
세션 쿠키 발급)만 검증한다(`tests/test_auth.py` 참고). 나중에 ffmpeg/yt-dlp를
붙일 때도 같은 패턴을 따른다 — `subprocess.run`을 패치해서 "우리가 올바른
인자로 호출했는가, 실패를 올바르게 처리하는가"를 검증하고, 실제 바이너리
동작 자체는 e2e에서만 검증한다.

### 5.5 테스트 결과 보고 방식 (필수)

테스트를 실행한 뒤 "100% 달성", "테스트 통과"처럼 요약 문장만 남기지 않는다.
**항상 실제 실행 결과 — `N passed`, 파일별 `Stmts/Miss/Branch/BrPart/Cover`
표 — 를 그대로 포함해서 보고한다.** 요약 문장은 표 뒤에 덧붙이는 건 괜찮지만
표를 대체할 수는 없다.

### 5.6 프론트엔드 테스트 (Vitest + React Testing Library)

백엔드와 동일하게 프론트엔드도 100% 라인/브랜치/함수/구문 커버리지를
강제한다 (`frontend/vitest.config.mts`의 `coverage.thresholds`). `pnpm test`
가 이 게이트를 실행하고, `pnpm typecheck`(`tsc --noEmit`)가 타입 오류를
따로 잡는다 — 둘 다 CI의 `frontend` 잡에 있다.

- 테스트는 `*.test.tsx`로 대상 컴포넌트/함수와 같은 디렉터리에 둔다
  (`src/app/page.test.tsx`, `src/app/login/page.test.tsx` 참고).
- **`async` 서버 컴포넌트는 Vitest/RTL로 테스트하지 않는다** — Next.js 공식
  문서가 명시적으로 미지원이라고 밝히고 있다 (`node_modules/next/dist/docs/
  01-app/02-guides/testing/vitest.md`). 대신 그 컴포넌트에서 실제 로직(데이터
  fetch, 렌더링할 마크업)을 동기 함수/컴포넌트로 뽑아내 그것만 테스트하고,
  얇게 남은 `async` 래퍼는 `/* v8 ignore start */.../* v8 ignore stop */`로
  커버리지에서 제외하고 e2e가 검증한다 (그런 컴포넌트가 새로 생길 때의 규칙 — 009 이후 현재는 없다). 마찬가지로 루트 `layout.tsx`의 `<html>/<body>` 래퍼도 RTL이
  중첩 렌더링을 못 해서 제외 대상이다 — 실제 내용(`src/components/`의 `Sidebar`·`Topbar`)만 분리해 테스트한다.
- `next/font/google` 같은 Next.js 빌드 타임 로더는 Vitest 환경에서 실제
  함수가 아니므로 `vi.mock("next/font/google", ...)`로 목 처리한다
  (`src/app/layout.test.tsx` 참고).
- `@testing-library/react`는 테스트 간 자동 DOM 정리를 보장하려면
  `vitest.setup.ts`에 `afterEach(cleanup)`이 명시적으로 등록돼 있어야 한다
  (안 하면 이전 테스트의 렌더 결과가 다음 테스트에 남아 있을 수 있음).
- 외부 호출(fetch)은 `vi.stubGlobal("fetch", vi.fn()...)`로 목 처리한다 —
  5.4의 mock 원칙과 동일하게, 실제 네트워크 대신 우리 컴포넌트가 응답을
  받아 무엇을 하는지만 검증한다.

### 5.7 프론트엔드 e2e (Playwright)

`async` 서버 컴포넌트처럼 Vitest가 다루지 못하는 부분은 여기서 검증한다 —
5.6에서 `v8 ignore`로 제외한 코드(`layout.tsx`의 `RootLayout` 등)가 실제로 잘 동작하는지는 Vitest가 아니라 Playwright의 몫이다.
백엔드의 e2e 티어(진짜 서버, 진짜 네트워크)와 같은 철학이다.

- 테스트는 `frontend/e2e/*.spec.ts`에 둔다 (Vitest의 `src/**/*.test.tsx`와
  분리 — 티어가 다르면 위치도 다르게 해서 한눈에 구분되게 한다).
- `playwright.config.ts`의 `webServer`가 **백엔드와 프론트엔드를 둘 다
  자동으로 띄운다**: `uv run python -m setlister.api.seed && uv run uvicorn
  ...`(백엔드, 카탈로그 시드 포함)와 `pnpm build && pnpm start`(프론트엔드
  프로덕션 빌드 — Next.js 공식 문서가 e2e는 프로덕션 코드로 돌리길 권장).
  둘 다 준비될 때까지 기다린 뒤 테스트를 시작한다.
- 실제 백엔드에 의존하므로, 정확한 시드 데이터 개수 같은 걸 단언하지 않고
  구조(제목·탭·버튼이 보이는가, 제출 후 주소가 바뀌는가)만
  검증한다 — 데이터 내용이 나중에 바뀌어도 깨지지 않게.
- 실행: `pnpm test:e2e` (Chromium만 설치돼 있음 — `pnpm exec playwright
  install chromium`). CI에서는 `frontend` 잡이 `pnpm build` 뒤에 이 단계를
  실행한다.

## 6. Git 컨벤션

### 커밋 메시지 — Conventional Commits

```
<type>(<선택: scope>): <무엇을, 왜 했는지 한 줄 요약>

[선택: 본문 - 배경/트레이드오프]
```

**태스크 하나 = 커밋 하나.** 메시지는 스펙 `tasks.md`의 해당 태스크 "커밋" 줄을 그대로 쓴다
(scope 예: `ingest`, `api`, `ui`, `e2e`, `tracklist`, `segmentation`). 여러 태스크를 한 커밋에 묶지 않고,
한 태스크를 여러 커밋으로 쪼개지도 않는다. 커밋할 때 그 태스크의 체크박스를 함께 체크한다. 스펙 문서만
바꾸는 커밋은 `docs(spec): …`.

`type`은 다음 중 하나:

| type | 용도 |
|---|---|
| `feat` | 새 기능 |
| `fix` | 버그 수정 |
| `refactor` | 동작 변경 없는 구조 개선 |
| `test` | 테스트 추가/수정 |
| `docs` | 문서만 변경 |
| `chore` | 빌드/의존성/설정 등 |

예: `feat: add chroma-based real-audio feature extractor`

### 브랜치 네이밍

```
m<n>-<설명>       # DESIGN.md 6장 MVP 마일스톤 작업 (예: m3-segmentation)
fix-<설명>
chore-<설명>
```

### 커밋 전 체크리스트

- [ ] 5.2의 순서대로 실행: ruff check → ruff format --check → mypy → unit → integration → `uv run pytest`(커버리지 게이트) → e2e
- [ ] `uv run pytest`가 라인+브랜치 100%로 통과 (미달이면 커밋 불가)
- [ ] 프론트엔드를 고쳤다면 `pnpm test`가 라인·브랜치·함수·구문 100%로 통과
- [ ] 3.1 설계 원칙: `Any`·맨 컬렉션·`# type: ignore`(TS `any`·`@ts-ignore`) 없음, 상태값은 `StrEnum`,
      도메인 코드가 `setlister.api`를 import하지 않음, 구현이 하나뿐인 추상화를 새로 만들지 않음
- [ ] 결과 보고 시 `N passed`와 파일별 커버리지 표를 그대로 포함 (요약 문장만 쓰지 않음, 5.5 참고)
- [ ] 새 모듈/컴포넌트라면 `README.md`의 "구성" 목록 업데이트
- [ ] 저작권 있는 실제 음원/가사를 커밋에 포함하지 않았는지 확인
