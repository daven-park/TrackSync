---
id: "052"
title: 새 방송의 점수 없는 보정자료 검수 준비
status: Done
milestone: M4
domains: [REC, UI]
prd: [FR-15, FR-16, NFR-04, NFR-10]
depends_on: ["048", "051"]
---

# 052 새 방송의 점수 없는 보정자료 검수 준비

목표정밀도95%를선택했고051에서기존사후1/1의부적격을자동차단했다.
같은test를다시쓰지않고새calibration용라벨을얻을최소패킷/화면을먼저완성한다.
기존046에서수집한공개metadata는발견자료로재사용하지만점수/기존라벨로선정하지않는다.

- R1(FR-15): 공개chapter의제목컴포넌트/명시적괄호제목을동결catalog와정확히대조해유일한후보단서만얻는다.
  부분문자열With같은거짓매칭/버전제거/동명이곡임의선택을하지않으며단서는정답이아니다.
- R2(FR-16): 기존033/044·045/046·047영상을제외하고3새방송×4창(곡목단서2+균일대조2)을score-free로고정한다.
  모든창은unreviewed,모든source role은calibration이며새test/서비스95%증명이라고표현하지않는다.
- R3(NFR-10): 기존간편검수에보정전용목적을표시하고원래fuzzy검색/명시선택/인라인영상/직접청취확인·저장을유지한다.
- R4(NFR-04,NFR-10): 원문metadata/후보선정·제외/seed·SHA/미확인사항/실패를남기고오디오/점수/자동정답은추가하지않는다.
- R5(FR-16): 실제화면/영상/합성저장/원본불변/백업을검증한뒤에만사용자에게최대12개·음성240초의새청취를요청한다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 공개chapter파싱시정확제목/명시적대체표기만유일후보로남기고부분문자열·버전/애매함·비가창표기를제외 | R1 | unit |
| AC-2 | 새패킷생성시기존영상제외/3새source/12×20초/단서·대조비중복/동결405catalog/rolecalibration·미검수를고정 | R2,R4 | 합성/실자료 I/O |
| AC-3 | UI가all-calibration이면보정전용/서비스검증아님을표시하고mixed/test는기존상태를유지 | R3 | 합성DOM/브라우저 |
| AC-4 | 실제새로컬화면은영상3개연결/모바일·테마·콘솔/검색을확인하고합성root에서만저장,실제root는판정0 | R3,R5 | 실제HTTP/브라우저 |
| AC-5 | 재실행/변조거절·원래보호199파일/정답불변·E/F source/선정metadata·Gitbundle·후속작업을보존 | R4,R5 | 실제/합성 I/O |

미결 사항: 없음.
범위는검수준비까지다. 사람이곡/음성종류를판정하기전임베딩/threshold보정/새test평가를실행하지않는다.
모델/참조/카탈로그/020·021을변경하지않으며보정라벨로서비스목표95%를입증하지않는다.

## 검증 기록
2026-11-24. 구현 범위 e99404d..f56499d (정의/계획 포함), 최종 검증 문서 커밋은 이후 추가한다.
ruff check/format check 통과, mypy70파일 통과. 유닛716 passed, 통합170 passed,
전체886 passed/7 deselected, 3083Stmts/0Miss/612Branch/0BrPart/100%.
e2e6 passed/1 skipped(실오디오 선택실행)/886 deselected. Node DOM4 passed.
e2e 전8000/3000/8099비어있음, 실제DB source행0. 테스트는 격리 자료만 사용했다.
계약·엄격타입/도메인 의존 일치, ERD/제품 API/모델·참조 변경 없음.
Orca 모바일375px 양테마/iframe3 준비/console0/overflow없음, 실제0/12 유지.
밝은·어두운 전체스크린샷은 E:/TrackSync/experiments/review-052-support 및 F final-evidence에 보존한다.
음성 직접 청취에 의한 곡명 확정은 에이전트가 확인 못 했으며 사용자가 담당한다.
별칭 누락은 별도후속스펙으로 처리하고 봉인 전 추론/보정/평가를 실행하지 않는다.

| AC | 실행 증거 | 결과 |
|---|---|---|
| AC-1 | test_title_hints_require_explicit_unique_full_titles / test_title_hints_preserve_metadata_and_exclude_ambiguity | 18 passed |
| AC-2 | 052-control.py / prepare_052 실제 생성·재사용 | 합성/실자료 3영상·12창·240초·405곡·미검수·기존영상 제외·변조 거절 |
| AC-3 | review_search_ui.test.cjs all-calibration purpose is distinct from independent evaluation | 최종 Node 4 passed |
| AC-4 | Orca 실제8770/합성8771·052-http-final-state·052-real-ui-final·스크린샷 | 영상3 준비/375px 양테마/overflow false/console0/실제0·합성1 |
| AC-5 | 052-publication-check.py / 052-backup.py / close.py | 부모4run/3dataset/2issue·보호199 불변, 재게시0추가, F121SHA·SQLiteok |

