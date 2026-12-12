# 020 로컬 곡명 자동 채움 계약

기존 HTTP API와 인증, 응답 필드, 작업 상태는 동일하다. 실험 서버의 `GET /timeline/{id}`에서 수락한 트랙은 기존 `title`, `artist`, `method: "embedding"`, `confidence: null`로 반환한다. 구간 분류 점수나 cosine 점수는 곡이 맞을 확률로 저장·표시하지 않는다.

- `(title: str, artist: str)`, `Recognizer = Callable[[Path, float], tuple[str, str] | None]`. 입력은 완료 청크의 WAV와 그 청크 안의 시작 초다.
- `finalize_source`는 새로 만든 무제목 노래 후보만 검사한다. 후보 선두 20초가 완료 청크 하나에 포함될 때만 오디오를 사용한다. 청크의 시간 정보가 없거나 첫 20초를 제공하는 청크가 없으면 보류한다. 개별 인식 실패는 경고를 기록하고 해당 후보를 보류한다. 오디오 정리 전 기존 종료 트랜잭션에서 수락 결과를 저장한다. 업로드·YouTube·재시작 경로에서 같은 종료 함수를 사용한다.
- 로컬 어댑터는 069와 같은 CLEWS DVI raw 벡터, 408곡/816참조, L2 cosine 및 곡별 최대 점수를 사용한다. 동점은 곡 ID 순이다. 20초·문턱 `0.5815728306770325` 이상의 1위만 메타데이터를 반환한다. 짧게 디코딩됐거나 비정상 벡터라면 보류한다.
- `python scripts/local_recognition.py --bundle <070 번들> --run-dir <전용 폴더> --panns-checkpoint <PANNs 파일> [--port 8000]`는 CUDA 추론 환경에서 실행한다. 수신 주소는 `127.0.0.1`로 고정한다. 새 전용 폴더에 표시 파일을 만들고 `recognition.sqlite3`와 `sources/`를 사용한다. 표시 파일이 없는 기존 폴더는 거절하며 동일 디렉터리를 사용하는 실행은 한 번에 하나다. 기존 로그인과 동일한 JWT 환경 설정을 사용한다.

## 이 워크스테이션에서 실행

기존 로컬 로그인과 JWT 환경을 설정한 PowerShell에서 저장소 루트 기준으로 실행한다. 기본 백엔드 포트는 8000이며 서버가 열리면 기존 TrackSync 화면에서 새 작업을 제출할 수 있다. 같은 실험 디렉터리로 다시 실행하면 실험 작업을 이어서 볼 수 있다.

~~~powershell
& 'E:/TrackSync/sponge-033/venv-gpu/Scripts/python.exe' scripts/local_recognition.py `
  --bundle 'E:/TrackSync/runtime/recognition/bundles/clews-069' `
  --run-dir 'E:/TrackSync/runtime/recognition/runs/local-autofill' `
  --panns-checkpoint 'E:/TrackSync/sponge-033/models/panns/Cnn14_DecisionLevelMax.pth'
~~~
