# 065 태스크

기존Music-only/provider metadata검증·고정2창을재사용한다. 실자료/합성I/O는pytestcoverage와별도다. 각태스크ruff→format→mypy→pytest-q100%,최종고정7단계.

### T1 세 곡의 점수 없는 공식 metadata를 수집한다
- AC: AC-1
- 테스트: 합성 I/O·E2E — .agent-reports/065-discovery-control.py / 제목·가수·버전filter/locale후보·응답SHA/실패·실제3곡network
- 수정 파일: scripts/discover_065.py
- 커밋: `feat(experiment): archive official coverage-source metadata`
- [x] RED — discover_065 없음 ModuleNotFoundError
- [x] GREEN — 정확제목/가수/앨범·Uru/JO YURI/버전거절·동일ID locale·실제3곡Music/Apple/metadata응답SHA·추론0
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T2 검증된 제공자 ID와 참조 창을 고정한다
- AC: AC-2
- 테스트: 합성 I/O·E2E — .agent-reports/065-plan-control.py / ATV/동일ID/이중언어정확결합/앨범/길이/버전/중복·보류/고정2창/810행보존·재사용/변조거절
- 수정 파일: scripts/prepare_065.py, scripts/prepare_065_bilingual.py
- 커밋: `feat(experiment): lock the metadata-qualified coverage reference plan`
- [x] RED — prepare_065 없음 ModuleNotFoundError
- [x] GREEN — strict2/held1보존·동일ID이중언어정확결합조건3ready·408/816사전계획·가수/앨범/길이/ATV/버전거절·기존810불변·재사용/변조거절
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

### T3 추론 전 참조 계획의 계보를 보존한다
- AC: AC-3
- 테스트: 합성 I/O·E2E — .agent-reports/065-publication-check.py / nativeTrace/Issue·추론0/Dataset0/부모불변·재게시0/F/SQLite/bundle
- 수정 파일: scripts/log_065.py, specs/065-official-coverage-source-plan/REPORT.md, HANDOFF.md
- 커밋: `feat(tracking): preserve the qualified coverage-source plan`
- 유형: 확인 테스트 — 기존native연동; 결과/인계문서파일수예외
- [x] RED — N/A — 기존native연동 확인 테스트
- [x] GREEN — metadataTrace3+요약/Issue·추론0/Dataset0·부모16/9/12·2563/199/strict58SHA불변·재게시0/F255SHA·SQLite39run
- [x] VERIFY — ruff/format/mypy76·986 passed/100%
- [x] COMMIT

| AC | 태스크 |
|---|---|
| AC-1 | T1 |
| AC-2 | T2 |
| AC-3 | T3 |
