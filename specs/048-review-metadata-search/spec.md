---
id: "048"
title: 블라인드 검수의 표기 차이 검색과 명시적 곡 선택
status: Done
milestone: M4
domains: [REC, UI]
prd: [FR-15, FR-16, NFR-08, NFR-10]
depends_on: ["044", "047"]
---

# 048 블라인드 검수의 표기 차이 검색과 명시적 곡 선택

047 후속의 두 입력 의미 확인은 아직 대기 중이다. 그 답변과 독립적으로 진행 가능한 검색 개선이다.
현재 blind_044.html의 연속 문자열 includes 검색은 악센트·구두점·단어 순서·작은 오타 때문에
실제로 있는 곡을 못 찾게 한다. 검색 실패를 카탈로그 부재로 해석할 수 있어 라벨 품질을 해친다.

- R1(FR-15,FR-16): 동결 packet의 제목/가수만 검색한다. 정규화는 검색에만 사용하며 원문/곡 ID를 보존한다.
- R2(FR-16,NFR-10): 악센트/구두점/순서 차이를 허용하고 ASCII 4자 이상 단어 하나의 1문자 오타를 제안한다.
  결과를 자동 정답·자동 선택·과거 라벨 정정으로 사용하지 않는다. 버전/가수 정보는 삭제하지 않는다.
- R3(FR-16,NFR-08): 목록 검색과 직접 입력에 같은 검색을 제공하고, 직접 입력 결과는 명시적 버튼으로만 곡 ID를 선택한다.
- R4(NFR-10): loading/empty/error/normal 및 응답 순서 역전/항목 이동을 처리한다. 기존 봉인과 최초 결과의 SHA를 보존한다.

| AC | Given / When / Then | R | 티어 |
|---|---|---|---|
| AC-1 | 표기 차이가 있는 검색어로 검색하면 원문 ID/제목/가수와 match_kind를 반환하고 입력 카탈로그는 불변 | R1,R2 | unit |
| AC-2 | 오타 단어가 둘이거나 짧은/비ASCII 오타면 제안하지 않으며 정확 후보 우선·안정 순서·최대60·빈검색·길이 검증 | R2 | unit |
| AC-3 | 실제 로컬 GET 검색시 metadata만 반환, 부적절 query422/외부Host403/비공개파일404, 검색 전후 판정/봉인 불변 | R1,R4 | e2e |
| AC-4 | 목록 검색시 loading/empty/error/normal을 표시하고 철자 제안을 구분하며 자동 곡 선택 없이 오래된 응답 무시 | R3,R4 | 합성 DOM/브라우저 |
| AC-5 | 직접 입력시 제안만 표시하고 명시적 선택후에만 catalog ID로 전환하며 저장 전 서버 라벨은 불변 | R3 | 합성 DOM/실제 HTTP |
| AC-6 | 실화면375px/라이트/다크와 정상 검색을 확인하고 기존047/046 봉인SHA 및 별도 E/F 증거를 보존 | R4 | 실자료/브라우저 |

미결 사항: 없음.
ML 모델/거리/임계값/정답 매핑/카탈로그 확장/온라인 검색/020·021은 범위 밖이다.
외부 사용자 리소스가 없는 loopback 도구로 앱 인증401/소유권404는 해당하지 않으며 기존Host 방어를 유지한다.

## 검증 기록
2026-11-24, 구현전 f2b33cd..fddefbd의 고정7단계를 통과했다.
ruff check/370files format/mypy67 source files → unit637 passed → integration170 passed →
전체807 passed,7 deselected(2890 Stmts/0 Miss/572 Branch/0 BrPart/100%) →
e2e6 passed,1 skipped,807 deselected. skip은 기본경로 PANNs checkpoint 부재다.
독립 HTML Node/jsdom3 passed, Next 앱은 변경하지 않았다.

| AC | 실행 근거 | 결과 |
|---|---|---|
| AC-1 | test_search_handles_spelling_without_changing_identity의21 parameter | 원문/ID 불변, 한글/악센트/구두점/오타·버전·동명이곡 구분 |
| AC-2 | test_search_preserves_limits_order_and_validation | 정확 우선/안정순서/60개/빈검색/200자/제한검증 |
| AC-3 | test_catalog_search_is_metadata_only_and_does_not_rewrite_seals | 실제HTTP200/422/403/404, metadata-only, 판정/봉인bytes불변 |
| AC-4 | Node DOM 목록상태/경합 및 복원선택 테스트2개 | 로딩/빈/에러/정상·이동/전환/응답역전·표시최대60·선택해제 보존 |
| AC-5 | Node 직접입력 테스트, 별도synthetic UI 실제 저장 | 원문유지/명시적ID선택/저장전불변, 실제HTTP저장ID 확인 |
| AC-6 | 048-evidence.py/verification.json, Orca screenshots/console, F SHA | 보호199파일동일·실제8768/저장5개·375px/라이트/다크·콘솔0·백업24파일 |

계약/설계대조: 모델/정답 resolver/ReviewDocument/DB/ERD/앱API는 변경하지 않았다.
신규src 순수검색은58 Stmts/0 Miss/18 Branch/0 BrPart/100%, strictmypy 통과다.
금지타입·계층역의존·단일구현추상화를 추가하지 않았다. standalone HTML은 DOM 행동/실브라우저 검증이며
Next/Vitest의 계측대상이 아니다. 전체 파일별 원문은 `.agent-reports/048.md`에 남겼다.
empty/error는 합성DOM으로 검사했고 실제 서버장애를 만들지 않았다. 브라우저에서 곡 정체를 청취확정하지 않았다.
047의 두입력 의미확인은 여전히 pending이며 검색결과로 known/정답으로 승격하지 않았다.
상세 결과는[REPORT.md](REPORT.md), 후속의 정확한 경계는[HANDOFF.md](HANDOFF.md).
