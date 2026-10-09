---
id: "000"
title: 선행 기반 (Phase 0, 카탈로그 API, Google OAuth, 테스트 인프라)
status: Done
milestone: 선행
domains: [IDN, REC]
prd: [FR-01]
depends_on: []
---

# 000 선행 기반 (완료, 회고 기록)

SDD 도입 전에 만든 기반. 새 스펙처럼 쓰지 않고 무엇이 있는지만 남긴다. 수용 기준 = 기존 테스트이며
[tasks.md](tasks.md)에 테스트 함수 단위로 기록돼 있다.

## 포함된 것

| 그룹 | 내용 | 계약 |
|---|---|---|
| F-1 | 레퍼런스 매칭 골격: 카탈로그 모델, chroma/Da-TACOS 특징, 벡터 저장소, 레퍼런스 DB CLI, 합성 평가 | [recognition.md](../../docs/contracts/domains/recognition.md) (재사용 대상) |
| F-2 | 카탈로그 API `/health`, `/songs`, `/songs/{songId}`, 시드 CLI | 아래 |
| F-3 | Google OAuth 로그인 `/auth/*` | [identity.md](../../docs/contracts/domains/identity.md) |
| F-4 | 테스트 티어 강제 (`tests/conftest.py` 수집 훅) | CONTRIBUTING.md 5.2 |
| F-5 | 프론트엔드 카탈로그·로그인 화면 (009·008에서 교체 예정) | — |

## 카탈로그 API (내부용)

| Method | Path | 응답 |
|---|---|---|
| GET | `/health` | `{"status": "ok"}` |
| GET | `/songs` | `[{"song_id": "s001", "title": "…", "artist": "…"}]` |
| GET | `/songs/{songId}` | 위 객체 하나 / 404 |

snake_case 응답은 예외로 유지한다 ([contracts/README.md](../../docs/contracts/README.md#rest)).

## 검증 기록

- 2026-10-02 `ee8fa43` 기준 `uv run pytest -q` 117 passed, 라인·브랜치 100%. 프론트 Vitest/Playwright 통과(`abb589c`).
