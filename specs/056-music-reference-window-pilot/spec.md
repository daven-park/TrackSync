---
id: "056"
title: 공식 Music 6곡의 고정 참조 구간 탐색 비교
status: Done
milestone: M4
domains: [REC]
prd: [FR-15, NFR-01, NFR-10]
depends_on: ["054", "055"]
---

사용자가055의 NEXT_CONDITION.md 중 참조 구간 보강 실험을 선택했다.
결정 원문/제안 SHA는 E:/TrackSync/experiments/decisions/056-reference-window-pilot.json에 보존했다.
현재 preview offset은 미확인이며 참조가 실패 원인이라는 확정은 없다.

- R1(FR-15): 지정6곡의 공식 YouTube Music ATV 음원 metadata를 검증·보존한다.
  제목/아티스트/앨범·버전/길이가 불명확하면 보류하며 일반 영상으로 대체하지 않는다.
- R2(FR-15): 음원길이1/3·2/3 중심20초를 점수와 무관하게 고정하고 곡당2벡터만 교체한다.
  기존405 ID/810개 예산, 나머지399곡, checkpoint/float32/seed33/batch1을 보존한다.
- R3(FR-15,NFR-10): 054 query12·strict/metadata 라벨을 재사용해 기존/새조건 순위·고정정책·보정정책·방송분리를 비교한다.
  사후 탐색/개발 결과이며 새학습·query추론·사람검수·독립95%증명·서비스승인은 없다.
- R4(NFR-01,NFR-10): 출처/선정식/코드/입력을 추론 전에 잠그고 실패·SHA·MLflow·E/F 복원계보를 보존한다.
  원본과 부모 결과를 변경하지 않고 임시오디오는 처리 후 지운다.

| AC | Given/When/Then | R | 티어 |
|---|---|---|---|
| AC-1 | 음원길이를 주면 1/3·2/3 중심20초 두창만 반환하며 불가능/비유한 길이를 거절한다 | R2 | unit |
| AC-2 | 같은곡당2행 교체시 ID/배열크기/타곡의 원문을 유지하며 미등록·중복·잘못된 벡터를 거절한다 | R2 | unit |
| AC-3 | metadata와 기존SHA를 검증해 출처/구간/코드/입력잠금을 먼저 생성하고 변조·중복실행을 검증한다 | R1,R4 | 합성/실자료 I/O |
| AC-4 | 확인된 음원만 GTX1080에서 고정2창을 추론하고 임시오디오삭제·실패·810예산을 보존한다 | R2,R4 | 실제 GPU/음원 I/O |
| AC-5 | 같은12query·라벨에서 기존결과를 재현하고 두조건의 순위/고정·재보정수락/방송분리와 회귀를 모두 기록한다 | R3 | 합성/실자료 I/O |
| AC-6 | 새 탐색run은 기존Dataset을 참조하며 부모불변·중복0·F/SHA/SQLite/bundle·한계를 남긴다 | R4 | native/실자료 I/O |

미결 사항: 없음.
6곡은 Magnetic, Hmm-cheat, odoriko, NO눈치, Candy, RUDE!로 고정한다(055 제안의 canonical ID).
출처를 확인하지 못한 곡은 보류하고 부분실행 수치를 분명히 보고한다. 다른곡 추가/창 재선정은 범위 밖이다.
UI/API/DB 스키마·020/021·모델학습·새정답은 변경하지 않는다.

## 검증 기록
2026-11-24. 정의/계획/구현 e387ace..c198ba6, 최종검증문서커밋은보고서에추가한다.
ruffcheck/formatcheck/mypy74통과. unit800 passed, integration170 passed,
전체970 passed/8 deselected,3254Stmts/0Miss/650Branch/0BrPart/100%.
e2e7 passed/1 skipped(실오디오선택실행)/970 deselected. e2e전8000/3000/8099free·실제DBsource행0.
UI/API/DB스키마변경없어브라우저/프론트검증대상아님. 엄격타입·도메인의존·계약일치.
GTX1080에서공식Music6곡12고정참조벡터추출,새query/정답/학습0/실패0·임시오디오0.
기존baseline 전체405순위·점수차0재현,405ID/810행 유지·399곡798행byte동일.
metadata top1 6/8→7/8·기존cosine채움4/8→5/8,재보정cosine6/8·방송분리5/8.
고정054정책채움2/8·Candy/RUDE점수하락·raw방송분리정밀도4/5·strict7도모두보존.
사후개발탐색이며독립95%증거아님. 이전7run/5Dataset/4Issue·dataset4DB테이블원문불변/재게시0.
F1132SHA·온라인SQLiteok30run·이전모델/검수복원계보유지. 최종bundle/source/보고E·F확인은close.py.

| AC | 실행 증거 | 결과 |
|---|---|---|
| AC-1 | test_reference_windows_use_fixed_duration_fractions | unit2/1·2 thirds 고정·짧은/비유한 거절 |
| AC-2 | test_reference_replacement_preserves_other_rows / rejects_invalid_budget | 추가unit13/원본·타곡bytes/ID·예산·dtype·shape·norm·유한값 |
| AC-3 | 056-prepare-control.py / 실제 prepare | 6 Music ATV/동일track locale·album·duration,7오염거절/입력변조거절/추론전잠금 |
| AC-4 | 056-extraction-check.py / 실제 GPU4회·재개 | 6곡12벡터/실패0/동일조건/임시오디오0/재개model0·변조거절/기존171·보호199불변 |
| AC-5 | 056-evaluation-control.py / comparison-check.py | baseline 전체405순위·점수차0/동일12query·라벨/399곡798행byte동일/strict7·metadata8/변조3종거절·재사용불변 |
| AC-6 | publication-check.py / backup.py / close.py | 새run·Trace6+1·Issue/부모7run·5Dataset·4Issue·4DB테이블불변/재게시0/F1132SHA·SQLiteok30run |
