# TrackSync 프론트엔드

Next.js와 React로 로그인, 영상 제출, 라이브 녹화, 분석 결과 검수와 트랙리스트 편집 화면을 제공한다.

## 로컬 실행

Node.js 22와 pnpm을 사용한다. 저장소 루트에서 [백엔드 실행 안내](../README.md#실행)에 따라 API를 시작한 다음 다른 터미널에서 실행한다.

```bash
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend dev
```

브라우저에서 `http://localhost:3000`을 연다. [API 주소](src/lib/auth.ts)는 기본값이 `http://localhost:8000`이다. 다른 주소를 사용하려면 실행 또는 빌드 전에 `NEXT_PUBLIC_SETLISTER_API_URL`을 지정한다. 같은 출처로 배포할 때는 `/api`를 사용한다. SMTP와 OAuth 비밀값은 백엔드에서만 관리한다.

## 검증

```bash
pnpm --dir frontend lint
pnpm --dir frontend typecheck
pnpm --dir frontend test
pnpm --dir frontend build
```

브라우저 테스트는 로컬 개발 서버를 종료하고 3000, 8000 포트가 비어 있을 때 `pnpm --dir frontend test:e2e`로 실행한다. [Playwright 설정](playwright.config.ts)과 [테스트 지침](../CONTRIBUTING.md)을 참고한다.
