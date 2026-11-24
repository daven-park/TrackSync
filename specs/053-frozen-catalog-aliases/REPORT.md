# 053 결과

검수 검색이 동결된 제공자 제목·가수 표기도 찾는다. 전체 405곡에 동일한 ID 연결 규칙을 적용해
별칭 55개를 보충했고, 350곡은 기존 표기와 같아 추가하지 않았다. 새 곡/참조/정답은 만들지 않았다.
모델 점수·현재 청취 구간·사람 라벨을 읽어 별칭을 고르지 않았다. 온라인 API도 새로 호출하지 않았다.

| 항목 | 결과 |
|---|---:|
| canonical catalog | 405곡 유지 |
| 제공자 별칭 / 기존과 동일 | 55 / 350 |
| 실제 HTTP 별칭 전수 검색 | 55/55 ID 유지 |
| 중복 결과 / 실제 저장 판정 | 0 / 0 |
| 원래052 파일 / 기존 보호 파일 | 56 / 199개 불변 |
| 부모 run / Dataset / Issue | 5 / 4 / 2개 불변 |
| 새 추론 / 성능 평가 / MLflow run·Dataset | 모두 0 |

별칭이 매칭되어도 응답은 기존 canonical ID/title/artist다. 결과 하나여도 사용자가 직접 선택해야 한다.
이 수치는 검색 연결 검증이며 음악 인식 정확도 100%라는 뜻이 아니다.

원문은 `E:/TrackSync/experiments/review-047/reference-plan.json`의 동결본이다.
SHA `5ca653c1e392e7153e919b9a70457f1a634ec17a38855d5d568c9cbaed9ea92c`.
별칭 SHA `d0d588c865e9429b0b48d8a9f5fb3e342c7d5620fd0c233fb37c6d7be242131f`.
052 packet SHA는 `deea05e8310f4ff4ab663c3b86d1f1b2759545d74eff15d074097c7f2351fe6c`로 동일하다.
별칭/원문/manifest는052 root의 별도 sidecar이고 packet-manifest/ReviewPacket을 수정하지 않는다.
E053에 복사와 code SHA를 보존하고 F `20261124-122500-053`에서 해시 검증한다.
MLflow의 최신DB/artifact는052 백업 계보이며,052에 보존된 당시 UI/server 코드는 그대로 유지한다.
현재 별칭 연결 코드의 재현 버전은053 Gitbundle과 conditions.json이다.

합성 I/O 17검사에서 정확ID/원문보존/입력불변/재사용/빈표기·외부ID·중복ID·변조/다른packet·부분파일 거절을 확인했다.
기존서버 회귀 및 새 별칭 HTTP e2e는3 passed, Node DOM4 passed다. 태스크 전체900 passed,
3094 Stmts/0 Miss/616 Branch/0 BrPart/100%를 유지했다. 최종 고정7단계와 전체 커버리지 원문은
spec.md 및 `.agent-reports/053.md`에 보존한다.

실제8770 서버는 이 세션이 만든 것만 재시작했다. 실제 자료는0/12·청취확인 미체크다.
UI 검색은 synthetic root에서 시험했다. 한글 제목·가수→canonical결과1개·선택빈값,
375px 양테마/가로넘침 없음/콘솔오류0을 확인했다. 추가 판정 저장은 하지 않았다.
전체 캡처 첫 시도는 입력란으로 스크롤된 상태에서 잘못 이어 붙어 증거에서 제외했고,
DOM form1개/scrollY0을 확인한 뒤 양테마 전체 PNG를 다시 촬영했다.

첫 e2e RED 명령은 기본 marker 때문에 제외되어 증거로 쓰지 않았다. `-m e2e`로 실제 선택한 뒤
별칭검색0!=1 실패를 확인하고 구현했다. HTTP 보조검사에서는 Windows 기본인코딩과 비ASCII URL
오류를 고쳐 UTF-8 읽기·URL인코딩으로55개 전수검사를 통과했다. 이 실패로 실제 자료를 변경하지 않았다.

자동 보정·서비스 승인은 아직 아니다. 다음 사람 작업은 [052 USER_ACTIONS](../052-fresh-calibration-review/USER_ACTIONS.md)의
새12개 청취/판정/봉인이다. 기존62개나 봉인한5개를 다시 하지 않는다. 정밀도95%는 향후 독립 검증 목표다.
