---
id: "122"
title: 곡명 추천 로컬 서비스 연결 (앱 설정 opt-in → 095·100 런타임 → finalize_source Top 3 저장, 기본 OFF)
status: Done
milestone: Post-MVP
domains: [REC, TRK]
prd: [FR-15, FR-16, NFR-10]
depends_on: ["071", "093", "095", "100"]
---

# 122 — 곡명 추천 로컬 서비스 연결

담당 E(설계 Claude, 구현 Codex). 브랜치 `feature/song-suggestions`, 기준 `c7948fc`.

093(추천 저장 단계)·095(권한·번들 관문 런타임)·100(자식 프로세스 격리)은 부품만 만들었고 서비스 경로에 연결되지 않았다.
122는 **앱 설정(환경 변수)으로 명시적으로 켠 로컬 서버**에서만 그 부품을 이어, 제목 없는 노래 후보마다 Top 3 추천을 저장한다.
사용자는 기존 071 API·화면(`GET /timeline/{job_id}`의 `suggestions`, `POST .../confirm-suggestion`, `track-list.tsx`)으로 고른다.
자동 채움은 없다. 새 모델·다운로드·의존성·DB 스키마·API·화면 변경은 없다.

## 요구사항

- R1 (FR-15). 설정이 없으면 OFF이고 런타임을 만들지 않으며 `finalize_source`는 지금과 바이트 단위로 같은 경로를 탄다. `SETLISTER_RECOGNITION_MODE=suggest`이고 두 사용권 값이 정확히 `true`이고 번들 디렉터리가 있을 때만 추천을 시도한다. 연구 실행기의 `LOCAL_RECOGNIZER`(autofill·review)가 설치돼 있으면 그쪽이 우선하고 동작은 그대로다.
- R2 (FR-15, FR-16). 켜진 경우 `finalize_source`가 오디오 삭제 전에 후보마다 093 `recognize_candidates`로 서로 다른 곡 최대 3개를 저장한다. 트랙의 제목·아티스트·method·confidence는 바꾸지 않는다. 저장된 추천은 기존 API로 보이고 기존 확정 경로로만 곡명이 된다.
- R3 (NFR-10). 준비 실패·자식 사망·시간 초과·예외·DB 오류가 나도 작업의 끝 상태 결정, 알림, 음량, 커밋, 오디오 삭제는 지금처럼 진행한다. 추론 중에는 SQLite 쓰기 잠금을 잡지 않는다(동시 분석을 막지 않음).
- R4 (FR-16). 재시작 재처리로 `finalize_source`가 다시 돌아도 후보당 추천이 중복되지 않고, 사용자가 확정한 트랙과 정정 기록은 보존된다.

## 수용 기준

| ID | Given / When / Then | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | 환경 변수가 없거나 `off`이면 `open_song_recognition`은 None이다. `suggest`이면 095 런타임을 돌려주며 사용권 값이 `true`가 아니면 `rights_unconfirmed`, 번들이 없으면 `bundle_missing`이고 자식 프로세스·검증·로드를 부르지 않는다. 그 밖의 모드 값은 `ValueError`다. 런타임이 None이거나 `pending`·`ready`가 아니면 `finalize_source`의 커밋 횟수·결과는 지금과 같다. | R1 | unit |
| AC-2 | 가짜 순위기를 `load`로 준 `ready` 런타임을 설치하고 finalize하면 후보마다 rank 1..3 추천이 저장되고, 트랙 제목은 None, 작업은 `done`, 오디오 디렉터리는 지워진다. `GET /timeline/{job_id}`가 추천 3개를 보여 주고 `POST /jobs/{id}/tracks/{track_id}/confirm-suggestion`으로 고르면 그 곡명이 트랙에 들어간다. | R2 | unit, integration |
| AC-3 | 순위기 예외·시간 초과(`timed_out` 트립)·로드 실패이거나 저장 중 예외가 나도 작업 끝 상태·오디오 삭제는 그대로이고 경고 로그에 경로·예외 메시지가 없다. 순위기가 도는 동안 세션에 미커밋 쓰기가 없다. | R3 | unit |
| AC-4 | 같은 source에 finalize를 두 번 돌리면(재처리 흉내) 후보당 추천은 여전히 3개이고, 그 사이 확정한 트랙과 정정 기록은 남는다. | R4 | unit |
| AC-5 | 앱 lifespan이 시작 때 런타임을 설치하고 종료 때 `close()` 후 None으로 되돌린다. 기본 환경에서는 설치하지 않는다. | R1 | integration |

## 범위 밖

- 새 모델·체크포인트·번들·카탈로그 다운로드, `pyproject.toml`·`uv.lock` 변경. 로드에는 기존 `ml` 그룹과 연구용 nnAudio·einops·omegaconf가 **사용자 환경에 이미** 있어야 한다. 없으면 `load_failed`로 추천만 꺼진다.
- Dev·운영 활성화, Docker 이미지(`scripts/`가 들어 있지 않아 켜도 `load_failed`), `.env`, 원격·push.
- 분석 시점 기록(`recognition.mode`·`RecognitionStats`의 MLflow 전송), 090 안내 문구, `RECOGNITION_WINDOW_SECONDS` 중복 정리, `LOCAL_RECOGNIZER` 제거.
- 사용자별 설정 화면·API 필드, AUTOFILL, 임계값, K 설정(3 고정).

미결 사항: 없음.

### 결정 기록

- "앱 설정"은 서버 환경 변수다(`SETLISTER_SEGMENT_CLASSIFIER`와 같은 방식). 사용권·번들은 운영자 결정이라 사용자 설정 화면에 두지 않는다.
- 서비스 경로는 항상 100 격리 자식 프로세스를 쓴다(095 활성화 관문 4번). 같은 프로세스 순위기 옵션은 두지 않는다.
- 추론 동안 쓰기 잠금을 잡지 않도록 켜진 경우에만 finalize를 두 단계로 커밋한다(contract 3절). 첫 커밋은 끝 상태를 바꾸지 않으므로 중간에 죽으면 기존 재시작 재처리가 처음부터 다시 한다.
- 준비(`prepare`)는 첫 finalize에서 한다. 앱 시작을 기다리게 하지 않는다.

## 검증 기록

2026-12-26, Claude가 로컬에서 직접 실행했다(codex-relay 4절 + spec-verify). 범위 `c7948fc..c93fcbf`, 구현 `c93fcbf`(T1, Codex, 고친 횟수 0).
기존 uv 잠금 환경, `uv run --no-sync`, `PYTHONUTF8=1`. Windows 10, Python 3.12. 실제 CLEWS 모델·번들·Dev는 쓰지 않았다(테스트는 합성).
`scripts/agent_scope.py --range c7948fc..HEAD` 통과. 원본 출력은 `.agent-reports/122-verify/`(git 제외).

| 단계 | 결과 |
|---|---|
| `ruff check .` | All checks passed! |
| `ruff format --check .` | 926 files already formatted |
| `mypy` | Success: no issues found in 124 source files |
| `pytest -q`(100% 게이트) | 2950 passed, 5 skipped, 13 deselected in 146.35s. `TOTAL 8738 0 1952 0 100%` |
| `pytest -m e2e --no-cov` | 12 passed, 1 skipped(PANNs 체크포인트 없음) |
| 프런트엔드 | 화면 무변경이라 실행하지 않음 |

| AC | 검증 테스트 | 결과 |
|---|---|---|
| AC-1 | `test_open_returns_none_by_default_and_rejects_unknown_mode`, `test_open_suggest_gates_without_touching_child`, `test_finalize_unchanged_when_runtime_absent_or_gated` | 통과 |
| AC-2 | `test_finalize_saves_top3_per_candidate_without_naming`, `test_suggestions_from_finalize_are_listed_and_confirmable` | 통과 |
| AC-3 | `test_failures_do_not_block_finalization`, `test_ranker_runs_without_pending_writes` | 통과 |
| AC-4 | `test_refinalize_keeps_three_and_preserves_confirmed` | 통과 |
| AC-5 | `test_lifespan_installs_and_closes_runtime` | 통과 |

계약 대조: 1절 환경 변수 4개·오류 문구·`SCRIPTS_DIR`(service.py:12-16, 41-44) 일치, 2절 설치 위치(main.py:54, `recover_on_startup` 앞) 일치.
`finally`는 `SONG_RECOGNITION = None` 뒤 `close()` 순서로 계약 문장과 순서만 다르며 동작 차이는 없다. 3절 분기·두 단계 커밋·경고 문구(pipeline.py:540-582) 일치.

남은 것: Docker 이미지에서는 `SCRIPTS_DIR`가 `.venv/lib/python3.12/scripts`를 가리키고 의존성도 없어 `load_failed`가 된다. Dev 활성화는 [123](../123-dev-song-suggestions/spec.md)에서 다룬다.
