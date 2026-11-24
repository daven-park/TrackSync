# 059 전송 실패 복구 계약

원래 `review-059`에서 Rain Drop/Yours/Fantastic Baby의6벡터는 성공했으나
Heartbreaker `2yOK-KBod6A`는전송/재시도 모두Video unavailable이며 원래Music 응답도UNPLAYABLE이었다.
원래 source-plan/실행코드·lock/실패로그/부분벡터는 수정하거나 지우지 않는다.
아직 새참조를 쓴query 점수는 계산하지 않았다.

`scripts/resume_059.py`는 별도 `reference-059-recovery-discovery`와 `review-059-recovered`를 생성한다.
원래 발견 응답을 복사하되 실패control lookup은 excluded에 원문 그대로 보존한다.
그 결과 control은held가 되고 나머지3source의 선택/창/모델/정책은 원래와 정확히 동일해야 한다.
다른음원/다른창/다른모델을 대체하지 않는다. 새 실행/평가코드 lock도 점수 계산 전에 생성한다.

완료된3parts만 복사 재사용한다. 원래 NPZ/SHA와 old source/model/embedding code/창의 동일성을 검증한다.
원래 metadata를 provenance에 보존하고 자식 metadata에는 새 조건 lock/plan으로의 연결과
reused=true·원래 실행lock/metadata SHA를 명시한다. 이 재연결은 새 추론이 아니다.
복구 receipt에는 원래 시도 전체 파일 SHA·새 lock·재사용6벡터/새추론0·보류 사유/유효402곡804행 불변을 남긴다.
기존 extractor의 부분 검증도 통과해야 한다. 결과의new_reference_vectors=6은058대비 새벡터이며 복구에서 새로 추론한 값이 아니다.

수락정책/정답/새source 점수를 보고복구 조건을 고르지 않는다. baseline/재사용 검증·개발 비교·통계적 승인false는 원래 계약과 같다.
복구 원문/코드/원래 시도 스냅샷은 새 manifest의 발견 입력 안에 동결하고, 추후게시/백업에도 포함한다.
역사적인 원래4곡 시도와 실제3곡 완료 조건을 구분해서 보고한다.
active root는 `.agent-reports/059-active-root.json` 및최종HANDOFF에명시한다.

미결 사항: 없음. 재생불가 source 보류와검증된계산재사용은 제품/모델/데이터 확장 결정이 아니다.
