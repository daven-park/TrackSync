---
id: "001"
title: 수집 코어 (제출·청크 분할·재시도·복구 표시·상태/타임라인 조회)
status: Done
milestone: M1
domains: [ING, IDN]
prd: [FR-02, FR-03, FR-04, FR-06, FR-07]
depends_on: ["000"]
---

# 001 수집 코어 (완료, 회고 기록)

옛 tasks.md Task 1~9. 수용 기준 = 기존 테스트이며 [tasks.md](tasks.md)에 ING-1~ING-9로 기록돼 있다.

## 포함된 것

- 작업 제출: `POST /jobs/youtube`(용량 사전 확인), `POST /jobs/video`(스트리밍 수신 중 용량 초과 시 중단)
- 백그라운드 처리: 다운로드(일시적 실패 3회 재시도) → ffprobe → 청크 분할(600초, 15초 겹침) → 청크 기록 → `segmenting`
- 청크 병렬 처리기 `process_chunks` (스텁 처리기, **파이프라인에 연결 안 됨** → 002)
- 시작 시 복구: 미완료 작업의 멈춘 청크를 `pending`으로 (**재처리는 안 함** → 003)
- 조회: `GET /jobs/{jobId}`(상태·진행 문구·단계), `GET /timeline/{videoId}`(청크 목록)
- 빈 DB에서도 시작 시 스키마 생성

## 알려진 한계 (후속 스펙)

| 한계 | 스펙 |
|---|---|
| 작업이 `segmenting`에서 멈춘다 | 002 |
| 재시작 후 청크를 다시 처리하지 않는다, 청크 생성 전에 멈춘 작업은 영원히 미완료 | 003 |
| 처리 후 오디오가 디스크에 남는다 | 004 |
| 제목·길이가 없고, 잘못된 YouTube 링크는 500으로 끝난다 | 005 |

## 계약

[contract.md](contract.md) — 지금 구현된 그대로의 외부 계약.

## 검증 기록

- 2026-10-02 `ee8fa43` 기준 `uv run pytest -q` 117 passed, 라인·브랜치 100%, `uv run pytest -m e2e` 2 passed.
