# 개발 컨벤션

이 문서는 setlister 코드베이스에 기능을 추가할 때 지켜야 할 규칙을 정리한다. 전체 제품
설계는 [DESIGN.md](DESIGN.md), 현재 구현 상태는 [README.md](README.md) 참고.

## 1. 개발 환경 설정

```bash
uv sync --all-groups     # 런타임 + 개발 의존성 설치
uv run pre-commit install  # 커밋 전 자동 검증 훅 등록 (최초 1회)
```

이후 커밋할 때마다 `ruff format` → `ruff check --fix` → `mypy` → `pytest`가 자동으로 돈다.
훅이 실패하면 커밋이 막힌다 — 임의로 `--no-verify`로 우회하지 말고 원인을 고칠 것.

## 2. 검증 도구

| 도구 | 역할 | 수동 실행 |
|---|---|---|
| `ruff format` | 코드 포매팅 | `uv run ruff format .` |
| `ruff check` | 린팅 (import 정렬, pyflakes, pyupgrade, bugbear 등) | `uv run ruff check .` |
| `mypy` | 정적 타입 검사 | `uv run mypy` |
| `pytest` | 테스트 | `uv run pytest` |

네 가지 모두 `.github/workflows/ci.yml`에서 push/PR마다 자동 실행된다. 로컬에서
pre-commit 훅을 통과했다면 CI도 통과해야 정상이다.

## 3. 코드 스타일

- **타입 힌트 필수**. `mypy`가 `disallow_untyped_defs`로 강제한다. 서드파티 오디오
  라이브러리(librosa, soundfile)처럼 타입 스텁이 없는 경우만 `pyproject.toml`의
  `[[tool.mypy.overrides]]`에 예외로 등록한다.
- **`from __future__ import annotations`** 를 모든 모듈 상단에 둔다 (`str | None`
  같은 최신 타입 문법을 3.12 미만 런타임에서도 안전하게 쓰기 위함 — 지금은 3.12
  고정이라 필수는 아니지만 통일성을 위해 유지).
- **dataclass로 데이터 모델을 표현**한다 (`catalog/models.py` 참고). 로직이 없는
  순수 데이터는 dataclass, 동작이 필요하면 별도 클래스/함수로 분리한다.
- **인터페이스는 `abc.ABC` + 추상 메서드**로 정의한다 (`features/base.py`의
  `FeatureExtractor` 참고). 새로운 특징 추출기/저장소 백엔드를 추가할 때 이 패턴을
  따른다.
- **주석/docstring은 "왜"가 비자명할 때만** 남긴다. 코드가 "무엇을" 하는지는 이름으로
  드러나야 한다. 모듈 docstring은 그 컴포넌트를 다른 방식으로 오해하기 쉬운 지점
  (예: 합성 데이터인지 실제 오디오인지, 어떤 한계가 있는지)을 짚을 때만 작성한다 —
  `features/synthetic.py`, `features/chroma.py` 참고.
- **줄 길이 110자**, 나머지 포맷은 `ruff format`이 강제하므로 수동으로 맞추지 않는다.

## 4. 프로젝트 구조 컨벤션

```
src/setlister/
  catalog/    # 곡/퍼포먼스 데이터 모델, 카탈로그 적재
  features/   # FeatureExtractor 구현체 (오디오/사전추출특징 -> 임베딩)
  index/      # 임베딩 저장 및 검색 (VectorStore)
  pipeline/   # 위 컴포넌트들을 엮는 CLI/오케스트레이션 스크립트
  api/        # FastAPI 서버 (DB, 라우터, 스키마) -- 위 4개 계층을 웹으로 노출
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
  비동기 작업(세그멘테이션/인식 파이프라인, Phase 1~3)이 연결되기 전까지는
  들이지 않는다 -- 지금 들이면 검증할 실 작업 없이 인프라만 늘어난다.
- 프론트엔드는 **서버 컴포넌트에서 백엔드를 직접 fetch**하는 걸 기본으로 한다
  (`frontend/src/app/page.tsx` 참고). Next.js 서버 프로세스가 FastAPI에 직접
  요청하므로 브라우저발 CORS 제약을 받지 않는다 -- 클라이언트 컴포넌트에서
  브라우저가 직접 API를 호출해야 하는 상호작용(폼 제출 등)이 생기기 전까지는
  `'use client'` + `useEffect`/SWR 같은 패턴을 앞당겨 도입하지 않는다.

### 로컬 개발 서버 실행

```bash
uv run python -m setlister.api.seed          # 최초 1회: SQLite에 카탈로그 적재
uv run uvicorn setlister.api.main:app --reload --port 8000
pnpm --dir frontend dev                        # http://localhost:3000
```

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

## 6. Git 컨벤션

### 커밋 메시지 — Conventional Commits

```
<type>: <무엇을, 왜 했는지 한 줄 요약>

[선택: 본문 - 배경/트레이드오프]
```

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
phase-<n>-<설명>   # DESIGN.md 로드맵 단계 작업 (예: phase-1-segmentation)
fix-<설명>
chore-<설명>
```

### 커밋 전 체크리스트

- [ ] `uv run pytest` 통과
- [ ] `uv run ruff check .` / `uv run ruff format --check .` 통과
- [ ] `uv run mypy` 통과
- [ ] 새 모듈/컴포넌트라면 `README.md`의 "구성" 목록 업데이트
- [ ] 저작권 있는 실제 음원/가사를 커밋에 포함하지 않았는지 확인
