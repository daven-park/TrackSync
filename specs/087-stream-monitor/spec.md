---
id: "087"
title: 실시간 스트림 모니터 (YouTube 라이브 녹화·실시간 감지·끝나면 일반 작업)
status: In Progress
milestone: Post-MVP
domains: [UI, ING, SEG, IDN]
prd: [FR-33, FR-01, NFR-08]
depends_on: ["086"]
---

# 087 실시간 스트림 모니터

## 배경
083 사이드바에 "실시간 스트림 모니터" 메뉴가 있지만 `/monitor` 화면이 없다(링크는 `prefetch={false}`로 404를 피하고 있다).
결정: [UI-ROADMAP-2026-12](../UI-ROADMAP-2026-12.md) 087 — **YouTube 라이브만**, 공개 라이브 누구나 + **"본인 또는 허락받은 방송만" 안내·동의 체크**, 최대 **8시간**, **사용자당 동시 1개**,
방송이 끝나면 **일반 작업으로 전환**(결과 화면·트랙·구간·파형), 감지 소식은 **083 알림**으로. 시안이 없어 075 테마·결과 화면 카드 모양으로 Claude가 설계한다.

코드에서 확인한 사실:
- 녹화한 오디오 파일은 그대로 업로드 파이프라인에 넣을 수 있다(`ingest/pipeline.py` `process_upload_job` — 어떤 오디오든 ffprobe 후 청크·분류·마감, 실패 시 `notify_job_finished`·폴더 삭제, 끝나면 오디오 삭제).
- 알림(`notifications`)은 `source_id`가 필수다 → 녹화 중 감지 알림이 가리킬 작업이 있어야 한다. 그래서 **모니터를 시작할 때 작업(`sources`)을 새 상태 `recording`으로 만든다.** 상태 컬럼은 제약 없는 문자열(`_str_enum`, `native_enum=False`)이라 새 값이 기존 DB에 안전하다. `sources`에 컬럼은 더하지 않는다 — 모니터 정보는 새 테이블 `stream_monitors`(작업과 1:1).
- 새 상태를 모르는 곳: 백엔드 `_steps()`는 `_PIPELINE_STAGES.index(status)`에서 예외, `_STATUS_TEXT`에 없음; 프런트 `lib/job-status.ts` `JOB_STATUSES` 가드가 모르는 상태를 거부해 **작업 목록 응답 전체가 실패**한다 → 모두 이 스펙에서 고친다.
- 시작 시 복구(`ingest/resume.py`)는 `recording`을 다루지 않는다(미완료 목록에 넣지 않는다) → 모니터 복구를 따로 둔다(녹화된 만큼 일반 작업으로 전환).
- 분류기는 `configured_processor()`(`ChunkProcessor = Callable[[str], list[SegmentSpan]]`, 라벨 `singing` 등) — 녹화 중 감지는 같은 분류기를 새로 녹화된 구간에 돌린다.

## 사용자 스토리
- 스트리머로서 라이브를 켜 둔 채 모니터를 걸어 두면, 방송 중 노래 구간이 잡힐 때 알림을 받고, 방송이 끝나면 따로 링크를 넣지 않아도 결과 화면이 생기길 원한다.

## 요구사항
- R1. **시작.** `POST /monitors {url, consent}` — 인증 메일을 확인한 사용자만, `consent`가 true여야 하고, yt-dlp로 지금 **방송 중**인 YouTube 라이브인지 확인한 뒤(`live_status == "is_live"`), 작업(`recording`)과 모니터를 만들고 녹화를 시작한다. 사용자당 `recording` 1개(그 밖 409). (FR-33)
- R2. **녹화와 실시간 감지.** 녹화는 yt-dlp가 라이브 오디오를 MPEG-TS 파일에 이어 쓰고, 10분마다 새로 녹화된 구간을 분류기로 검사해 노래(`singing`) 구간이 새로 있으면 개수·마지막 위치를 모니터에 더하고 알림 `stream_song` 하나를 만든다. (FR-33)
- R3. **끝.** 방송이 끝나 yt-dlp가 종료(`ended`), 사용자가 중지(`stopped`), 8시간 도달(`limit`), 서버 재시작(`interrupted`) 중 하나로 녹화가 멈추면, 녹화 파일로 **같은 작업**을 일반 분석으로 전환한다(상태 `queued` → 업로드 파이프라인). 녹화된 것이 없으면 작업은 `failed`(083 실패 알림). (FR-33, FR-01)
- R4. **조회·중지.** `GET /monitors`는 내 모니터 최근 20개, `POST /monitors/{jobId}/stop`은 내 `recording` 모니터를 멈춘다(남의 것 404, 녹화 중이 아니면 409). (FR-33)
- R5. **화면.** `/monitor`: 녹화 중이 없으면 시작 폼(주소·안내·동의 체크), 있으면 녹화 카드(제목·채널·경과/최대·감지 개수·중지), 아래 지난 모니터(끝난 이유·결과 보기). 녹화 중엔 5초마다 갱신. (FR-33)
- R6. **새 상태 반영.** 작업 목록·결과 화면·알림이 `recording`·`stream_song`을 안다(라벨 "녹화 중", 결과 화면은 모니터로 안내, 알림 문구). (FR-33, NFR-08)
- R7. **회귀.** 기존 제출·작업 목록·결과 화면·알림·복구는 그대로다. (NFR-08)

## 수용 기준

| ID | 수용 기준 (Given / When / Then) | 요구사항 | 티어 |
|---|---|---|---|
| AC-1 | Given yt-dlp 흉내 JSON(`live_status` is_live·is_upcoming·was_live·없음, 실패), When `probe_live(url)`, Then is_live만 `LiveProbe(title, channel_name, thumbnail_url)`, 그 밖은 `LiveProbeError`(문구 계약), 인자 `--dump-json --no-playlist`; `SETLISTER_FAKE_LIVE=1`이면 yt-dlp 없이 가짜 메타데이터; `recorder_command`는 실제/가짜 명령을 계약대로 | R1, R2 | unit |
| AC-2 | Given 녹화 파일과 분류기 흉내(새 구간에 singing 2개·talk 1개), When `check_window(…, start=600, end=1200)`, Then 잘라낸 창으로 분류기를 부르고 `detected_segments += 2`, `last_detected_seconds` = 마지막 singing 시작 + 600, 알림 `stream_song` 1개; singing이 없으면 알림 없음 | R2 | integration |
| AC-3 | Given 녹화 프로세스 흉내와 가짜 시계, When `run_monitor`, Then 프로세스가 스스로 끝나면 `ended`, `stop_requested`가 켜지면 SIGINT 후 `stopped`, 경과 ≥ 8시간이면 SIGINT 후 `limit`; 검사 간격마다 `check_window` 호출; 끝나면 `finish_monitor` | R2, R3 | integration |
| AC-4 | Given 녹화 파일이 있는/없는(또는 0바이트) 모니터, When `finish_monitor(reason)`, Then 있으면 `ended_at`·`stop_reason` 기록, 작업 `queued` 후 `process_upload_job`(같은 작업 id); 없으면 작업 `failed`·`job_failed` 알림 | R3 | integration |
| AC-5 | Given 서버 시작 시 `recording` 작업이 남아 있음, When `recover_monitors()`, Then 각각 `interrupted`로 `finish_monitor`(백그라운드), 기존 `recover_incomplete_sources`는 `recording`을 건드리지 않음 | R3, R7 | integration |
| AC-6 | Given 인증된 사용자, When `POST /monitors`, Then 201 모니터(`status: "recording"`, `jobId`)·작업·모니터 행 생성·녹화 예약; `consent` false·없음 422, 라이브 아님 422(계약 문구), 이미 녹화 중 409, 미인증 이메일 403, 비로그인 401 | R1 | integration |
| AC-7 | Given 모니터들, When `GET /monitors`, Then 내 것만 최신순 20개(필드 계약); `POST /monitors/{jobId}/stop` → 202·`stop_requested`; 남의 것·없음 404, 녹화 중 아님 409 | R4 | integration |
| AC-8 | Given `recording` 작업, When `GET /jobs/{id}`·`GET /jobs`, Then 200(단계 모두 미완료, `progressText` "실시간 녹화 중"); `GET /notifications`가 `stream_song`을 돌려준다 | R6 | integration |
| AC-9 | Given 프런트 가드, Then `isJobStatus("recording")`이 true·라벨 "녹화 중"; 알림 가드가 `stream_song`을 받고 문구 "실시간 모니터가 노래 구간을 감지했어요" | R6 | unit |
| AC-10 | Given 결과 화면의 `recording` 작업, Then "실시간으로 녹화하고 있어요" 안내와 `/monitor` 링크 | R6 | unit |
| AC-11 | Given `lib/monitors.ts`, Then 세 함수가 상태 코드별 결과(계약)·가드·`credentials: "include"` | R5 | unit |
| AC-12 | Given 시작 폼, Then 동의 체크 전엔 버튼 비활성, 제출 시 `startMonitor`, 422·409·403 문구, 성공 시 `onStarted` | R5 | unit |
| AC-13 | Given 녹화 카드, Then 제목·채널·"녹화 중"·경과 `HH:MM:SS / 08:00:00`(1초마다)·진행 막대·감지 개수·마지막 감지 위치, "중지하고 분석" → `stopMonitor` | R5 | unit |
| AC-14 | Given 모니터 화면, Then 불러오는 중·비로그인 안내·녹화 중 없음(폼)·녹화 중(카드, 5초 갱신)·지난 모니터(끝난 이유 라벨·"결과 보기" `/jobs/<id>`)·비어 있음 | R5 | unit |
| AC-15 | Given 실제 프런트·백엔드(`SETLISTER_FAKE_LIVE=1` — 무음을 실시간 녹화), When 모니터 화면에서 주소·동의 후 시작 → 녹화 카드 → "중지하고 분석", Then 지난 모니터에 "직접 중지"와 "결과 보기", 누르면 결과 화면 | R1~R5 | e2e |
| AC-16 | Given 기존 pytest·Playwright 전체, Then 통과 | R7 | e2e |
| AC-17 | Given 갱신된 문서, Then PRD FR-33, ERD(`stream_monitors`, `sources.status` `recording`, `notifications.kind` `stream_song`), 계약 색인, DESIGN.md 11장, README가 이 스펙과 같다 | R1~R6 | 문서 (spec-verify에서 확인) |
| AC-18 | Given 모니터 화면(폼·녹화 카드·지난 목록)을 라이트·다크 × 1440·375px로 봄, Then 넘침 없음, 긴 제목 말줄임 | R5 | 문서 (설계 대조 점검·spec-verify 스크린샷) |

## 계약
[contract.md](contract.md).

## 데이터 변경
새 테이블 `stream_monitors`. `sources.status`에 값 `recording`, `notifications.kind`에 값 `stream_song`(둘 다 제약 없는 문자열 컬럼 — 기존 DB 변경 없음).

## 범위 밖
- 치지직·트위치, 비공개·회원 전용 라이브, 방송 시작 전(예약) 라이브 대기, 녹화 중 곡명 인식(곡 인식은 끝난 뒤 일반 작업에서), 방송 처음부터 녹화(`--live-from-start`), 동시 여러 개·8시간 초과(요금제 출시 뒤), 실시간 오디오 재생.

## 미결 사항
없음. 결정: [UI-ROADMAP-2026-12](../UI-ROADMAP-2026-12.md) 087. 로드맵에 없어 Claude가 정한 것(취지: 실제 값만, 새 의존성 없음):
- 감지 간격 10분(분류기 비용과 알림 빈도의 균형), 감지 알림은 검사 한 번에 최대 1개(구간마다 보내면 알림이 쏟아진다).
- 녹화 시작 시점부터 녹화(처음부터 녹화는 yt-dlp에서 실험적이고 대역폭이 크다).
- 8시간 한도가 무료 업로드 500MB 한도를 대신한다(오디오 8시간 ≈ 수백 MB — 모니터 녹화에는 바이트 한도를 두지 않는다).
- 서버가 재시작되면 녹화를 이어 받지 않고, 녹화된 만큼 일반 작업으로 전환한다(`interrupted`).

## 검증 기록
spec-verify가 채운다.
