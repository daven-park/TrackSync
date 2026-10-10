---
id: "024"
title: 진행 표시 정확도 — 단계 체크와 진행 바
status: Planned
milestone: M2
domains: [ING, UI]
prd: [FR-06]
depends_on: ["001", "010", "011"]
---

# 024 진행 표시 정확도 — 단계 체크와 진행 바

## 배경
결과 화면 `/jobs/[jobId]`가 진행 상황을 실제보다 많이 끝난 것처럼 보여준다. `segmenting`에서 청크 2/5가 끝났을 때 "분석 중 (2/5)" 옆에서
진행 바가 100%이고 단계 4개가 모두 ✓다. `downloading` 중에도 "다운로드"가 이미 ✓다 (011 검증 기록의 "알려진 잔여").

원인은 두 군데다.
- `GET /jobs/{id}`의 `steps`(`api/routers/jobs.py`의 `_steps`)가 "현재 단계까지 `done: true`"다. 이 규칙은 `docs/contracts/domains/ingestion.md`의
  "진행 표현 규칙"과 001 계약에 적혀 있다. 지금 진행 중인 단계도 ✓가 된다.
- 진행 바(`frontend/src/components/job-progress.tsx`)는 완료 단계 수 / 전체 단계 수(011 계약)라서, 위 규칙에서는 `segmenting`이 항상 4/4 = 100%다.
  청크 진행 `(2/5)`는 `progressText` 문자열에만 있고 구조화된 값으로는 `GET /jobs/{id}`에 없다 (`GET /jobs`에는 010부터 `progress`가 있다).

## 사용자 스토리
- 영상을 제출한 사용자로서 진행 바와 단계 체크가 지금 처리가 어디까지 왔는지 그대로 보여주길 원한다. 아직 많이 남았는데 거의 끝난 것처럼 보이지 않게.

## 요구사항
- R1. `GET /jobs/{id}`의 `steps`는 그 단계가 **끝났을 때만** `done: true`다. 지금 진행 중인 단계는 `false`다: `queued` 전부 false, `downloading` 대기열 등록만,
  `extracting_audio` 앞 둘, `segmenting` 앞 셋, `done`·`partial` 전부 true, `failed` 전부 false.
- R2. `GET /jobs/{id}`는 청크 진행을 구조화된 필드 `progress: {done, total} | null`로 돌려준다 (`GET /jobs`와 같은 모양, 청크가 없으면 null). 추가만 하는 변경이다.
- R3. 결과 화면의 진행 바는 `segmenting`이고 `progress`가 있으면 청크 진행(완료/전체, 예: 2/5 = 40%)을 보여준다.
- R4. 그 밖의 진행 중 상태(`queued`·`downloading`·`extracting_audio`, 그리고 `progress`가 없는 `segmenting`)에서는 진행 바가 완료 단계 수 / 전체 단계 수다.
  어느 경우든 바의 `aria-valuenow`·`aria-valuemax`는 화면에 보이는 값과 같다.

## 수용 기준
수용 기준 하나 = 테스트 하나 이상. 티어는 CONTRIBUTING.md 5.2 기준.

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given 상태 7가지(`queued`…`failed`)의 작업, When `GET /jobs/{id}`, Then `steps`의 `done`은 각각 `[F,F,F,F]`·`[T,F,F,F]`·`[T,T,F,F]`·`[T,T,T,F]`·`[T,T,T,T]`(`done`)·`[T,T,T,T]`(`partial`)·`[F,F,F,F]`(`failed`)이고 라벨은 4개 그대로다 | R1 | integration |
| AC-2 | Given 청크 3개(완료 2)인 `segmenting` 작업, When `GET /jobs/{id}`, Then `progress`는 `{"done": 2, "total": 3}`이고 `progressText`는 "분석 중 (2/3)"이다 | R2 | integration |
| AC-3 | Given 청크가 없는 작업, When `GET /jobs/{id}`, Then `progress`는 `null`이다 | R2 | integration |
| AC-4 | Given `progress`가 `{done, total}` 모양이 아닌 `GET /jobs/{id}` 본문, Then "작업 상태를 불러오지 못했어요"가 보이고 더 부르지 않는다 | R2 | unit |
| AC-5 | Given `segmenting`, `progress` 2/5, 단계 앞 셋만 true인 응답, Then 진행 바는 `aria-valuenow=2`·`aria-valuemax=5`·너비 40%이고, 앞 셋은 "완료", "세그먼트 생성"은 "대기"로 보인다 | R3 | unit |
| AC-6 | Given `queued`·`downloading`·`extracting_audio`·`progress`가 null인 `segmenting` 응답(단계 완료 0·1·2·3개), Then 진행 바는 완료 단계 수 / 4(`aria-valuenow`=0·1·2·3, `aria-valuemax`=4, 너비 0·25·50·75%)다 | R4 | unit |
| AC-7 | Given 실제로 제출한 작업의 상태 응답이 `segmenting` 2/5(앞 셋 완료)로 바뀐 화면, When 결과 화면을 열면, Then 진행 바가 2/5(`aria-valuenow=2`, `aria-valuemax=5`)이고 "세그먼트 생성"이 "대기"다 | R3 | e2e |

## 계약
[contract.md](contract.md). 도메인 계약: [docs/contracts/domains/ingestion.md](../../docs/contracts/domains/ingestion.md#진행-표현-규칙-화면이-의존).

## 데이터 변경
없음. (`progress`는 기존 `chunks`를 세어 응답에만 싣는다.)

## 범위 밖
- 업로드 작업의 "다운로드" 단계 표시를 따로 다루는 것. 지금 `_steps`는 플랫폼을 구분하지 않고 업로드 작업은 `downloading`을 거치지 않으므로
  (`queued` → `extracting_audio`) `extracting_audio`에서 "다운로드"가 ✓가 되는 건 지금과 같다. 구분이 필요해지면 따로 정한다.
- 홈 목록(`job-list.tsx`)의 표시 변경 — 목록은 이미 `progress`로 바를 그린다.
- 처리 시간 예측, 단계별 세부 진행률.

## 미결 사항
없음.

## 검증 기록
spec-verify가 채운다.
