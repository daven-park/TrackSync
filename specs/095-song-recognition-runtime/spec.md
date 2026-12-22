---
id: "095"
title: 곡명 추천 격리 런타임 (기본 OFF, 권한 확인 시에만 CPU SUGGEST 초기화)
status: Planned
milestone: Post-MVP
domains: [REC]
prd: [FR-15, NFR-10]
depends_on: ["070", "071", "093"]
---

# 095 — 곡명 추천 격리 런타임

담당 E(설계 Claude, 구현 Codex). 브랜치 `feature/song-recognition-integration`, 선행 093-T1 `179b1bd`.
조사 근거는 [093 RESEARCH.md](../093-song-recognition-integration/RESEARCH.md)에 있다.

093은 순위기(`SongRanker`)와 정책(`RecognitionPolicy`)을 받아 추천을 저장하는 단계를 만들었다. 095는 그 순위기를 **언제, 어떻게 한 번만 준비하는지** 정한다.
기본값은 OFF다. 사용자가 사용권을 확인하고 CLEWS 번들을 준비했을 때에만 로컬 CPU SUGGEST 순위기를 초기화한다.
준비에 실패하면 추천만 꺼지고 원래 분석은 계속된다. `pipeline.py` 연결, 앱 수명주기, 제품 의존성은 이번 스펙에서 편집하지 않고 연결 계약만 남긴다.

## 요구사항

- R1 (FR-15, NFR-10). 런타임은 설정이 SUGGEST이고, 체크포인트와 카탈로그 사용권이 모두 확인됐고, 번들이 있고, 번들 검증과 모델 로드가 성공했을 때만 순위기를 준다. 그 밖의 경우에는 사유가 있는 OFF 상태이며 원래 분석에 오류를 던지지 않는다.
- R2 (FR-15). 준비는 프로세스마다 한 번만 한다. 동시에 여러 작업이 요청해도 검증과 로드는 한 번이고, 실패 결과도 캐시해 다시 시도하지 않는다.
- R3 (NFR-10). 준비 시간, 순위기 모델 ID, 상태, 실패 종류를 보고서로 돌려준다. 측정하지 않은 값은 결측이다. 경로·예외 메시지·사용자 정보는 보고서와 로그에 넣지 않는다.
- R4 (FR-15). 창 하나의 순위 계산에 시간 상한을 둔다. 상한을 넘기면 그 호출은 실패로 처리하고, 이후 이 프로세스의 추천을 끈다.
- R5 (FR-15). 연구 스크립트의 CLEWS 순위 계산을 `SongRanker`로 감싸고, CPU 장치를 명시적으로 고를 수 있게 한다. 기존 연구 기본값(CUDA 필수)과 autofill·review 동작은 그대로 둔다.

## 수용 기준

| ID | Given / When / Then | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | 기본 설정이면 상태는 OFF이고, 검증·로드 함수를 부르지 않고, 정책은 OFF·K 3이다. SUGGEST라도 사용권 확인이 하나라도 빠지면 `rights_unconfirmed`, 번들 경로가 없거나 디렉터리가 아니면 `bundle_missing`이며 검증·로드를 부르지 않는다. | R1 | unit |
| AC-2 | 검증이 예외를 던지면 `bundle_invalid`이고 로드를 부르지 않는다. 로드가 예외(ImportError 포함)를 던지면 `load_failed`다. 두 경우 모두 순위기는 None, 정책은 OFF이고 경고 로그가 한 번만 남으며 로그와 보고서에 경로·예외 메시지가 없다. 성공하면 `ready`, 정책은 SUGGEST·K 3이다. | R1, R3 | unit |
| AC-3 | 여러 스레드가 동시에 처음 준비를 요청해도 검증과 로드는 각각 한 번만 불린다. 실패한 뒤 다시 요청해도 다시 부르지 않는다. 보고서에는 상태·모델 ID·준비 초(clock 주입)·실패 종류 이름이 들어가고, 메모리 측정기를 주지 않으면 메모리 값은 결측이다. | R2, R3 | unit |
| AC-4 | 순위 계산이 시간 상한 안에 끝나면 결과를 그대로 돌려준다. 상한을 넘기면 `RecognitionTimeout`을 던지고 상태가 `timed_out`으로 바뀐다. 그 뒤 호출은 순위기를 부르지 않고 바로 같은 예외를 던지며, 093 `recognize_candidates`에서는 FAILED로 세어진다. | R4 | unit |
| AC-5 | 연구 번들 형식의 임시 번들과 가짜 임베딩으로 만든 순위기는 모델 ID `clews_raw@045`와 점수 내림차순 `RankedSong` 최대 3개를 돌려준다. 무효한 창이면 `[]`이다. CPU 장치를 요청하면 CUDA 단언 없이 `cpu`를 고르고, 장치를 지정하지 않으면 기존대로 CUDA를 요구한다. 기존 `make_recognizer`·`make_recommender` 테스트는 그대로 통과한다. | R5 | unit |

## 범위 밖

- `pipeline.py`의 `finalize_source` 연결과 `LOCAL_RECOGNIZER` 대체(A 소유), 앱 시작·종료 수명주기(총괄), 공용 API·DB 스키마, 제품 의존성(nnAudio·einops·omegaconf)과 락파일 — 연결 계약과 소유권 요청만 [contract.md](contract.md) 4절에 기록한다.
- 운영 자동 확정(AUTOFILL), 임계값 변경, 봉인 정답과 연구 번들 파일 변경, 경량 체크포인트 파생.
- 실제 모델 로드·CPU 실측·Dev 접속·대용량 다운로드·패키지 설치. 아래 활성화 관문을 통과한 뒤 별도로 승인받아 Claude가 측정한다.

### 실제 활성화 관문 (이 스펙 완료 후에도 기본 OFF 유지)

1. 사용자가 CLEWS 체크포인트 파일의 사용권과 iTunes 프리뷰 파생 카탈로그 벡터의 사용 조건(DESIGN.md:412)을 확인한다.
2. Dev VM(4 vCPU·8GB)에서 모델 로드 초, 창당 초, 최대 메모리, PANNs 청크 워커 2개와 겹칠 때의 메모리 최대치, 분석 1건의 finalize 지연을 실측한다. 이 PC 참고값은 093 RESEARCH.md 3절이다.
3. A가 `finalize_source` 연결과 분석 시점 기록(`recognition.mode`·`recognition.runtime_status`)을 구현한다. 090은 이 기록만 읽고, 기록이 없는 과거 분석은 "기록 없음"으로 둔다.

미결 사항: 없음.
