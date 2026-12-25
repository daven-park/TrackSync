# 093 조사 기록

2026-12-22, HEAD `9d066fbbc4e8d1fcd07220c77a544a9f455d6b22`, 브랜치 `feature/song-recognition-integration`, 작업 트리 깨끗함.
제품 소스·테스트·실행 구성은 바꾸지 않았다. 사용자 데이터·비밀·Dev는 열지 않았다.

## 1. 현재 코드 경로

| 위치 | 관측 |
|---|---|
| `src/setlister/ingest/pipeline.py:42-45` | `RECOGNITION_WINDOW_SECONDS = 20.0`, `Recognizer = Callable[[Path, float], tuple[str, str] \| list[Song] \| None]`, `LOCAL_RECOGNIZER = None` |
| `pipeline.py:115-148` `_recognize_local_candidates` | DONE 청크 하나 안에 20초가 들어가는 첫 창만 사용. 예외는 후보별 경고 후 계속. list면 추천 저장, tuple이면 title/artist·`EMBEDDING`·confidence None |
| `pipeline.py:151-183` `finalize_source` | 병합 → 후보 재생성 → **인식(160-161)** → 끝 상태 → 알림 → 음량 → 커밋(182) → 오디오 삭제(183). 인식은 오디오 삭제 전, 같은 커밋 |
| `src/setlister/ingest/resume.py:100` | 재시작 재처리도 `finalize_source`를 다시 부른다. 후보 재생성 시 추천이 지워져(service.py:245) 재인식이 중복되지 않는다 |
| `src/setlister/ingest/ffmpeg.py:46-47` | 청크 600초 + 겹침 15초. 후보 시작이 청크 끝 20초 안이면 다음 청크에서 찾는다 |
| `scripts/local_recognition.py:47-101` | ffmpeg 20초·22050Hz mono → 길이 가드 19.5~20.05 → `Lock` 직렬 임베딩 → 무효 벡터 `[]` → `song_scores` 상위 3 |
| `scripts/local_recognition.py:104-123` | autofill은 1위 ≥ `THRESHOLD`, review는 점수 버리고 3곡 |
| `scripts/local_recognition.py:148-180` | 루프백 127.0.0.1, 별도 SQLite·데이터 루트, `pipeline.LOCAL_RECOGNIZER` 주입(179) |
| `scripts/recognition_bundle.py:11-23` | `THRESHOLD = 0.5815728306770325`, 모델 코드 커밋 `517de186…`, 고정 파일 8개 SHA |
| `scripts/raw_045_adapter.py:28-36` | 체크포인트 mmap 로드, **`assert device.startswith("cuda")`(34)**, `torch.set_num_threads(2)` |
| `src/setlister/tracklist/service.py:52-81, 164-197` | 추천 저장(점수 없음)·제목 없는 SEG 노래만 조회·조건부 UPDATE로 확정 + 정정 기록 |
| `src/setlister/db/models.py:211-221` | `track_song_suggestions`(id, track_id, song_id, title, artist, rank) |
| `src/setlister/api/schemas.py:160-171` | `TrackSuggestionOut{id,title,artist}`, `ConfirmSongSuggestionIn{suggestionId: UUID4}` |
| `frontend/src/components/track-list.tsx:68-110` | 071 추천 곡 라디오·확정 UI |
| `pyproject.toml:29-35` | `ml` 그룹: librosa·numpy·torch·panns-inference. **nnAudio·einops·omegaconf 없음** |

### 서비스에서 꺼져 있는 이유

1. 주입 지점이 루프백 실행기뿐이다(`api/main.py`는 설정하지 않는다).
2. 어댑터가 CUDA를 단언한다. Dev VM은 GPU가 없다.
3. CLEWS 모델 코드의 의존성이 프로젝트 의존성에 없다.
4. 번들은 `E:/TrackSync/runtime/recognition/bundles/clews-069`(연구 PC)에만 있다.
5. 정책상: BRANCH-CLOSEOUT 결론 "서비스 자동 채움 승인 보류", 069 수락 2/2(조건부 정확이항 p=0.9025), 020·021 보류.

## 2. 모델·카탈로그 권한과 확보 가능성

| 항목 | 상태 | 근거 |
|---|---|---|
| CLEWS 코드 | MIT (Sony Research 2025) | 로컬 사본 `E:/TrackSync/sponge-033/models/sony-clews/LICENSE` |
| CLEWS 체크포인트 | Zenodo 레코드 페이지의 Rights가 MIT. 파일까지 적용되는지는 페이지가 명시하지 않음. 학습 자료(DVI/SHS) 조건은 미기재 | https://zenodo.org/records/15045900 (v0, 2025-03-18, clews.zip 8.7GB) |
| 번들 | 로컬에 존재, 해시 고정. `checkpoint_best.ckpt` 2,372,927,734B, 모델 파라미터 196,793,363(float32 약 790MB) — 나머지는 학습 상태로 추정 | 이 조사 |
| 카탈로그·참조 | 408곡·816참조, `original_entries_unchanged=true`, `operational_catalog_modified=false`. iTunes 30초 프리뷰에서 만든 벡터 | 번들 catalog.json |
| 카탈로그 서비스 사용 | **미검토.** DESIGN.md:412 "서비스화 전에 Apple 이용 약관과 저작권 관련 법률 검토" | DESIGN.md |
| 대용량 다운로드·외부 비용·GPU | 하지 않음 | — |

## 3. CPU 벤치마크 (이 PC, 참고값)

스크래치 스크립트, 합성 백색소음 20초 6회, GPU 텐서 이동 없음(CPU 추론), 다운로드 없음. 연구 venv-gpu(torch 2.7.1+cu126).
CPU Intel i7-7700 3.6GHz, 8 논리 코어. **Dev VM(4 vCPU, 8GB)의 값이 아니다.** 실제 방송 오디오·ffmpeg·librosa 시간은 포함하지 않았다.

| 스레드 | 모델 로드 | 첫 창 | 이후 창(초) | 이후 중앙값 |
|---|---:|---:|---|---:|
| 1 | 22.63초(콜드) | 13.84 | 1.77, 1.87, 2.12, 2.17, 2.20 | 2.12 |
| 2 | 7.83초 | 8.12 | 1.16, 1.33, 1.13, 1.30, 1.28 | 1.28 |
| 2 (재실행) | 5.66초 | 6.77 | 0.91, 1.13, 1.50, 1.28, 0.91 | 1.13 |

메모리(2스레드 재실행): 로드 전 414MB → 로드 후 작업 집합 1,240MB → 추론 중 1,404MB, 최대 작업 집합 2,001MB, 최대 커밋 4,326MB(CUDA 빌드 torch 포함).

추정: Dev 기준 후보 121개 × 1.1~2.2초 ≈ 2.2~4.4분(창 추출 제외). 분석 1건 처리 1,002초에 더해 finalize가 그만큼 길어지고, 그동안 오디오가 남는다.
PANNs 청크 워커 2개(pipeline.py:65)는 finalize 전에 끝나지만 다른 작업의 PANNs와 겹칠 수 있다. 8GB VM에서 메모리 여유 실측이 필요하다.

## 4. 외부 출처

- CLEWS 체크포인트: https://zenodo.org/records/15045900
- CLEWS 논문: https://arxiv.org/abs/2502.16936 (Serrà et al., ICML 2025 PMLR v267) — 열람하지 않고 README 링크만 확인
- 코드: github.com/sony/clews (로컬 사본 README·LICENSE 확인)

## 5. 위험과 권장

- 자동 확정은 기본 꺼짐(`off`가 기본, `autofill`은 명시 설정). 봉인 자료·문턱·카탈로그 변경 없음.
- 경량 체크포인트 파생본(Q3)은 반입 크기와 로드 메모리를 줄이지만 새 SHA가 생긴다. 원본 보존 + 동일 입력 임베딩 일치로만 허용.
- 정확도는 A 기록에서 정답 있는 표본만 계산. 사용자 확정은 정답이 아니다.

## 6. 총괄 검토 반영 (2026-12-22)

- 첫 구현은 기본 OFF와 사용자가 고르는 SUGGEST만 넣는다. K 기본값은 3이다. AUTOFILL 분기와 임계값 검증은 후속 평가·승인 뒤로 미룬다.
- 연구 실행기의 autofill·review, 연구 원본, 봉인 결과는 그대로 둔다. 파생 체크포인트와 운영 의존성 추가는 첫 구현에서 분리한다.
- 실제 활성화는 카탈로그 사용 조건과 Dev 리소스(CPU 추론, PANNs 동시 부하, 메모리)를 검증한 뒤에만 검토한다. 그 전까지 Dev 기본값은 OFF다.
- A 기록 포트와 분석 시점 OFF/SUGGEST 기록(090 문구)은 spec.md "범위 밖"과 contract.md 3절에 조율 항목으로 남겼다. 과거 분석은 소급 추정하지 않는다.
- 이전 초안의 T2~T6(CPU 순위기, 시작 시 번들 검증, pipeline 연결, 평가)은 이번 스펙에서 뺐다. 후속 스펙에서 다시 정의한다.
- `scripts/agent_scope.py`로 T1 허용 경로가 3개(recognition 두 파일과 테스트)이고 pipeline.py는 거부되는 것을 확인했다.
