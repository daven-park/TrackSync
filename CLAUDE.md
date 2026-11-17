# setlister (서비스명 TrackSync)

- **지금 브랜치에서 할 일**: [specs/README.md](specs/README.md) "다음 차례"가 가리키는 스펙에 `HANDOFF.md`가 있으면 그 목표·멈출 지점을 따른다.
- 기능 작업 요청(스펙 번호, "진행해줘", 새 기능)은 **sdd 스킬**로 처리한다: 스펙 정의 → 태스크 정의 → 구현 → 검증.
  단계를 건너뛰지 않는다.
- [specs/README.md](specs/README.md)의 **ML 보류**(017~021)는 자동으로 구현하지 않는다 — 모델·데이터 결정을 먼저 묻는다.
- 기준 문서: [docs/prd.md](docs/prd.md), [docs/erd.md](docs/erd.md), [docs/contracts/](docs/contracts/README.md),
  [specs/](specs/README.md). 구현이 문서와 다르면 문서를 먼저 고친다.
- 개발 규칙은 [CONTRIBUTING.md](CONTRIBUTING.md) — TDD, 테스트 티어, 태스크 1개 = 커밋 1개.
- **커버리지 100%**(백엔드 라인·브랜치, 프론트엔드 라인·브랜치·함수·구문)를 유지한 채로만 커밋한다 (5.3).
- 설계는 CONTRIBUTING.md **3.1** — 객체 지향·SOLID, ML 모델은 Protocol 뒤, 도메인은 `setlister.api`에 의존하지
  않음, **`Any`·맨 컬렉션·`# type: ignore` 금지**(TS는 `any`·`@ts-ignore` 금지). 단, 구현이 하나뿐인 추상화는 만들지 않는다.
