---
id: "093"
title: 서비스 곡명 추천 준비 (기본 OFF, 사용자 선택 Top-K 추천)
status: Done
milestone: Post-MVP
domains: [REC, TRK]
prd: [FR-15, FR-16, NFR-10]
depends_on: ["020", "070", "071"]
---

# 093 — 서비스 곡명 추천 준비

담당 E(설계 Claude, 구현 Codex). 기준 `9d066fbbc4e8d1fcd07220c77a544a9f455d6b22`, 브랜치 `feature/song-recognition-integration`.
조사 근거는 [RESEARCH.md](RESEARCH.md)에 있다.

이 스펙은 서비스 코드 안에 **모델과 분리된 추천 단계**를 만든다. 기본값은 OFF이고 켜면 SUGGEST만 한다.
SUGGEST는 순위 결과를 071의 추천 저장 경로로 넘기고, 사용자가 071의 확정 경로로 고른다.
모델·임계값·카탈로그·봉인 자료는 바꾸지 않는다. 연구용 루프백 실행기(`scripts/local_recognition.py`)의 autofill·review 동작은 그대로 둔다.
CLAUDE.md의 ML 보류(017~021) 규칙에 따라 자동 확정(AUTOFILL) 분기는 이 스펙에 넣지 않는다.

## 요구사항

- R1 (FR-15). 인식은 Protocol 뒤의 순위기와 명시적 정책으로 동작한다. 정책의 모드는 `off`(기본)와 `suggest` 두 가지다. K 기본값은 3이다(071 사용례).
- R2 (FR-15, FR-16). `suggest`는 후보마다 서로 다른 곡을 순위대로 최대 K개 071 추천 표에 저장한다. 곡명은 비워 두고, 사용자가 071 확정 경로로 고를 수 있어야 한다.
- R3 (NFR-10). 후보마다 결과를 사유별로 세고 순위기 호출 시간을 값 객체로 돌려준다. 측정하지 않은 값은 0이 아니라 결측(None)이다. 점수는 저장하거나 노출하지 않는다.

## 수용 기준

| ID | Given / When / Then | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | 정책을 주지 않으면 모드는 `off`이고 K는 3이다. `off` 정책이거나 순위기가 없으면 순위기를 부르지 않고 트랙·추천을 바꾸지 않으며, 집계의 시간 값은 결측이다. | R1, R3 | unit |
| AC-2 | 제목 없는 노래 후보와 완료 청크가 있을 때 `suggest`로 인식하면, 후보마다 서로 다른 곡을 순위대로 최대 K개 저장한다. 트랙의 제목·아티스트·method·confidence는 그대로다. 저장된 추천 하나를 071 `confirm_track_suggestion`으로 확정하면 그 곡명이 트랙에 들어가고 정정 기록이 1건 남는다. | R2 | unit |
| AC-3 | 20초 창이 완료 청크 하나 안에 없거나, 순위기가 빈 결과를 내거나, 예외를 던지면 그 후보만 사유별로 세고 나머지 후보는 계속 처리한다. 순위 받은 수와 사유별 수의 합은 후보 수와 같다. 집계는 모드·모델 ID·K·추천 행 수·호출별 초를 담는다. | R3 | unit |

## 범위 밖 (후속 연동 조율)

이 스펙이 끝나도 서비스 동작은 바뀌지 않는다. 아래는 별도 스펙이나 조율로 정하며, 이 스펙의 구현자가 결정하지 않는다.

| 항목 | 상대 | 내용 |
|---|---|---|
| `finalize_source` 연결 | A, 총괄 | `pipeline.py`(A 소유)에서 `LOCAL_RECOGNIZER` 대신 이 단계를 부르고 집계를 A의 기록 포트에 넘긴다. 기록 실패가 작업 끝 상태와 오디오 정리를 막지 않아야 한다. |
| 분석 시점의 OFF/SUGGEST 기록 | A, B(090 안내 문구) | 분석마다 실제 모드를 기록하는 계약. 기록이 없는 과거 분석은 소급 추정하지 않고 "기록 없음"으로 둔다. |
| 기록 지표의 단위·분모·결측 | A, D | [contract.md](contract.md) 3절 제안 |
| 모델·카탈로그 사용 조건 | 사용자 | CLEWS 코드 MIT, 체크포인트 Zenodo MIT(파일 적용·학습 자료 조건 미기재), iTunes 프리뷰 파생 벡터의 약관·법률 검토(DESIGN.md:412) |
| CPU 순위기·의존성 | 총괄(`pyproject.toml`·`uv.lock`) | CUDA 단언 제거, nnAudio·einops·omegaconf 추가는 첫 구현과 분리 |
| 파생(경량) 체크포인트 | 사용자 | 첫 구현과 분리. 원본·SHA 보존 |
| Dev 리소스 검증·활성화 | 총괄, 사용자 | CPU 추론 시간, PANNs 동시 부하, 8GB 메모리 여유를 Dev에서 실측한 뒤에만 활성화를 검토. 그 전까지 Dev 기본 OFF |
| AUTOFILL | 사용자 | 독립 평가·승인 전에는 서비스 경로에 넣지 않는다. 연구 실행기의 autofill은 보존 |
| `tests/test_architecture.py` `DOMAIN_PACKAGES` 병합 | A, 총괄 | 093-T1은 `recognition`만 등록한다(총괄 승인, 이 가지에서 허용한 공유 테스트 한 줄). A 가지의 `tracking` 등록과 통합할 때 두 항목을 모두 유지한다. |
| 정확도 평가 | A | 검증된 정답이 있는 표본만 Top-1·Top-K 계산. 사용자 확정은 정답이 아니다. 058·069는 소비된 test |

미결 사항: 없음.

### 다음 서비스 연동의 선행 조건

아래가 모두 정해지기 전에는 서비스 경로에 인식을 연결하거나 켜지 않는다.

1. **카탈로그·권한**: Dev에 둘 번들(408곡·816참조, 체크포인트 2.37GB)의 반입 방법이 정해져야 한다. iTunes 프리뷰 파생 벡터의 약관·법률 검토와 체크포인트 파일 라이선스 확인도 끝나야 한다.
2. **PANNs 동시 비용**: Dev VM(4 vCPU·8GB)에서 CLEWS CPU 추론 시간, PANNs 청크 워커 2개와 겹칠 때의 메모리 최대치, 분석 1건의 finalize 지연을 실측해야 한다. 이 PC 참고값은 창당 1.1~2.2초, 최대 작업 집합 2.0GB다(RESEARCH.md 3절).
3. **사용자 선택 추천만**: 서비스에서는 SUGGEST만 쓰고, 추천은 071 확정 경로로 사용자가 고른다. 기본값은 OFF다.
4. **자동 확정 없음**: AUTOFILL은 독립 평가와 사용자 승인 전까지 서비스 경로에 넣지 않는다. 연구 실행기의 autofill은 보존한다.
5. **pipeline.py 단일 소유(A)**: `finalize_source` 연결은 A가 한 번에 맡는다. `LOCAL_RECOGNIZER`를 대체하고, `RECOGNITION_WINDOW_SECONDS` 중복(pipeline.py:42, candidates.py)을 정리한다.
6. **기록 모드 필드**: 분석마다 OFF/SUGGEST와 `RecognitionStats`를 A의 기록 포트에 남긴다(contract.md 3절). 기록 실패가 작업 끝 상태와 오디오 삭제를 막지 않아야 한다. 기록이 없는 과거 분석은 "기록 없음"이다. 090 안내 문구는 이 필드를 근거로 한다.
7. **재처리 시 추천 일관성**: 재시작 재처리(resume.py:100)는 `finalize_source`를 다시 탄다. 이때 `replace_candidate_tracks`(service.py:245)가 이전 추천을 지우고 같은 커밋에서 다시 저장해야 한다. 확정된 트랙(제목 있음)의 추천과 정정 기록은 보존하고, 중복 행이 생기지 않는 것을 연동 테스트로 확인한다.
8. **아키텍처 테스트 병합**: `tests/test_architecture.py`의 `DOMAIN_PACKAGES`는 ruff가 여러 줄로 펼쳤다. A의 `tracking`과 병합할 때 `recognition`과 함께 둘 다 남긴다.
9. **커밋 훅 설치**: 이 워크트리는 공용 git hooks가 없어 Codex가 무시되는 `.agent-reports/codex-hooks/hooks`에서 같은 설정의 훅을 실행했다. 다음 인계 전에 `scripts/codex_setup.sh` 표준 설치 여부를 사용자와 정한다.

## 구현 기록

2026-12-22. 093-T1 `179b1bd feat(recognition): add an off-by-default suggestion step`. 부모는 `7c6b550`이다.

| 구분 | 실행 주체 | 결과 |
|---|---|---|
| RED | Codex | 새 모듈이 없어 수집에 실패했다(ModuleNotFoundError). 아키텍처 :60은 새 패키지를 등록하기 전에 1 failed였다. |
| GREEN | Codex | `tests/test_recognition_candidates.py` + `tests/test_architecture.py` 21 passed, recognition 라인·브랜치 100% |
| 전체 VERIFY | Codex(구현자) | ruff check 통과, format 693 files, mypy 93 files 무오류. `pytest -q` 1207 passed, 8 deselected, 커버리지 100.00%. 커밋 훅(ruff·mypy·pytest·agent-scope)도 통과(.agent-reports/093-T1.md) |
| 범위·계약 검토 | Claude(읽기·git만) | `agent_scope.py --range 7c6b550..179b1bd` rc=0, 허용 4파일, 트레일러 2개 확인. contract.md 1·2절의 시그니처·OFF 반환·중복 제거·창 선택·사유 집계·경고 문구·시간 측정이 모두 일치 |
| Claude 직접 전체 VERIFY | Claude | 2026-12-22 독립 재실행. 아래 "검증 기록" |

AC 대조: AC-1은 `test_default_policy_is_off_and_never_calls_ranker`와 `test_policy_rejects_out_of_range_k_and_unknown_fields`, AC-2는 `test_suggest_saves_distinct_top_k_without_naming`와 `test_saved_suggestion_confirms_through_existing_path`, AC-3은 `test_skips_are_counted_by_reason_and_sum_to_candidates`와 `test_window_seconds_records_each_ranker_call`가 맡는다. 여섯 테스트 모두 아래 Claude 실행에서 통과했다.

## 검증 기록

2026-12-22, Claude가 로컬에서 직접 실행했다. 대상 구현은 `179b1bd`이고 이후 커밋(`08af2aa`·`d0e70c9`·`2fdb3c1`·`ded245d`)은 specs/만 바꿨다(src/·tests/·scripts/·pyproject.toml·uv.lock 차이 없음).
기존 uv 잠금 환경, `PYTHONUTF8=1`, `uv run --no-sync`. Windows 10, Python 3.12.10, pytest 9.1.1, ruff 0.16.3.
원본 출력은 `.agent-reports/093-T1-claude-verify/`와 `.agent-reports/093-spec-verify/`(git 제외)에 있다.

| test-pipeline 단계 | 결과 |
|---|---|
| 1 `ruff check .` | All checks passed |
| 2 `ruff format --check .` | 696 files already formatted |
| 3 `mypy` | 93 source files, 오류 없음 |
| 4 `pytest -m unit --no-cov -v` | 891 passed, 324 deselected |
| 5 `pytest -m integration --no-cov -v` | 323 passed, 892 deselected. 기존 테스트 7개(test_email_login 1, test_upload_pipeline 6)는 unit·integration 표시가 함께 있어 4·5단계에 모두 잡힌다(891+323−7=1207) |
| 6 `pytest -q`(e2e 제외, 100% 게이트) | 1207 passed, 8 deselected. 4446문·882분기 누락 0, 100.00%. `recognition/__init__.py` 100%, `recognition/candidates.py` 89문·20분기 누락 0, 100% |
| 7 `pytest -m e2e --no-cov -v` | 7 passed, 1 skipped. 하위 프로세스 환경만 `SETLISTER_DATABASE_URL=sqlite:///data/e2e.db`, `SETLISTER_DATA_ROOT=data/e2e-sources` |
| AC 테스트(`tests/test_recognition_candidates.py`, `tests/test_architecture.py`) | 21 passed |
| 범위 | `git diff --name-status 7c6b550 179b1bd` 4파일(허용 목록과 같음), 트레일러 `Task: 093-T1`·`Co-Authored-By: Codex`, `agent_scope.py --range 7c6b550..179b1bd` rc=0 |
| 계약 | contract.md 1절의 `RecognitionMode`·`RankedSong`·`SongRanker`·`RecognitionPolicy`(OFF, K 3, 1..5)·`SkipReason`·`RecognitionStats`·`recognize_candidates` 시그니처가 코드와 같다 |

e2e 메모:

- skip 1건 `tests/test_e2e_panns.py::test_panns_classifier_runs_on_the_real_checkpoint`는 이 PC에 `~/panns_data/Cnn14_DecisionLevelMax.pth`가 없어 기존 skipif로 건너뛰었다. 093과 관계없는 PANNs 검사이고, 체크포인트를 내려받지 않았다.
- 포트 3000·8000·8099는 실행 전후 모두 비어 있었다. `tests/test_e2e_server.py`가 8099에 띄운 uvicorn은 픽스처가 종료했다. 기존 `data/setlister.db`는 읽기 전용으로만 열었고 `sources` 0행이었다.
- 실행 전에는 `data/e2e.db`가 없었다. 실행 중 생긴 파일(git 제외 대상)은 지워 `data/` 목록을 실행 전과 같게 돌렸다.
- 093-T1은 프론트엔드를 바꾸지 않아 프론트엔드 단계(`pnpm test:e2e`, 포트 8000·3000)는 돌리지 않았다.

결론: AC-1~AC-3과 고정 파이프라인을 통과했다. 093은 Done이다. 서비스 동작은 바뀌지 않았다(기본 OFF, `pipeline.py` 연결 없음). 서비스 연동은 위 "다음 서비스 연동의 선행 조건"과 095에서 이어진다.
