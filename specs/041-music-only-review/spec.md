---
id: "041"
title: YouTube Music 음원만 검수 검색
status: In Progress
milestone: M4
domains: [REC]
prd: [FR-16, NFR-04, NFR-10]
depends_on: ["040"]
---

# 041 YouTube Music 음원만 검수 검색

040은 일반YouTube 후보/공식채널클립도 허용했다. 사용자는 YouTube Music 음원만 요청했다.
실제Music 검색songs filter는 현재환경에서0건이며Music player metadata는 IU곡을ATV(오디오트랙)로 반환했다.
가져온후보를 Music의 등록유형으로 검증해 ATV만 반환·추가한다. 일반검색은 후보발견만 담당한다.

- R1(FR-16,NFR-10): Music player의 MUSIC_VIDEO_TYPE_ATV/공개·녹화 metadata만 음원으로 반환하며 OMV/UGC/라이브·private를 제외한다.
- R2(FR-16): 추가시에도Music검증을적용하며 기존일반영상ID재사용으로우회하지못한다. 오류와0건을구분한다.
- R3(FR-16,NFR-04): 제목/가수/길이·Music링크만보이고 metadata증거/SHA와pending·기존판정/400곡을보존한다. 음원취득/학습없음.

|AC|검증|R|티어|
|---|---|---|---|
|AC-1|Music ATV metadata만허용·ID/비공개/라이브/잘못된응답거절|R1|unit/합성HTTP|
|AC-2|검색결과Music음원만·일반영상직접추가/기존ID우회거절·장애502/0건구분|R1,R2|합성실행/실제조회|
|AC-3|Music전용문구/링크·교정/저장/재시작/MLflow·원본보존·375light/dark|R2,R3|HTTP/브라우저/보존검사|

범위: 실험검수도구. Music의라이브앨범도ATV면음원으로취급하며영상라이브클립은제외한다.
Music등록은곡일치/권리/서비스정확도의자동인증이아니다. Premium재생제한은metadata등록여부와구분한다.
미결 사항: 없음.

## 검증 기록
미실행.
