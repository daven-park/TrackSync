# setlister

라이브 다시보기 영상에서 부른 곡을 추출해 셋리스트를 생성하는 프로젝트. 전체 설계는 [DESIGN.md](DESIGN.md) 참고.

## 현재 상태: Phase 0 (레퍼런스 DB 파이프라인 검증)

Phase 0의 목표는 "커버곡 임베딩 → 벡터 인덱스 → 최근접 이웃 검색으로 song_id 복원"이라는
핵심 매칭 메커니즘이 제대로 동작하는지 검증하는 것이다. 실제 레퍼런스 원곡 오디오(Da-TACOS
등 커버곡 데이터셋 또는 라이선스 확보된 음원)는 아직 연결되지 않았으므로, 합성 임베딩으로
파이프라인 배관(indexing, retrieval, evaluation)을 먼저 검증한다.

### 구성

- `src/setlister/catalog/` — `Song`/`Performance` 데이터 모델, CSV 카탈로그 로더
- `src/setlister/features/` — `FeatureExtractor` 인터페이스
  - `synthetic.py` — 합성 커버곡 임베딩 생성기 (파이프라인 검증용, 실제 오디오 정보 없음)
  - `datacos_loader.py` — Da-TACOS류 사전 추출 특징(.npy)을 로드하는 실제 프로덕션 경로
- `src/setlister/index/vector_store.py` — numpy 기반 코사인 유사도 브루트포스 검색
  (카탈로그가 커지면 FAISS/pgvector로 교체 — DESIGN.md Phase 5 참고)
- `src/setlister/pipeline/`
  - `evaluate.py` — 합성 데이터로 Top-1/Top-5 검색 정확도 측정
  - `build_reference_db.py` — 사전 추출 특징으로 실제 인덱스를 빌드하는 CLI (특징 데이터 연결 후 사용)
- `data/catalog_seed.csv` — 예시 곡 카탈로그 30곡 (메타데이터만, 오디오/가사 없음)
- `data/performances_seed.example.json` — `build_reference_db.py` 입력 스키마 예시 (플레이스홀더)

### 실행

```bash
uv sync
uv run pytest
uv run python -m setlister.pipeline.evaluate
```

### 아직 열려 있는 것 (Phase 0 → Phase 1 넘어가기 전 필요)

- 레퍼런스 오디오/특징 소스 확정: Da-TACOS 등 학술 데이터셋 다운로드 및 `PrecomputedFeatureLoader`
  포맷에 맞게 적재, 또는 라이선스 확보된 음원으로 자체 특징 추출
- 합성 임베딩을 실제 커버곡 임베딩 모델(ByteCover/CQTNet류)로 교체
- `data/catalog_seed.csv`의 30곡을 실제 레퍼런스 특징과 연결
