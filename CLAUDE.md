# setlister (서비스명 TrackSync)

- 기능 작업 요청(스펙 번호, "진행해줘", 새 기능)은 **sdd 스킬**로 처리한다: 스펙 정의 → 태스크 정의 → 구현 → 검증.
  단계를 건너뛰지 않는다.
- [specs/README.md](specs/README.md)의 **ML 보류**(017~021)는 자동으로 구현하지 않는다 — 모델·데이터 결정을 먼저 묻는다.
- 기준 문서: [docs/prd.md](docs/prd.md), [docs/erd.md](docs/erd.md), [docs/contracts/](docs/contracts/README.md),
  [specs/](specs/README.md). 구현이 문서와 다르면 문서를 먼저 고친다.
- 개발 규칙은 [CONTRIBUTING.md](CONTRIBUTING.md) — TDD, 100% 커버리지, 테스트 티어, 태스크 1개 = 커밋 1개.
