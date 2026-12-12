# 071 로컬 곡 추천 및 직접 확정 계약

## 저장과 인식
- 기존 로컬 실행 명령에 `--mode review`를 붙이면 활성화한다. 생략 또는 `--mode autofill`이면 020 정책을 쓴다.
- 020과 같은 오디오 범위와 정규화 cosine 순위를 사용한다. review 모드에서는 유효한 결과의 서로 다른 곡을 최대 3개 순서대로 저장한다. 020의 자동 채움 문턱은 review 모드에서 후보를 제거하는 데 쓰지 않는다. 점수는 UI에 노출하지 않는다.
- 추천 한 건은 불투명 UUID, `track_id`, 카탈로그 `song_id`, 제목·아티스트, `rank`로 구성한다. 오디오 정리 전 트랙과 함께 저장한다. 후보 재생성, 사용자 삭제, 시작·끝 시각 변경은 연결된 추천을 같은 트랜잭션에서 삭제한다.
- 추천이 저장된 미확정 노래 트랙의 `GET /timeline/{job_id}`에만 트랙의 `suggestions`가 나온다. 배열의 원소는 `{id, title, artist}`다. 추천이 없거나 제목이 있는 트랙은 기존 응답 모양을 따른다.

## 확정
`POST /jobs/{job_id}/tracks/{track_id}/confirm-suggestion`에 `{"suggestionId":"<uuid>"}`를 보낸다. 기존 세션과 소유권 검사를 사용한다.

| 응답 | 조건 |
|---|---|
| 200 | 현재 후보를 확정한 기존 TrackOut. title/artist는 저장된 후보에서 복사하고, confidence는 null, method는 segment로 남긴다. |
| 401 | 인증 실패 |
| 404 | 소유하지 않은 작업, 다른 작업의 트랙 또는 없는 트랙 |
| 409 | 해당 추천이 더 이상 유효하지 않거나 이미 이름이 붙은 트랙 |
| 422 | 요청 JSON 형식 또는 UUID 검증 실패 |

트랙 갱신과 기존 정정 기록의 update 스냅샷을 한 번만 같은 트랜잭션에서 저장한다. 곡 선택은 현재 트랙에 속한 UUID로만 가능하다. 응답 또는 타임라인에서 확정 완료한 추천은 사라진다. 기본 서버도 실험 DB에 저장된 이전 추천을 조회할 수 있다. 기존 연구용 데이터는 별도다.

## 화면
`frontend/src/components/track-list.tsx`의 미확정 행에 접을 수 있는 **추천 곡 N개**를 보여 준다. 후보는 곡명과 아티스트를 읽는 라디오 목록이다. 기본 선택은 없다. 선택한 뒤 **선택한 곡 확정**을 누른다. 저장 중에는 선택과 재요청을 막는다. 실패 시 현재 선택과 **추천 곡을 확정하지 못했어요**를 표시한다. 성공 시 기존 트랙 행과 상단 집계가 갱신된다. 추천이 없는 행은 기존 편집·삭제만 표시한다.

## 이 워크스테이션에서 실행

기존 TrackSync 로컬 로그인과 JWT 환경을 설정한 PowerShell에서 저장소 루트 기준으로 실행한다. 기본 포트는 8000이다. 서버가 뜨면 기존 TrackSync 화면에서 새 작업을 제출하고 분석 결과에서 **추천 곡**을 연다.

~~~powershell
& 'E:/TrackSync/sponge-033/venv-gpu/Scripts/python.exe' scripts/local_recognition.py `
  --bundle 'E:/TrackSync/runtime/recognition/bundles/clews-069' `
  --run-dir 'E:/TrackSync/runtime/recognition/runs/local-review' `
  --panns-checkpoint 'E:/TrackSync/sponge-033/models/panns/Cnn14_DecisionLevelMax.pth' `
  --mode review
~~~
