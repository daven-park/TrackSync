---
name: sdd
description: Spec-driven development flow for setlister. Takes a spec number or a feature request and runs spec-define → spec-tasks → spec-implement → spec-verify in order, gating each stage, until the feature is verified. Use whenever the user asks to build, implement, continue, or "진행" a feature or spec in this project (e.g. "002 진행해줘", "업로드 화면 만들어줘", "다음 스펙 진행해줘", "새 기능 추가해줘").
---

# SDD 흐름 (오케스트레이터)

기능 하나를 **스펙 정의 → 태스크 정의 → 기능 구현 → 테스트·검증**까지 끊지 않고 끝낸다. 각 단계는 별도
스킬이고, 이 스킬은 순서와 단계 사이의 관문만 책임진다. 단계를 건너뛰거나 순서를 바꾸지 않는다.

## 0. 대상 스펙 정하기

1. `specs/README.md`를 읽는다.
2. 요청 해석
   - 번호(`002`, `SPEC-002`) → `specs/002-*/`.
   - "다음 스펙" → 현황 표에서 status가 Done이 아니고 `depends_on`이 모두 Done인 첫 스펙.
   - 기능 설명 → 현황 표·ML 보류 표·[wireframe-analysis.md](../../../docs/wireframe-analysis.md)에서 맞는 스펙을 찾는다.
     없으면 새 스펙이다 (1단계가 만든다).
3. **ML 보류**(README의 ML 보류 표, 017~021)에 해당하면 구현하지 않는다. 무엇이 막고 있는지(모델·데이터 결정)와
   그 결정에 필요한 정보를 보고하고 끝낸다.
4. `depends_on` 중 Done이 아닌 스펙이 있으면 멈추고 AskUserQuestion으로 묻는다 — 추천: "의존 스펙부터 진행".
   승인하면 의존 스펙에 대해 이 흐름 전체를 먼저 돌린 뒤 돌아온다.

## 1~4. 단계 실행

현재 `status`(spec.md frontmatter)로 시작 단계를 정하고, 단계마다 **Skill 도구로 해당 스킬을 호출**한다.
이미 지난 단계도 관문 확인을 위해 "확인 모드"로 한 번 호출한다 (산출물을 검사만 하고, 고칠 게 없으면 바로 통과).

| status | 1 spec-define | 2 spec-tasks | 3 spec-implement | 4 spec-verify |
|---|---|---|---|---|
| (없음) / Draft | 실행 | 실행 | 실행 | 실행 |
| Ready | 확인 | 실행 | 실행 | 실행 |
| Planned | 확인 | 확인 | 실행 | 실행 |
| In Progress | 확인 | 확인 | 이어서 (체크 안 된 태스크부터) | 실행 |
| Done | — | — | — | — (완료 보고만) |

## 관문 (다음 단계로 넘어가기 전에 이 스킬이 직접 확인)

| 넘어가는 곳 | 확인할 것 |
|---|---|
| 1 → 2 | spec.md "미결 사항"이 `없음`. 모든 AC에 티어. contract.md 있음. status `Ready` 이상 |
| 2 → 3 | tasks.md의 "수용 기준 → 태스크" 표가 spec.md의 AC를 빠짐없이 덮음. 모든 태스크에 테스트·수정 파일·커밋 줄. status `Planned` 이상 |
| 3 → 4 | 모든 태스크 체크박스(RED·GREEN·VERIFY·COMMIT) 체크. `git status`에 이 스펙 관련 미커밋 변경 없음. status `In Progress` |
| 4 → 끝 | status `Done`, spec.md "검증 기록" 채워짐, specs/README.md 현황 갱신 |

관문을 통과하지 못하면 그 단계 스킬을 다시 호출해 고치게 한다. 같은 관문에서 두 번 막히면 멈추고 보고한다.

## 멈추는 조건 (사용자에게 넘긴다)

- 사용자가 정해야 하는 미결 사항 → AskUserQuestion (추천안을 첫 번째로). 답을 받으면 반영하고 계속한다.
- 의존 스펙 미완료, ML 보류.
- spec-verify가 실패를 두 번 고치고도 통과하지 못함.
- 스펙 범위를 넘는 변경이 필요해 보임 → 새 스펙을 제안하고 멈춤.
- push·PR·원격 이슈 같은 외부 작업 → 이 흐름은 **로컬 커밋까지만** 한다. 하려면 사용자에게 따로 묻는다.

## 보고 (흐름이 끝났을 때)

1. 스펙 번호·제목, 단계별 결과 한 줄씩
2. 이번 흐름의 커밋 목록 (`git log --oneline <시작 커밋>..HEAD`)
3. 최종 검증 수치 (`N passed`, 커버리지 — CONTRIBUTING.md 5.5 형식 원문)
4. specs/README.md 기준 다음 차례 스펙
