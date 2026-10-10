---
name: spec-verify
description: Stage 4 of setlister's SDD flow. Verifies a fully implemented spec end to end — runs the fixed test-pipeline, maps every acceptance criterion to a passing test, checks the contract against the code, exercises the UI in the browser for frontend specs, then records the verification in spec.md and marks the spec Done. Use after spec-implement; normally invoked by the sdd skill.
---

# 4단계 — 테스트·검증

입력: 모든 태스크가 체크된 `In Progress` 스펙. 끝나면 status `Done`.

## 1. 전제 확인

- tasks.md의 모든 체크박스가 체크됨 (RED `N/A` 표기 허용).
- `git status`에 이 스펙의 미커밋 변경이 없다.
- 시작 커밋을 기록한다: 이 스펙의 첫 구현 커밋의 부모 (`git log --oneline`에서 확인).

## 2. 전체 테스트

[test-pipeline 스킬](../test-pipeline/SKILL.md)을 Skill 도구로 호출해 고정 순서를 그대로 실행한다. 이 스펙이
건드린 쪽(백엔드·프론트)은 **e2e까지 전부**. 결과는 CONTRIBUTING.md 5.5 형식의 원문 수치로 확보한다.

## 3. 수용 기준 대조

spec.md의 AC마다 tasks.md에서 연결된 테스트를 찾아, 2번 실행에서 **실제로 실행되고 통과했는지** 확인한다
(pytest `-v` 출력, vitest·playwright 출력에서 테스트 이름 확인). 표로 남긴다.

| AC | 테스트 | 결과 |
|---|---|---|

실행 목록에 없는 테스트(이름 불일치, 마커 누락으로 빠짐)는 실패로 친다.

## 4. 계약 대조

contract.md와 실제 코드를 비교한다.
- API: 경로·메서드·상태 코드·응답 필드 이름(camelCase alias)·에러 `detail` 문자열이 `api/routers/*`, `api/schemas.py`와 같은가.
- 화면: 계약의 상태(로딩·빈·에러·정상)와 문구가 컴포넌트에 있는가.
- 도메인 계약·ERD와 ORM 모델이 같은가.
- CONTRIBUTING.md 3.1 설계 원칙: 이 스펙의 diff에 `Any`·맨 컬렉션·`# type: ignore`(TS `any`·`@ts-ignore`),
  문자열 상태 리터럴, 도메인 → `setlister.api` import, 구현이 하나뿐인 새 추상화가 없는가.
다르면 실패다 (어느 쪽이 맞는지는 spec-define 기준 — 계약이 기준).

## 5. 화면 확인 (스펙에 UI 도메인이 있을 때)

- `.claude/launch.json`의 `backend`·`frontend`로 preview_start. 로그인이 필요한 화면은 e2e CLI(007,
  `SETLISTER_E2E=1 uv run python -m setlister.api.e2e_session`)로 받은 토큰을 쿠키로 넣거나, 로그인 없이 볼 수 있는 상태만 본다.
- 계약의 상태 중 재현 가능한 것을 직접 띄워 본다. 콘솔 에러가 없어야 한다.
- 라이트·다크(`resize_window` colorScheme), 375px 폭에서 깨지지 않는지 본다.
- 증거로 스크린샷을 남긴다 (사용자에게 보여줌).
- 브라우저로 확인할 수 없는 부분은 "확인 못 함"이라고 명시한다 — 확인했다고 쓰지 않는다.

## 6. 실패하면

- 원인을 찾고, spec-implement 규칙으로 tasks.md 끝에 `T<n> fix: …` 태스크를 추가(연결 AC 표기)해 RED → GREEN → 커밋.
- 2번부터 다시. **최대 두 번.** 그래도 실패하면 멈추고 무엇이 왜 실패하는지 보고한다.

## 7. 통과하면

1. spec.md "검증 기록"에 채운다: 날짜, 커밋 범위(`<시작>..<끝>`), 백엔드·프론트 `N passed`와 커버리지, 3번 AC 표,
   4번 결과, 5번 화면 확인 내용(스크린샷 설명, 확인 못 한 것).
2. status `Done`. specs/README.md 현황을 Done으로, "다음 차례"를 갱신.
3. 커밋: `docs(spec): verify <NNN> <짧은 제목>`.

## 완료 기준

- [ ] test-pipeline 전 단계 통과 (원문 수치 기록)
- [ ] 모든 AC가 실행된 테스트로 통과
- [ ] 계약·ERD와 코드 일치
- [ ] UI 스펙이면 브라우저 확인 + 스크린샷
- [ ] 검증 기록 작성, status Done, README 갱신, 커밋됨
