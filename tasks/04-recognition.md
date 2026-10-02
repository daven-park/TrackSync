# 04 — M4 곡 인식 (개요)

목표: 노래 구간(M3)의 곡명·아티스트·신뢰도를 자동으로 채우고, 사용자가 고친 내역을 정정 데이터로
쌓는다. 방식은 [DESIGN.md 3장](../DESIGN.md#3-곡-인식-파이프라인-핵심-rd-영역) (커버곡 인식).

**아직 마이크로 태스크로 분해하지 않는다** — M3가 끝나 실제 노래 구간이 나오는 시점에 분해한다
(README "다음 마일스톤만 상세 분해").

## 재사용할 기존 코드 (F-1)

- `src/setlister/features/chroma.py` — 실오디오 chroma 베이스라인 임베딩
- `src/setlister/index/vector_store.py` — 코사인 최근접 검색 (수천 곡 규모)
- `src/setlister/pipeline/build_reference_db.py` — 레퍼런스 인덱스 구축 CLI
- `src/setlister/pipeline/evaluate.py` — 검색 정확도 평가 (합성 → 실데이터로 확장)

## 그룹 개요

| 그룹 | 내용 |
|---|---|
| REC-0 | 레퍼런스 카탈로그 범위 결정 (장르·곡 수·원곡 오디오 출처와 라이선스, DESIGN.md 9장) — 문서 산출물 |
| REC-1 | 노래 구간 → chroma 임베딩 → 벡터 검색 Top-K → 트랙 곡명·아티스트·신뢰도 자동 채움(`method=embedding`) |
| REC-2 | 결과 화면에서 Top-K 후보 중 선택, 사용자 수정 내역을 `UserCorrection`으로 기록 |
| REC-3 | 실제 라이브 클립 평가셋으로 정확도 측정, 임베딩 모델 개선(CQTNet/ByteCover류) 비교 |
