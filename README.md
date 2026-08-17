# setlister

라이브 다시보기 영상에서 부른 곡을 추출해 셋리스트를 생성하는 프로젝트. 전체 설계는 [DESIGN.md](DESIGN.md) 참고.

## 현재 상태

**ML 파이프라인 (Phase 0)**: "커버곡 임베딩 → 벡터 인덱스 → 최근접 이웃 검색으로
song_id 복원"이라는 핵심 매칭 메커니즘과, 실제 오디오에서 크로마 특징을 뽑는
베이스라인까지 구현됨. 진짜 커버곡 인식 정확도 검증(카라오케 녹음 + 레퍼런스
원곡)은 보류 중.

**서비스 스캐폴딩**: FastAPI 백엔드 + Next.js 프론트엔드로 곡 카탈로그를
조회하는 화면까지 구축됨. "영상 제출 → 셋리스트 결과" 같은 실제 처리 흐름은
ML 파이프라인이 준비된 뒤에 추가 예정.

### 구성

**ML 파이프라인** (`src/setlister/`)

- `catalog/` — `Song`/`Performance` 데이터 모델, CSV 카탈로그 로더
- `features/` — `FeatureExtractor` 인터페이스
  - `synthetic.py` — 합성 커버곡 임베딩 생성기 (파이프라인 검증용, 실제 오디오 정보 없음)
  - `chroma.py` — 실제 오디오에서 크로마 특징을 뽑는 베이스라인 (조옮김엔 취약 — 한계는
    모듈 docstring 참고)
  - `datacos_loader.py` — Da-TACOS류 사전 추출 특징(.npy)을 로드하는 실제 프로덕션 경로
- `index/vector_store.py` — numpy 기반 코사인 유사도 브루트포스 검색
  (카탈로그가 커지면 FAISS/pgvector로 교체 — DESIGN.md Phase 5 참고)
- `pipeline/`
  - `evaluate.py` — 합성 데이터로 Top-1/Top-5 검색 정확도 측정
  - `compare_audio.py` — 오디오 두 개의 크로마 유사도를 비교하는 CLI
  - `build_reference_db.py` — 사전 추출 특징으로 실제 인덱스를 빌드하는 CLI (특징 데이터 연결 후 사용)

**서비스** (`src/setlister/api/`, `frontend/`)

- `api/` — FastAPI + SQLite. `GET /songs`, `GET /songs/{song_id}`
- `api/seed.py` — `data/catalog_seed.csv`를 SQLite에 적재하는 CLI
- `frontend/` — Next.js(App Router) 앱. 서버 컴포넌트에서 `api/`를 직접 fetch해
  곡 카탈로그를 렌더링

**데이터**

- `data/catalog_seed.csv` — 예시 곡 카탈로그 30곡 (메타데이터만, 오디오/가사 없음)
- `data/performances_seed.example.json` — `build_reference_db.py` 입력 스키마 예시 (플레이스홀더)

### 실행

```bash
# 백엔드
uv sync
uv run python -m setlister.api.seed
uv run uvicorn setlister.api.main:app --reload --port 8000

# 프론트엔드 (다른 터미널)
pnpm --dir frontend dev   # http://localhost:3000

# ML 파이프라인 검증
uv run pytest
uv run python -m setlister.pipeline.evaluate
```

### 아직 열려 있는 것

- 레퍼런스 오디오/특징 소스 확정: Da-TACOS 등 학술 데이터셋 다운로드 및 `PrecomputedFeatureLoader`
  포맷에 맞게 적재, 또는 라이선스 확보된 음원으로 자체 특징 추출
- 합성 임베딩을 실제 커버곡 임베딩 모델(ByteCover/CQTNet류)로 교체
- `data/catalog_seed.csv`의 30곡을 실제 레퍼런스 특징과 연결
- "영상 제출 → 처리 상태 → 셋리스트 결과" API/화면 (ML 파이프라인이 실제로 뭔가를
  반환할 수 있게 된 뒤 추가)
