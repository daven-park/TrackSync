---
name: spec-define
description: Stage 1 of setlister's SDD flow. Writes or validates specs/<NNN>/spec.md and contract.md from the PRD, ERD, domain contracts and wireframe analysis, updates those source documents when the feature changes them, and resolves open questions with the user. Use when defining a new feature spec or checking an existing one before planning; normally invoked by the sdd skill.
---

# 1단계 — 스펙 정의

산출물: `specs/<NNN>-<이름>/spec.md`, `contract.md` (형식은 `specs/_template/`). 끝나면 status `Ready`.

## 항상 먼저 읽는 것

- [docs/prd.md](../../../docs/prd.md) — 요구사항 FR·비기능 NFR
- [docs/erd.md](../../../docs/erd.md) — 데이터
- [docs/contracts/README.md](../../../docs/contracts/README.md) + 관련 `docs/contracts/domains/*.md` — 공통 규칙·도메인 불변식
- [specs/README.md](../../../specs/README.md) — 번호·의존·현황
- UI가 있으면 [docs/wireframe-analysis.md](../../../docs/wireframe-analysis.md), [DESIGN.md 11장](../../../DESIGN.md), 해당 와이어프레임 이미지
- CONTRIBUTING.md 5.2 — 테스트 티어 기준
- **관련 코드** — 배경과 계약은 실제 코드를 읽고 쓴다. 추측으로 쓰지 않는다.
- **`tests/test_architecture.py`** — 백엔드 계약을 쓰기 전에 계층·의존성 규칙을 확인한다(예: `api`·`ingest`·`db`는 `numpy` 등 ML 라이브러리 금지, 082에서 이걸 어겨 Codex가 멈췄다).

## 절차 (새 스펙)

1. 번호: 현황 표와 ML 보류 표에서 쓰이지 않은 다음 번호. 디렉터리 `specs/<NNN>-<kebab-이름>/`, 템플릿 복사.
2. frontmatter: `status: Draft`, milestone, domains, prd(FR id), depends_on.
3. **배경**: 지금 무엇이 안 되는지, 어느 파일·함수 때문인지.
4. **요구사항 R**: 한 문장씩, 검증 가능하게. 각 R은 PRD의 FR에 연결된다. 맞는 FR이 없으면 PRD에 FR을 추가하자고
   사용자에게 묻는다 (PRD가 기준 문서다).
5. **수용 기준 AC**: Given / When / Then, AC 하나 = 동작 하나, 티어(unit/integration/e2e) 표기.
   - API가 있으면: 성공, 검증 실패(422), 비인증(401), 남의 리소스(404) AC를 빠뜨리지 않는다.
   - 화면이 있으면: 로딩·비어 있음·에러·정상 상태와 주요 상호작용 AC, 그리고 실제 백엔드로 도는 e2e AC 하나 이상.
   - 비기능(보안·저작권 NFR)이 걸리면 그것도 AC로.
6. **contract.md**
   - API: 메서드·경로, 인증, 요청 JSON 예시, 응답 JSON 예시 + 필드 표(타입·nullable), 에러 표(상태·조건·본문).
   - 화면: 파일 경로, props 타입, 상태 표(무엇을 보여주는지), 상호작용(동작 → API → 결과), 사용자 문구(한국어).
   - 내부 인터페이스: 함수 시그니처와 위치.
7. **기준 문서 갱신** (같은 커밋)
   - 데이터가 바뀌면 `docs/erd.md` (다이어그램 + 테이블 정의 + 상태 열).
   - 도메인 규칙·포트가 바뀌면 `docs/contracts/domains/*.md`.
   - 새 엔드포인트면 `docs/contracts/README.md` 색인.
8. **일관성 검사** — 하나라도 어긋나면 고친다.
   - 공통 규칙: camelCase, 상태 코드 표, 에러 본문 형식, 소유권 404.
   - 도메인 불변식·상태 전이를 위반하지 않는다.
   - 와이어프레임 분석에서 MVP로 분류된 요소만 넣는다 (Post-MVP·제외 항목이 섞이면 뺀다).
   - DESIGN.md 11장 문구 원칙 (실측하지 않은 수치, "핑거프린팅" 표현 금지).
   - ML/DL 모델·학습 데이터가 필요하면 그 부분은 ML 보류로 분리하고, 모델과 무관한 부분만 스펙에 남긴다.
9. **미결 사항**: 사용자가 정해야 하는 것만 AskUserQuestion으로 묻는다 (추천안 첫 번째, "(권장)"). 코드·문서로
   답할 수 있는 건 직접 정한다. 답을 반영하고 "미결 사항: 없음".
10. status `Ready`. specs/README.md 현황 표에 행 추가/갱신 (의존·status).
11. 커밋: `docs(spec): define <NNN> <짧은 제목>` — 스펙·PRD·ERD·계약 문서만 스테이징 (`git add -A` 금지).

## 확인 모드 (이미 Ready 이상인 스펙)

- 8번 일관성 검사와 "미결 사항: 없음", 모든 AC 티어 표기, contract.md 존재만 확인한다.
- 그 사이 코드가 바뀌어 배경·계약이 틀려졌으면(예: 선행 스펙이 함수 이름을 바꿈) 고치고
  `docs(spec): update <NNN> …`로 커밋. 고칠 게 없으면 아무것도 바꾸지 않고 "통과"만 보고한다.

## 완료 기준

- [ ] 모든 R이 FR에 연결, 모든 AC가 R에 연결되고 티어가 있다
- [ ] contract.md가 AC가 말하는 모든 응답·화면 상태를 정의한다
- [ ] ERD·도메인 계약·계약 색인이 스펙과 일치한다
- [ ] 미결 사항 없음, status Ready, README 현황 갱신, 커밋됨
