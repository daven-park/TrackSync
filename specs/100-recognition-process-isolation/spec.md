---
id: "100"
title: 곡명 추천 CPU 추론의 선택적 자식 프로세스 격리 (기본 OFF, 강제 종료 가능한 상한)
status: Ready
milestone: Post-MVP
domains: [REC]
prd: [FR-15, NFR-10]
depends_on: ["093", "095"]
---

# 100 — 곡명 추천 추론의 자식 프로세스 격리

담당 E(설계 Claude, 구현 Codex). 브랜치 `feature/song-recognition-integration`, 기준 095 검증 HEAD `4d6d220`.
조사 근거는 [093 RESEARCH.md](../093-song-recognition-integration/RESEARCH.md), 선행 계약은 [093 contract.md](../093-song-recognition-integration/contract.md)·[095 contract.md](../095-song-recognition-runtime/contract.md)다.

095는 추천 런타임을 권한·번들 관문 뒤에서 한 번만 준비하고, 창 하나의 **호출자 대기**만 끊는다. 같은 프로세스의 스레드는 강제로 멈출 수 없어서,
막힌 추론의 CPU·메모리는 서버가 끝날 때까지 남는다. 그래서 095 "실제 활성화 관문" 4번(실제 연산·종료 상한)이 미충족이다.

100은 그 4번의 첫째 안, 즉 **강제 종료할 수 있는 격리 런타임**을 코드로 만든다. 순위기를 spawn으로 띄운 자식 프로세스 하나 안에서 로드·실행하고,
로드·추론·종료 각각의 상한을 넘기면 그 자식을 끝내 자원을 회수한다. 093의 순위 계약(`SongRanker`·`RankedSong`)과 095의 관문·상태·보고서는 그대로 쓰고 새로 정의하지 않는다.

이 스펙은 **선택적 부품**이다. 기본값은 여전히 OFF이고, 권한·번들 관문을 통과하기 전에는 자식 프로세스를 만들지 않는다.
`pipeline.py` 연결, 앱 수명주기에서 이 부품을 고를지, 분석 시점 기록은 A·총괄 몫으로 남긴다. 실제 자원 상한과 활성화 가능 여부는 이 스펙으로 정해지지 않는다. 후속 실측(관문 2번)이 필요하다.

## 요구사항

- R1 (FR-15, NFR-10). 격리 순위기는 093 `SongRanker`를 만족한다. 095 `RecognitionRuntime`의 `load`로 넘겨 쓰므로 OFF·사용권 미확인·번들 없음·번들 무효이면 자식 프로세스를 만들지 않는다. 서비스 기본값과 093·095 동작은 바뀌지 않는다.
- R2 (FR-15). 자식은 프로세스당 최대 1개이고 Windows·Linux 모두 `spawn`으로 만든다. 추론은 한 번에 하나만 보낸다. 실패한 자식은 다시 띄우지 않는다(프로세스 재시작 전까지 꺼진 채로 둔다).
- R3 (NFR-10). 로드(spawn 포함)·창당 추론·종료에 각각 상한이 있다. 부모의 모든 대기는 상한이 있는 대기이며, 상한을 넘기거나 자식이 죽거나 규약을 어기면 자식을 단계적으로(정지 요청 → terminate → kill) 끝내고 파이프·프로세스 핸들을 닫는다. 부모 쪽 호출이 막혀 서버가 멈추지 않는다.
- R4 (NFR-10). 부모가 죽으면 자식도 스스로 끝난다. 부모·자식 사이 메시지는 크기 상한이 있는 JSON이며 부모는 자식이 보낸 것을 unpickle하지 않는다. 로그·보고서에는 예외 클래스 이름만 남기고 경로·예외 메시지·사용자 정보를 남기지 않는다.
- R5 (FR-15). 095 런타임에 두 가지를 더한다. 감싼 순위기가 `RecognitionTimeout`을 던지면 대기 초과와 똑같이 한 번 트립한다. 주입받은 `release`를 트립 때와 `close()` 때 한 번 부른다. `release`를 주지 않으면 095 동작과 같다.

## 수용 기준

| ID | Given / When / Then | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | `IsolationLimits()` 기본값은 로드 120초, 추론 20초, 종료 유예 5초, 메시지 65,536바이트이고 범위 밖 값·모르는 필드는 거절된다. 자식 시작 함수의 가짜를 주입한 격리 순위기로 런타임을 만들 때 기본 설정·사용권 미확인·번들 없음·번들 무효이면 자식 시작 호출이 0이다. | R1, R3 | unit |
| AC-2 | `start(bundle)`에서 자식이 `Ready`를 보내면 그 `model`을 쓰고 자기 자신을 돌려준다. 자식 로드 예외는 `IsolatedRankerError`, 로드 상한 초과는 `RecognitionTimeout`이며 두 경우 모두 자식을 끝내고 파이프를 닫는다. 자식 시작이 예외를 던져도 같다. 두 번째 `start`는 `IsolatedRankerError`이고 자식을 새로 만들지 않는다. | R2, R3 | unit |
| AC-3 | `rank`는 자식의 결과를 `RankedSong` 리스트로 그대로 돌려준다. 자식 순위기 예외는 `IsolatedRankerError`이고 자식은 산다. 추론 상한 초과는 `RecognitionTimeout`, 자식 사망·크기 초과·잘못된 메시지는 `IsolatedRankerError`이며 셋 다 자식을 끝낸다. 닫힌 뒤 `rank`는 메시지를 보내지 않고 바로 `IsolatedRankerError`를 던진다. 동시 호출에서도 자식에 가 있는 요청은 최대 1개다. | R2, R3, R4 | unit |
| AC-4 | `close()`는 여러 번·여러 스레드에서 불러도 종료 절차를 한 번만 한다. 정지 요청 뒤 유예 안에 안 끝나면 terminate, 다시 유예 안에 안 끝나면 kill하고, 부모 대기는 모두 상한이 있다. 끝난 자식만 `Process.close()`한다. 추론이 자식에 가 있는 동안 `close()`하면 그 `rank`는 추론 상한을 기다리지 않고 바로 `IsolatedRankerError`로 끝난다. | R3 | unit |
| AC-5 | 자식 진입 함수는 로드 성공 시 `Ready`, 실패 시 예외 클래스 이름만 담은 `Failed`를 보낸다. 요청마다 한 번 순위를 매겨 응답하고, `Stop`·EOF·크기 초과·잘못된 요청에서 끝난다. 부모 감시는 부모 sentinel이 준비되면 종료 함수를 부른다. | R4 | unit |
| AC-6 | `release`를 받은 런타임은 감싼 순위기가 `RecognitionTimeout`을 던지면 상태가 `timed_out`, `on_timeout`·경고·`release`가 각각 한 번이다. `close()`도 `release`를 최대 한 번 부르고, `release`의 예외는 클래스 이름만 경고로 남기고 삼킨다. `release`가 없을 때 기존 095 테스트는 그대로 통과한다. | R5 | unit |
| AC-7 | 실제 `spawn` 자식과 합성 로더(작은 가짜 순위기)로: 왕복 결과가 맞다. 추론에서 막힌 자식은 `rank`가 추론 상한 + 종료 유예 3배 안에 돌아오고 자식이 살아 있지 않다. 로드에서 막힌 자식, 추론 중 스스로 죽는 자식도 같다. 런타임·`TimedRanker`와 함께 쓰면 상태가 `timed_out`이고 자식이 끝나 있다. 각 테스트 뒤 `multiprocessing.active_children()`가 비어 있다. | R2, R3, R5 | e2e |

## 범위 밖

- `pipeline.py` `finalize_source` 연결, `LOCAL_RECOGNIZER` 대체, 분석 시점 기록(`recognition.mode`·`recognition.runtime_status`) — A 소유(095 contract 4절).
- 앱 시작·종료에서 이 부품을 쓸지, `runtime.close()`를 언제 부를지, 환경 변수 — 총괄. 연결 계약만 [contract.md](contract.md) 4절에 남긴다.
- 자식 재시작, 여러 자식(풀), 하드 메모리 상한(Linux `RLIMIT_AS`, Windows Job Object), CPU 친화도, 우선순위. 메모리는 **자식을 끝내서** 회수할 뿐 상한을 걸지 않는다.
- 제품 의존성(nnAudio·einops·omegaconf)과 락파일, 실제 모델·번들·카탈로그, Dev 접속, 실측·벤치마크, 다운로드·설치, AUTOFILL, 임계값.
- 공용 API·DB 스키마, `RuntimeReport` 필드 추가, `specs/README.md` 같은 공유 색인.

### 이 스펙이 정하지 못하는 것

- 기본 상한(로드 120초·추론 20초·유예 5초)은 이 PC 참고값(093 RESEARCH.md 3절: 로드 5.7~22.6초, 첫 창 6.8~13.8초, 이후 창 0.9~2.2초)에서 고른 **잠정값**이다. Dev(4 vCPU·8GB) 값이 아니다.
- 자식 하나의 실제 메모리(이 PC 최대 작업 집합 2.0GB)와 PANNs 워커와 겹칠 때 여유, spawn 시작 비용은 관문 2번 실측으로만 확인한다.
- 따라서 100이 Done이어도 관문 4번은 "격리 수단이 코드로 준비됨"일 뿐이다. 실측 값으로 상한을 확정하고 A·총괄이 연결해야 활성화를 검토할 수 있다. 그 전까지 기본 OFF다.

미결 사항: 없음.
