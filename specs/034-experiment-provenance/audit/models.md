# 033 독립 감사 — 공식 모델·실행조건

감사 시점: 2026-11-17. 읽기 전용 파일 조사, 공식 저장소·논문·Zenodo 조회, 저장된 NPZ의 shape/norm 확인만 수행했다. GPU 추론·추가학습·오디오 다운로드·캐시 변경·커밋은 하지 않았다. 이 보고서만 작성했다.

## 판단

현재 수치는 **033이 정의한 L2 정규화 임베딩 + 청크쌍 최대 코사인 검색의 개발셋 성능**이다. CLEWS 45/46이 실제 저장된 결과라는 점과, 그것이 CLEWS 논문/공식 평가를 재현한 성능이라는 주장은 구분해야 한다. 가장 큰 공식 방식 차이는 CLEWS의 거리 함수를 바꾼 것이다. 모델별 185.76/150/20초 창은 공식 설정에 근거하며 그 차이만으로 잘못된 실험이라고 할 수 없다.

## 발견 1 — 높음: CLEWS 원시 Euclidean 공간을 단위구면 cosine 공간으로 변경

- 현 코드: `C:/Users/user/orca/workspaces/TrackSync/sponge/scripts/spike_033.py:453`에서 출력 reshape 후 `:457`에서 `normalized()`를 호출한다. `:325-330`은 모든 임베딩을 L2 norm으로 나눈다. `C:/Users/user/orca/workspaces/TrackSync/sponge/src/setlister/pipeline/recognition_eval.py:74-77`은 청크쌍 내적의 최댓값으로 순위를 정한다.
- 공식 코드: `E:/TrackSync/sponge-033/models/sony-clews/models/clews.py:188-214`, 특히 `:204`는 `mode="nsqeuc"`. `E:/TrackSync/sponge-033/models/sony-clews/lib/tensor_ops.py:163-166`은 **원시 임베딩 제곱유클리드 / 차원수**이다. 벡터 norm 정규화는 별도 cosine 분기 `:169-170`에만 있다. CLEWS projection에도 최종 L2 정규화가 없다(`models/clews.py:119-127`).
- 공식 고정 커밋: `517de18676e08799b51c6597a0f2af61f7a70799`. [공식 CLEWS 거리 코드](https://github.com/sony/clews/blob/517de18676e08799b51c6597a0f2af61f7a70799/models/clews.py#L188-L214), [공식 거리 구현](https://github.com/sony/clews/blob/517de18676e08799b51c6597a0f2af61f7a70799/lib/tensor_ops.py#L152-L175).
- 논문 3.2 역시 단위 norm 제약을 의도적으로 제거하며 차원수로 정규화한 Euclidean을 사용한다고 설명한다. [저자 논문](https://arxiv.org/html/2502.16936v3#S3.SS2).
- 결과 영향: 원시 norm이 같다는 보장이 없으므로 순위·AUC·임계값·승자 차이가 변할 수 있다. 악화/개선 방향이나 몇 %p인지는 확인되지 않았다. 97.83%를 조작·오채점이라고 단정할 근거는 없으나 **공식 CLEWS 거리 성능**으로 인용하면 부정확하다. 033 계약의 공통 cosine 요구에는 부합하므로 구현만의 버그보다 실험 설계의 적합성 문제다.
- 저장된 CLEWS refs `(800,1024)`, queries `(1483,1024)`의 norm은 모두 약 1(0.9999999~1.0000001)이다. 원시 norm을 저장하지 않았으므로 기존 NPZ만으로 공식 원시 Euclidean 재채점은 불가능하다. 다음 독립 검증에서는 원시 벡터/norm을 함께 보존하고 공식 거리와 현 cosine을 함께 비교해야 한다.

## 발견 2 — 중간: 공식 track-level/segment-level 실험의 재현은 아니다

- 공식 [README 테스트 명령](https://github.com/sony/clews/blob/517de18676e08799b51c6597a0f2af61f7a70799/README.md#L85-L93)은 CLEWS `redux=bpwr-10`. 로컬 `E:/TrackSync/sponge-033/models/sony-clews/README.md:87-88`도 같다. 기본 모델 거리는 `self.redux.pos`(`models/clews.py:197-198`), DVI YAML `:88-90`은 학습 `bpwr-5/min`이다.
- 공식 논문 Appendix B.1은 track-level에서 hop 5초, CLEWS bpwr-10, 다른 모델 meanmin을 사용한다. 반면 segment-level은 모든 모델에 min을 사용한다. 따라서 **max 유사도/min 거리 집계 자체를 CLEWS 버그라고 단정하면 안 된다**. 현 실험은 긴 방송 챕터와 짧은 원곡 프리뷰의 best-match라는 별도 과제다. [평가 프로토콜](https://arxiv.org/html/2502.16936v3#A2.SS1).
- 현 모델 어댑터는 hop 10초·마지막 창 끝 맞춤·자체 음원 디코드/자르기를 쓴다(`scripts/spike_033.py:553-554,646-647`). Sony 공식 추론은 전체 음원을 한 번 로드해 모델 내부 shingling을 수행하며 기본 hop 5초다(`E:/TrackSync/sponge-033/models/sony-clews/inference.py:20-24,112-116`).
- 따라서 논문 수치의 재현/미재현 또는 논문보다 좋은 성능이라는 해석은 불가능하다. 제품의 동일한 후보·챕터에 대한 탐색적 비교라는 해석은 가능하다. 이후 운영 예상 입력(고정 가창구간 또는 전체 챕터)을 확정한 독립 평가와 공식 거리 대조가 필요하다.

## 발견 3 — 중간: 서로 다른 창은 근거가 있으나 비교 대상은 모델+설정 조합이다

- VINet: `E:/TrackSync/sponge-033/models/discogs-vinet/logs/checkpoints/Discogs-VINet/config.yaml:10`의 context 8000 및 downsample 20(`:5`)을 사용한다. 8000×512/22050=185.759637초. 공식 `inference.py`는 track 및 context 기반 chunk 모드를 모두 제공한다. 현 `scripts/spike_033.py:375,412`가 이를 반영한다.
- CQTNet: `E:/TrackSync/sponge-033/models/cqtnet/dvi-cqtnet/configuration.yaml:70-72`은 150초, CLEWS `E:/TrackSync/sponge-033/models/clews/dvi-clews/configuration.yaml:70-72`은 20초. 현 `scripts/spike_033.py:428,464`에서 읽는다. 스펙 예외 근거 `specs/033-embedding-bakeoff/spec.md:58-61`, 계약 `:87-90`.
- 모델에 동일 20초를 강제하는 것도 학습 입력과 다른 조건을 만들므로 자동으로 더 공정하다고 할 수 없다. 공식 논문도 학습에 사용한 모델별 창을 사용한다.
- 그러나 실제 레퍼런스는 약 30초이므로 VINet은 CQT를 약 185.76초까지 zero pad하고, CQTNet은 waveform을 최소150초까지 zero pad한다. CLEWS는 20초 청크 2개가 된다. 저장된 refs 수는 400/400/800, queries 수는 630/808/1483(VINet/CQTNet/CLEWS). 긴 챕터에서 전역 최대를 취하는 후보 기회와 희석/토크 포함량도 달라진다. 따라서 순위를 **동일 시간 예산·동일 내용 길이에서의 순수 모델 효과**라고 할 수 없다.
- 이 차이는 결과를 크게 바꿀 수 있지만 방향과 크기는 추가 실험 없이는 확정할 수 없다. 공식 기본 조합 비교와 고정 입력 길이 비교를 별도로 보고할 필요가 있다. 루트 감사자가 기존 NPZ로 수행한 다중 창/단일 창 민감도는 별도 보고서에 있으며, 본 에이전트가 재추론한 결과는 아니다.

## 확인된 정상 부분·작은 재현성 차이

- VINet 공식 CQT 순서(abs → float16 왕복 → 최소8000프레임 zero pad → 20배 평균 → max scaling)는 현 코드 `scripts/spike_033.py:384-400`과 대응한다. 원본 `E:/TrackSync/sponge-033/models/discogs-vinet/model/dataset/inference_dataset.py:72-134`를 대조했다. 공식 커밋 `3029d61c6f8e6ef9991acd2f0e4743e748134d9a`. [공식 입력 처리](https://github.com/raraz15/Discogs-VINet/blob/3029d61c6f8e6ef9991acd2f0e4743e748134d9a/model/dataset/inference_dataset.py).
- VINet은 공식 전체 CQT 생성 후 chunk unfold와 달리 현재 각 waveform 창마다 CQT와 max scaling을 새로 한다. 음원 I/O도 Essentia MonoLoader 대신 ffmpeg/soundfile이며 환경의 librosa 버전도 다르다. 이 차이의 실제 벡터 오차를 검증하지 않았다. 작은 차이로 추정할 수는 있어도 완전히 같은 출력이라고 보장할 근거가 없다. 고정 테스트 음원에 대한 공식 파이프라인/어댑터 parity 확인이 필요하다.
- Sony CQTNet의 공식 inference zero padding(`models/cqtnet.py:109-114`)과 CLEWS repeat padding(`models/clews.py:94-100`)은 현재 공식 `model.forward/prepare`를 그대로 호출하므로 대응한다. YAML의 `data.pad_mode: repeat`만 보고 CQTNet도 repeat pad여야 한다고 주장하면 안 된다. 이는 학습 데이터 설정이고 공식 inference는 zeros다.
- CQTNet 공식 `distances`는 cosine/min이므로 이 모델은 L2 정규화+최대내적과 순위가 대응한다.
- Sony 모델 입력은 16kHz mono가 맞다. 현 경로는 ffmpeg 22050Hz WAV를 다시 librosa16k로 변환하는 반면 공식은 원음→16k 직접 로드한다(`scripts/spike_033.py:441`, `:613-617`, `utils/audio_utils.py:82-86`). 이중 리샘플/PCM 변환 parity는 미확인이다. 영향량을 추정 숫자로 쓰지 않는다.
- 외부 코드 작업트리: Sony clean, VINet에는 체크포인트 SHA 캐시 JSON 하나만 untracked였다. 모델 소스 수정 흔적은 없었다. provenance 코드 커밋은 두 작업트리 HEAD와 일치했다. 대용량 체크포인트 전량 재해시는 본 감사에서 하지 않았다.

## 사전학습·추가학습·겹침

- 선택한 Sony 체크포인트는 SHS 모델이 아니라 **DVI의 dvi-clews/dvi-cqtnet**이다(체크포인트 경로·YAML·provenance). Sony CQTNet은 원저자 공개 가중치와 동일하다는 의미가 아니라 Sony의 재학습 baseline이다. 계약 `specs/033-embedding-bakeoff/contract.md:104-106`도 이를 밝힌다. [공식 모델/가중치 설명](https://github.com/sony/clews), [공식 체크포인트 레코드](https://zenodo.org/records/15045900).
- VINet도 Discogs-VI-YT 학습 모델이다. [공식 VINet README](https://github.com/raraz15/Discogs-VINet/tree/3029d61c6f8e6ef9991acd2f0e4743e748134d9a), [데이터셋 설명](https://mtg.github.io/discogs-vi-dataset/).
- `scripts/spike_033.py:368-374,432-438`은 공개 checkpoint를 load하고 `.eval()`로 전환한다. embed는 `torch.inference_mode()` 아래이며 optimizer/training loop가 없다. **033 스크립트에서 추가학습한 증거는 없다.** 이것이 학습 데이터와 평가곡의 겹침이 없다는 증명은 아니다.
- 공개 체크포인트 레코드는 2025-03-18, 현 info.json 업로드 날짜는 영상 `0LG-tokJBaI` 2026-06-16, `Dx3uh5yxPnU` 2026-04-25, `Yq579UGqkAU` 2026-09-25다. `E:/TrackSync/sponge-033/audio/<video_id>.info.json`에서 확인했다. 메타데이터가 정확하다면 **해당 2026 업로드 자체**가 2025 공개 가중치에 직접 포함된 가설은 시간상 지지되지 않는다. 재업로드·이전 동일 오디오 존재까지 배제하는 증거는 아니다.
- 평가의 곡(work), 원곡 녹음, 다른 커버 버전이 DVI 학습 split에 있었는지는 **미확인**이다. 로컬에 학습 metadata와 iTunes recording/work 매핑이 없어 대조하지 못했다. 같은 work/다른 performance와 같은 waveform 중복을 구별해야 한다. 필요한 검증은 학습 split의 YouTube id/artist/title/work/recording metadata 대조 및 애매한 경우 오디오 동일성 확인이다. 전체 학습 오디오를 받을 필요는 없다.
- MR이 원곡 녹음에서 보컬만 제거된 것인지, 재연주된 노래방 음원인지, 실제 원곡 playback 구간이 있는지는 본 감사에서 확인하지 않았다. 매우 높은 점수만으로 단순 복제·동일녹음 중복이라고 결론내릴 수 없다. 스펙 `:26-28` 자체도 MR을 관찰상 추정으로 표현한다. live7/7은 MR만이 전부라는 가설을 약화하지만 작은 표본의 일반화 증거로는 부족하다. 향후 독립 수동청취·matching 구간·동일녹음 fingerprint/MR 제거 대조가 필요하다.

## 라이선스

- 공식 Sony 소스 및 추출된 각 LICENSE는 MIT. `E:/TrackSync/sponge-033/models/{sony-clews,clews,cqtnet}/LICENSE:1-5` 확인. Zenodo `https://zenodo.org/api/records/15045900`의 `metadata.license.id`는 `mit-license`였다. VINet 공식 LICENSE도 MIT다. 따라서 확인 범위에서 코드/공개가중치 후보선정의 MIT 근거는 있다.
- 이것으로 데이터셋 오디오·iTunes 프리뷰·방송 자체의 이용권까지 해결되는 것은 아니다. 여기서는 사용자 요청 범위를 넘어 별도 법률 판단을 하지 않았다.

## provenance 요약

| 모델 | checkpoint SHA-256(결과/상태 기록) | 코드 커밋 | 실제 창/간격 | top1 |
|---|---|---|---|---|
| Discogs-VINet | 9d0b1d5cdd459a22b1062f69f0ef12ff59d0681a5d90d338827598dc55e8bf13 | 3029d61c6f8e6ef9991acd2f0e4743e748134d9a | 185.759637/10 | 18/46 |
| CQTNet Sony DVI | 68005a9f54fce92deb5db1050aa7477fa09cd284f0d583e98c1b5ed7f8c414c8 | 517de18676e08799b51c6597a0f2af61f7a70799 | 150/10 | 32/46 |
| CLEWS DVI | 227eb14cb04272d14477c436912b9dde3ccab66d4ba7cdffb1f68e31a26d34ea | 517de18676e08799b51c6597a0f2af61f7a70799 | 20/10 | 45/46 |

스파이크 어댑터 커밋: `4f847ac`(VINet/CQTNet), `8abac01`(CLEWS), 최종 실행 수치 `285339c`. 결과 원본은 `C:/Users/user/orca/workspaces/TrackSync/sponge/data/spike-033/results.json`. status/NPZ 원본은 `E:/TrackSync/sponge-033/vectors/<model>/w20h10/`. 현 스펙/계약의 cosine 설계를 따랐다는 점과 공식 모델의 의도대로 검증됐다는 점은 다르며, 보고 시 둘을 분리해야 한다.
