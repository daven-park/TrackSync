---
id: "091"
title: 음량 파형 1단계 — 1초 음량 집계 계산 (최댓값·중앙값·RMS·P95·상대 정규화 비교)
status: Done
milestone: Post-MVP
domains: [UI, SEG]
prd: [FR-14, FR-26, NFR-10]
depends_on: ["082"]
---

# 091 음량 파형 1단계 — 집계 계산

> 이 스펙은 **순수 계산 함수만** 다룬다(화면·API·DB 변경 없음). 개요·상세 파형 UI, 탐색·접근성·반응형·재생 표시, D(092) 연동 분류 표시,
> 분석 1 원본 비교는 [FOLLOWUP.md](FOLLOWUP.md)에 빠짐없이 보존한 후속 계약이다. 근거·관측은 [RESEARCH.md](RESEARCH.md). 기준 HEAD `9d066fb`.

## 배경

082는 1초 음량을 0~100 정수로 저장하고(`src/setlister/ingest/loudness.py:17-36`), 결과 화면 파형은 보이는 범위를 막대 240개로 나눠 **최댓값**만 쓴다
(`frontend/src/lib/segments.ts:31-36` `downsampleMax`, `frontend/src/components/segment-timeline.tsx:34`). 6시간 방송에서 막대 하나가 약 91초를 대표하고,
인계 관측값(분석 ID 1)에서 원본 1초 값 P5·P50·P95 = 49·71·84인데 최댓값 막대는 74·83·88이다. 조용한 시간이 화면에서 사라진다.

파형 UI를 바꾸기 전에 **어떤 집계를 기본으로 쓸지 고를 계산 근거**가 필요하다. 총괄 결정(2026-12-22): 기본안은 1초 저장값 기준 절대 척도에서 **RMS 잠정**,
중앙값·최댓값·P95·상대 정규화는 같은 합성 입력으로 비교한다. 저장값은 −60dBFS 이하를 0으로 자르고 0.6dB 단위로 반올림한 **재구성 값**이라
여기서 계산한 RMS는 원본 음성의 정확한 RMS가 아니다(문서·이름·주석에서 그렇게 부르지 않는다). 실패했거나 없는 1초 값은 0이 아니라 `null`(결측)이다.

## 요구사항

- R1. **막대 집계.** 1초 값 배열(`number | null`)과 시간 범위·막대 수로 막대 값을 최댓값·중앙값·P95·RMS(저장값 기준 에너지 평균) 중 하나로 계산한다. 값이 하나도 없는 막대는 `null`이며 0과 구분한다. 막대 수는 범위 안 초 수를 넘지 않는다. (FR-26, NFR-10)
- R2. **분포 비교.** 같은 1초 배열·막대 수로 원본 1초 값과 네 방식 막대 값의 P5·P50·P95를 한 번에 낸다(결측 제외). 화면에 쓰지 않는 계산 근거다. (FR-26)
- R3. **상대 정규화.** 막대 값을 방송 P5~P95 범위로 0~100에 늘리는 표시 변환이 있다. 입력을 바꾸지 않고, 범위가 1 미만이면 그대로, `null`은 `null`이다. (FR-14)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given `V = [0,100,50,50,10,20,30,40]`, 범위 0~8초, 막대 4개, When `aggregateBars`, Then max `[100,50,20,40]`, median `[50,50,15,35]`, p95 `[95,50,19.5,39.5]`, rms ≈ `[94.98284,50,16.60488,36.60488]` | R1 | unit |
| AC-2 | Given 배열 밖 초(길이 6·범위 0~8·막대 4)와 `null` 값(`[0,null,50,50]`·`[null,null,50,50]`), Then 값 없는 막대는 `null`이고 `null` 칸은 계산에서 빠진다; 범위 안 초가 3개면 막대 10개를 요청해도 3개; 모두 0인 막대의 rms는 0; `percentile`은 선형 보간이고 빈 입력이면 `null` | R1 | unit |
| AC-3 | Given `V`·막대 4개, When `compareAggregations`, Then raw `{3.5, 35, 82.5}`, max `{23, 45, 92.5}`, 키 다섯 개(raw·max·median·rms·p95); `null`이 섞인 입력은 결측을 빼고 계산하고 빈 입력은 모든 값 `null` | R2 | unit |
| AC-4 | Given `[100,50,20,40,null]`, P5 3.5·P95 82.5, When `normalizeRelative`, Then ≈ `[100,58.86076,20.88608,46.20253,null]`이고 입력 배열은 그대로; 범위 0.5면 입력과 같은 값 | R3 | unit |

## 계약
[contract.md](contract.md).

## 데이터 변경
없음. API·DB·파이프라인·화면을 바꾸지 않는다. 새 파일 `frontend/src/lib/waveform.ts`(C 소유)만 생긴다. 아직 어디서도 import하지 않는다(2단계에서 화면이 쓴다).

## 범위 밖 (후속 — [FOLLOWUP.md](FOLLOWUP.md))
- 개요·상세 파형 UI, 보기 폭·따라가기, 드래그(미리보기 후 놓으면 `onSeek` 한 번, 취소 0번)·키보드 탐색, 재생 위치·지난 구간 표시, 반응형 막대 수, 결측 막대 표시, 기존 칸 막대 회귀, e2e, 스크린샷.
- D(092) 접근자와 맞물리는 표시: 배타 라벨 막대 색, 분류 띠, 겹친 라벨 말풍선, "미분류" 명칭·범례, 비율 칸. D 접근자는 C가 다시 만들지 않는다.
- 분석 1 원본 1초 값 비교(배포·읽기 전용 조회 조율 뒤 별도 검증), 0.1초 해상도, 외부 파형 라이브러리.

## 미결 사항
없음. 결정: 기본 집계 RMS 잠정·절대 척도, 비교는 합성 입력, 결측 `null`, 명칭 "미분류", 첫 단계 플레이어 props `currentTime`·`onSeek`(총괄 2026-12-22, FOLLOWUP.md "확정된 결정").

## 검증 기록
**부분 검증 — 2026-12-22, Done 아님.** 커밋 범위 `636b766..d032a9a` (T1 `45ca189`, T2 `632c339`, T3 `d032a9a`).

- 범위: 세 커밋 모두 `frontend/src/lib/waveform.ts`·`frontend/src/lib/waveform.test.ts`만 바꿨다(+195줄). 트레일러 `Task: 091-T1..T3` + `Co-Authored-By: Codex`. 아무 파일도 `waveform.ts`를 import하지 않는다. `segments.ts`·백엔드·`package.json`·락파일 변경 없음.
- 범위 실행(검토자 재실행, Node v22.24.0): `corepack pnpm@10.30.1 --dir frontend exec vitest run src/lib/waveform.test.ts --pool forks --maxWorkers 1` → `Test Files 1 passed (1)`, `Tests 4 passed (4)`.
- 구현 측 증거(Codex T3 보고, 검토자 미재실행): 프론트 전체 vitest `405 passed`, 커버리지 구문·분기·함수·라인 100%, `lint`·`typecheck` 통과.

| AC | 테스트 (`frontend/src/lib/waveform.test.ts`) | 결과 |
|---|---|---|
| AC-1 | `aggregates seconds into bars by max, median, p95 and rms` | 통과 |
| AC-2 | `keeps missing seconds as null and never makes more bars than seconds` | 통과 |
| AC-3 | `compares the raw and bar distributions for each method` | 통과 |
| AC-4 | `stretches bar heights between the broadcast p5 and p95` | 통과 |

계약 대조: 1절 시그니처·타입 이름 일치. 칸 나누기 `Math.floor(i * count / n)`, `count ≤ 0`이면 `[]`, 배열 밖·`null` 제외, max는 반복문, rms는 1절 공식과 0~100 clamp, 주석 "저장값 기준 에너지 평균", 반올림 없음. `normalizeRelative`는 범위 < 1이면 새 배열 복사(`not.toBe` 확인), 0~1 clamp 후 ×100, `null` 유지, 입력 불변(`Object.freeze` 입력으로 확인). 2절 기대값 전부 테스트에 있다. `any`·`@ts-ignore`·새 추상화 없음. 화면 없음 — 브라우저 확인 대상 아님.

**Done 전에 남은 것** (spec-verify 2·7번):
1. test-pipeline 프론트 고정 순서의 `pnpm build`와 `pnpm test:e2e`(Playwright, 고정 포트 서버 필요 — E2E 슬롯은 총괄 소유). 이 스펙은 새 e2e를 만들지 않지만 고정 순서상 기존 e2e 회귀 실행은 필요하다.
2. 전체 vitest·커버리지·lint·typecheck를 검증 세션에서 원문 수치로 재확보(현재는 구현 측 보고).
3. 통과 후 status `Done`, specs/README.md 현황 갱신, `docs(spec): verify 091 loudness aggregation` 커밋.

**전체 프론트 파이프라인 — 2026-12-22, HEAD `2bc2f66`, Done 보류.** Node v22.24.0, pnpm 10.30.1, e2e 백엔드는 다른 워크트리의 잠긴 venv를 `UV_NO_SYNC=1`·`PYTHONPATH=src`로 빌려 이 워크트리 코드를 import(확인함).

| 단계 | 결과 |
|---|---|
| lint · typecheck | 둘 다 exit 0 |
| vitest `--coverage --pool forks --maxWorkers 2` | `Tests 2 failed \| 403 passed (405)`, 999.33s — 실패해 커버리지 표 미출력 |
| 위 두 파일만 재실행 | `Tests 25 passed (25)`, 7.99s |
| `pnpm build` (폰트 모의 없이) | exit 0 |
| `pnpm test:e2e` | `41 passed`, `1 failed` (4.1m) |

- vitest 실패 두 개는 부하 중 시간 초과다: `eslint-config.test.ts` "fails the lint on an explicit any"(30000ms), `job-list.test.tsx` "pages through all jobs"(5000ms). 091 파일이 아니다.
- e2e 실패 `stream-monitor.spec.ts:18`은 백엔드 `src/setlister/ingest/monitor.py:123` `process.send_signal(signal.SIGINT)`가 Windows에서 `ValueError: Unsupported signal: 2`를 내서 "직접 중지"가 안 나타나는 것이다. 091은 `src/`·`frontend/e2e`를 바꾸지 않았다(`636b766..HEAD` diff 없음).
- 남은 것: 고정 순서 전체 통과(커버리지 100% 원문 표 포함)를 부하 없는 vitest 재실행과, 이 e2e가 도는 환경(비 Windows/CI) 또는 monitor 수정 뒤의 e2e로 확보. 그 뒤 status `Done`, README 갱신, verify 커밋.

**리눅스 백엔드 e2e + 단일 워커 vitest — 2026-12-22, HEAD `6ea4b4b`(e20aff1 대비 specs/097 문서만 다름), Done 보류.**

| 단계 | 결과 |
|---|---|
| `stream-monitor.spec.ts`만, 수정 없는 원본 | `1 passed` (16.6s, 전체 1.7m) — 백엔드는 WSL Ubuntu 24.04의 `git archive e20aff1` 스냅샷(uv.lock 운영 의존성, Python 3.12.3, ffmpeg 8.1), 프론트·Chromium은 Windows. 저장소 밖 임시 Playwright 설정으로 백엔드 webServer와 세션 발급만 WSL로 돌렸고 E2E 값은 `e2e-env.ts`와 같다 |
| vitest `corepack pnpm@10.30.1 --dir frontend test --pool forks --maxWorkers 1` | `Test Files 1 failed \| 79 passed (80)`, `Tests 1 failed \| 404 passed (405)`, 953.46s, exit 1 — 실패해 커버리지 표 미출력 |

- vitest 실패는 `eslint-config.test.ts` "fails the lint on an explicit any"가 30000ms 제한을 넘긴 것이다(52062ms, ESLint 설정 로딩). 091 파일이 아니고 단일 워커에서도 재현됐다. 실행 직후 이 PC는 node·python 프로세스 44개, CPU 63%로 다른 세션 부하가 있었다.
- 고정 순서(test-pipeline) 판단: 아직 충족하지 않는다. (1) 3단계 `pnpm test`가 원문 커버리지 표와 함께 통과한 적이 없다. (2) 실패 뒤 "같은 단계부터 다시"이므로 build·e2e는 통과한 3단계 다음에 다시 돌아야 한다. (3) e2e 증거가 Windows 백엔드 41개와 리눅스 백엔드 1개로 나뉘어 있고, 한 환경에서 `pnpm test:e2e` 42개가 한 번에 통과한 기록이 없다. 내용상으로는 091이 어디서도 import하지 않는 `waveform.ts`만 바꿨으므로 e2e 회귀 위험은 없다.
- 남은 것: 부하 없는 상태에서 `pnpm test` 통과(파일별 커버리지 100% 원문 표) → `pnpm build` → 한 환경에서 `pnpm test:e2e` 42개 전부(예: 같은 WSL 백엔드 구성으로 전체 실행, 또는 monitor 수정 뒤 Windows). 그 뒤 status `Done`, README 갱신, verify 커밋.
- 원문 로그: `.agent-reports/091-stream-monitor-wsl-20261222-231312.log`, `.agent-reports/091-full-vitest-coverage-20261222-232641.log` (gitignore).

**검증 완료 — 2026-12-23, HEAD `c39a09d`(e20aff1 대비 `specs/` 문서만 다름), Done.** 고정 순서(test-pipeline 프론트)를 같은 HEAD에서 끝까지 통과했다. e2e는 1·2차 실패 뒤 "같은 단계부터 다시" 규칙으로 e2e만 재실행했다(앞 단계 이후 코드 변경 0).

| 단계 | 결과 |
|---|---|
| lint · typecheck (00:01) | 둘 다 exit 0 |
| `pnpm test` (vitest `--coverage --pool forks --maxWorkers 1`) | `Test Files 80 passed (80)`, `Tests 405 passed (405)`, 525.53s. Statements 100% (1344/1344), Branches 100% (1193/1193), Functions 100% (394/394), Lines 100% (1173/1173) — 파일별 표는 모든 파일이 100%라 행 없이 출력. `waveform.ts` 구문 51/51·분기 18/18·함수 11/11 |
| `pnpm build` | exit 0 (e2e webServer도 `pnpm build && pnpm start`로 다시 빌드) |
| Playwright 42개 한 번에, 필터 없음 (01:07) | **`42 passed (2.6m)`, exit 0**, 로그의 `database is locked` 0회 |

- e2e 구성(저장소 밖 임시 설정, 제품·테스트 파일 수정 없음): 프론트 Next·Chromium은 Windows, 백엔드는 WSL Ubuntu 24.04의 `git archive e20aff1` 스냅샷(추적 파일 951개 바이트 일치 재확인)을 `multiprocessing` **spawn** 시작 방식으로 띄운 uvicorn(같은 앱·호스트·포트). 메일 outbox는 스펙이 읽는 Windows `data/e2e-mail`, `data-root`·`song-suggestions`가 부르는 `uv`는 WSL 스냅샷 venv·같은 e2e DB로 넘기는 shim. E2E 값은 `e2e-env.ts`와 같고 DB는 매 실행 새로 seed한 격리 파일, 실제 SMTP·실데이터 없음.
- 2차(00:44) 실패 `email-auth.spec.ts:18`("Missing expected mail link", 41/42) 진단: 같은 구성으로 그 스펙만 수정 없이 돌리면 통과했고, forgot 요청은 `204`, 메일 파일은 인증→재설정 순서로 2개 생겼다(관찰기는 개수·파일명 시각·링크 경로 종류만 기록). 원인 후보는 **WSL 벽시계의 비단조성**이다. 관찰 중 WSL `CLOCK_REALTIME`이 `CLOCK_MONOTONIC` 대비 약 30초마다 −2.4초씩 계단 보정됐고(Windows 대비 톱니 −1.6~+0.6초, timesyncd 활성), outbox 파일명은 WSL `datetime.now(UTC)` 마이크로초라서 두 메일 사이(약 0.6초)에 보정이 끼면 재설정 메일 이름이 인증 메일보다 앞으로 정렬되어 스펙이 인증 메일을 "최신"으로 읽는다. 재현으로 확정하지는 않았다(시계 변경 금지). 하이브리드 환경 특유 조건이고 091 변경(`waveform.ts`, import 없음)과 무관하다.
- 한계: (1) 백엔드 WSL·프론트 Windows 혼합이라 `pnpm test:e2e` 그대로의 단일 플랫폼 실행이 아니다. (2) spawn은 리눅스 기본(fork)과 다른 시작 방식이다. 1차(00:01, fork) 실행의 SQLite `database is locked` 50회에 대한 **"멀티스레드 uvicorn 부모를 fork한 자식 프로세스가 DB 디스크립터·잠금을 상속한다"는 가설은 미해결**이다(포트 18767 스모크에서는 fork도 재현 안 됨). 리눅스 운영에서 같은 결함이 나는지는 091 범위 밖 후속 확인 대상이다. (3) outbox 메일 정렬이 벽시계에 의존하는 점은 e2e 테스트 쪽 취약점으로만 기록한다.
- specs/README.md 현황 갱신은 이 검증 세션 범위 밖이라 하지 않았다.
- 원문 로그(gitignore): `.agent-reports/091-final-20261223-000141-*.log`(lint·typecheck·test·build), `.agent-reports/091-retry3-20261223-010725-e2e.log`(42 passed), `.agent-reports/091-retry-20261223-004422-*`(2차 실패).
