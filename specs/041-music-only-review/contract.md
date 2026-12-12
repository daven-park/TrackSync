# 041 계약

기존 /api/catalog/youtube/search·add는호환경로를유지하되Music음원전용으로좁힌다.
일반YouTube 검색8개는후보ID발견만한다. Music WEB_REMIX player metadata를Music도메인에직접요청하고
videoDetails.musicVideoType=MUSIC_VIDEO_TYPE_ATV,동일ID,nonprivate/nonlive인후보만반환한다.
OMV/UGC/podcast·동일ID의유효metadata에Music유형이없는일반영상은정상제외한다. ID/metadata오류/외부장애는502이며empty로숨기지않는다.
추가요청은같은검증을먼저하고기존ID도예외없이적용한다. 검사캐시600초,최대3동시/8초timeout.
응답provider=youtube_music,search_scope=music_audio_only. 같은videoID/기존schema40은유지한다.

순수 review_youtube.py에 SourceEvidence.MUSIC_AUDIO=youtube_music_audio,
MusicDetails(videoId,title,author,channelId,lengthSeconds,musicVideoType Literal ATV,isPrivate/isLiveContent Literal false),
MusicResponse(videoDetails), music_song(payload:dict[str,JsonValue])->YoutubeSong을추가한다.
기존DTO의필드/기존record/model_dump/version을바꾸지않는다. 음원형식검증과재생가능성은별개다.

scripts/review_youtube_040.py는Music응답원문SHA/URL·조회시각·조건/오류receipt를보존한다.
기존040일반영상기록은역사로보존하며새등록을Music검증없이재사용하지않는다.
기존record가있으면바이트를고치지않고ID를재사용하되현재검색정보는Music검증결과를표시한다.
UI버튼/결과는YouTube Music음원검색이며일반YouTube출처링크를제거하고Music링크만제공한다.
음원재생은Music로그인/이용권에따름을명시한다. iTunes기존검색·방송검수iframe은유지한다.
