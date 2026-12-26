# 125 계약

## 1. 백엔드 이미지 (`deploy/backend.Dockerfile`)

- 기존 해시 고정 설치 줄(`yt-dlp-ejs==0.9.0 --hash=…`)과 같은 `uv pip install --require-hashes -r -`에 한 줄을 더한다:
  `bgutil-ytdlp-pot-provider==2.0.2 --hash=sha256:4f488008d25a715837df79472aad06ea052d20e14ad3a02609bbb0fbd746b8be`
  (두 줄은 `printf '%s\n' '<ejs 줄>' '<bgutil 줄>'`로 넘긴다.)
- 버전 확인 `python -c`에 `assert version('bgutil-ytdlp-pot-provider') == '2.0.2'`를 더한다.
  기존 문자열 `assert version('yt-dlp') == '2026.12.12'`와 `import yt_dlp_ejs, nnAudio, einops, omegaconf`는 **그대로 한 번씩** 남긴다(`tests/test_recognition_dependencies.py`가 센다).

## 2. Dev 오버레이 (`deploy/compose.youtube-pot.yaml`, 새 파일)

```yaml
# Dev only (specs/125). release-compose.sh adds it on the test target.
x-logging: &logging
  driver: json-file
  options:
    max-size: 10m
    max-file: "3"

services:
  pot:
    image: brainicism/bgutil-ytdlp-pot-provider:2.0.2@sha256:d7d34108b76e52c7d3b575fe9e797e4bf41c1b2a08f80c5292eff6f851ce8472
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    mem_limit: 256m
    cpus: 0.5
    pids_limit: 128
    healthcheck:
      test: [CMD, node, -e, "fetch('http://127.0.0.1:4416/ping').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"]
      interval: 15s
      timeout: 5s
      retries: 8
      start_period: 20s
    restart: unless-stopped
    logging: *logging
  backend:
    depends_on:
      pot:
        condition: service_healthy
    volumes:
      - type: bind
        source: ./yt-dlp-pot.conf
        target: /home/tracksync/yt-dlp.conf
        read_only: true
        bind:
          create_host_path: false
```

- `pot`에 `ports`·`expose`·`environment`·`volumes`·`command` 없음(이미지 기본 `--host 0.0.0.0`, 4416).
- target은 홈 바로 아래 파일이다. `~/.config/yt-dlp/config`에 붙이면 Docker가 없는 상위 폴더 `~/.config`를 root 소유로 만들어 matplotlib가 설정 폴더를 못 만든다(Dev 실측 2026-12-26). yt-dlp는 `~/yt-dlp.conf`도 사용자 설정으로 읽는다(같은 날 Dev 실측: `User config "/home/tracksync/yt-dlp.conf"`).
- `source: ./yt-dlp-pot.conf`는 Compose 프로젝트 디렉터리(`deploy/`, 첫 `-f deploy/compose.yaml` 기준) 상대 경로다.

## 3. yt-dlp 사용자 설정 (`deploy/yt-dlp-pot.conf`, 새 파일)

정확히 한 줄(끝 줄바꿈 1개):

```
--extractor-args "youtubepot-bgutilhttp:base_url=http://pot:4416"
```

## 4. 릴리스 (`deploy/gcp/release-compose.sh`)

`test)` 가지에서 기존 `compose+=(-f deploy/compose.mlflow.yaml -f deploy/compose.tracking.yaml)` 바로 다음 줄에
`compose+=(-f deploy/compose.youtube-pot.yaml)`를 더한다(조건 없음). 곡명 추천 오버레이 조건 블록은 그 뒤 그대로. `production)`은 그대로.

## 5. 검사

- `tests/check_youtube_runtime.sh`: 기존 검사에 `grep -Fq 'bgutil-ytdlp-pot-provider==2.0.2 --hash=sha256:4f488008d25a715837df79472aad06ea052d20e14ad3a02609bbb0fbd746b8be' deploy/backend.Dockerfile`를 더한다.
- `tests/test_deploy_youtube_pot_overlay.py`(새 파일, unit): `tests/test_deploy_mlflow_overlay.py` 방식(`yaml.safe_load`, TypedDict)으로 2절 값을 그대로 검사한다.
  최상위 키 `{"x-logging", "services"}`, 서비스 키 `{"pot", "backend"}`, `pot` 키 집합 정확히
  `{"image","read_only","tmpfs","cap_drop","security_opt","mem_limit","cpus","pids_limit","healthcheck","restart","logging"}`, backend 키 `{"depends_on","volumes"}`,
  `deploy/yt-dlp-pot.conf` 원문이 3절 한 줄과 같음, 오버레이 원문에 `${`가 없음.
- `tests/check_recognition_release.sh`: `render test` 결과에 `services.pot`이 있고 backend `volumes`에 target `/home/tracksync/yt-dlp.conf`(read_only)가 1개, `render production`에는 `pot`도 그 마운트도 없음을 더한다.
