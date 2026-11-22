# 041 YouTube Music 음원만 검수 검색

2026-11-22. 사용자요청에따라일반YouTube영상허용을Music등록오디오로좁혔다.

일반검색은8개후보ID발견만담당한다. Music WEB_REMIX player metadata를Music도메인에직접조회해
MUSIC_VIDEO_TYPE_ATV와동일ID/nonprivate/nonlive인항목만반환한다. Music이음원전체를반환했다고주장하지않는다.
실제Music songs검색은현재환경에서0건이었고일부Music음원재생은Premium제한이지만metadata등록은확인가능했다.
OMV/UGC/podcast·일반영상의Music유형누락은제외하고ID/응답구조이상·장애는502로구분한다.
일반팬영상에도Music premium안내가붙어재생상태만으로오디오를인증하지않는다.

실제IU검색에서I stan U오디오가남고공식라이브클립 O-1FpjPP6_c는제외됐다. 결과수/순위는후보검색시각에따라변하며정답이아니다.
합성provider에서ATV만허용·OMV/UGC/유형없음거절·기존일반영상ID우회차단·오류비캐시·기존record prefix보존을확인했다.
원래유형누락을모두502로처리하자실제일반팬영상이전체검색을막았다. 실제응답을기록하고계약을먼저수정해
동일ID의유효metadata에Music유형이없는경우를정상제외로처리했다. ID/구조/네트워크장애는숨기지않는다.

순수unit12개로ATV/ID/길이/비공개/라이브/비ATV를검증했다. 기존schema40/ID/oldmodeldump를변경하지않고
source_evidence youtube_music_audio와Music응답SHA를추가음원에사용했다.
별도synthetic UI에서실제검색→Music링크만확인→추가/교정/export→MLflowaction동기화를확인했다.
375light/dark 가로overflow0,같은방송iframe,console errors0. 실제자료에는검색만실행하고시험판정은쓰지않았다.
초기light전체스크린샷의stitched캡처가깨져고정viewport증거를다시남긴다. dark화면은직접열어확인했다.

음원등록과곡일치/권리/독립정답/자동인식정확도는구분한다. Music내라이브앨범오디오는ATV면허용한다.
오디오취득·학습·index변경·020/021은하지않았다. 기본iTunes검색은유지한다.
최종검증/원본대조/백업/태스크해시는아래기록한다.

保존/백업: {"checked_at": "2026-11-22T06:33:25.061810+00:00", "immutable_files": 89, "all_sha_equal": true, "action_prefix_preserved": true, "real_actions_at_check": 1, "real_catalog_size": 401, "inference_catalog_size": 400, "candidates": 83, "synthetic_mlflow_run": "9a275fe2777640e0a44db0e260f611a9", "synthetic_trace_ids": ["tr-7a78dbc9f9348f4788103ea26d0efdac"], "yt_dlp_version": "2026.08.19", "code_head": "8fb2910ca60100942f620a65bb1218faaacdde56"}
{"backup": "F:\\TrackSync\\experiment-backups\\20261122-153326-041", "sqliteIntegrity": "ok", "runCount": 16, "verifiedFiles": 1475, "rawAudioCopied": false, "browserDraftsCopied": false, "physicalDiskIndependence": "not independently confirmed"}
사용자가직접저장한실제action/추가곡은유지했다. E/F물리적독립·다른호스트복구·브라우저저장은확인하지않았다.
