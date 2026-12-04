import { describe, expect, it } from "vitest";

import { COMMENT_FORMATS, exportFileName, formatComment, toCsv, type CommentFormat, type ExportInput, type ExportTrack } from "./export";

function track(overrides: Partial<ExportTrack> = {}): ExportTrack {
  return { kind: "song", startTime: 872, endTime: null, title: "사건의 지평선", artist: "윤하", note: null, confidence: null, ...overrides };
}

function input(overrides: Partial<ExportInput> = {}): ExportInput {
  return { tracks: [track()], durationSeconds: 14400, sourceTitle: null, ...overrides };
}

describe("formatComment", () => {
  it("formats the comment in four styles", () => {
    const example = input({
      durationSeconds: 15158,
      tracks: [
        track({ startTime: 3940, title: "Sparks", artist: null }),
        track({ startTime: 1690, title: "Hype Boy", artist: "NewJeans", note: "레전드" }),
        track({ startTime: 2640, title: null }),
        track(),
        track({ kind: "chapter", startTime: 0, title: "오프닝", artist: null }),
      ],
    });
    const examples: { format: CommentFormat; text: string }[] = [
      { format: "standard", text: `00:00:00 🎙️ 오프닝
00:14:32 윤하 - 사건의 지평선
00:28:10 NewJeans - Hype Boy (레전드)
01:05:40 Sparks` },
      { format: "bracket", text: `[00:00:00] 🎙️ 오프닝
[00:14:32] 윤하 - 사건의 지평선
[00:28:10] NewJeans - Hype Boy (레전드)
[01:05:40] Sparks` },
      { format: "title-first", text: `00:00:00 🎙️ 오프닝
00:14:32 사건의 지평선 / 윤하
00:28:10 Hype Boy / NewJeans (레전드)
01:05:40 Sparks` },
      { format: "markdown", text: `- **00:00:00** 🎙️ 오프닝
- **00:14:32** 윤하 - 사건의 지평선
- **00:28:10** NewJeans - Hype Boy (레전드)
- **01:05:40** Sparks` },
    ];
    for (const { format, text } of examples) {
      expect(formatComment(example, format)).toBe(text);
    }
    expect(formatComment(example)).toBe(examples[0].text);
    expect(COMMENT_FORMATS).toEqual([
      { value: "standard", label: "00:00 가수 - 제목" },
      { value: "bracket", label: "[00:00] 가수 - 제목" },
      { value: "title-first", label: "00:00 제목 / 가수" },
      { value: "markdown", label: "Markdown 목록" },
    ]);
  });

  it("formats tracks as YouTube comment lines", () => {
    const tracks = [
      track({ startTime: 1690, title: "Hype Boy", artist: "NewJeans" }), // out of order: the function sorts
      track({ startTime: 872.9 }), // seconds under one are dropped
    ];
    expect(formatComment(input({ tracks }))).toBe("00:14:32 윤하 - 사건의 지평선\n00:28:10 NewJeans - Hype Boy");
  });

  it("uses MM:SS under an hour", () => {
    const tracks = [track({ startTime: 872 }), track({ startTime: 1690, title: "Hype Boy", artist: "NewJeans" })];
    expect(formatComment(input({ tracks, durationSeconds: 3000 }))).toBe("14:32 윤하 - 사건의 지평선\n28:10 NewJeans - Hype Boy");
  });

  it("falls back to the latest start time", () => {
    const tracks = [track({ startTime: 872 }), track({ startTime: 3700, title: "Hype Boy", artist: "NewJeans" })];
    expect(formatComment(input({ tracks, durationSeconds: null }))).toBe("00:14:32 윤하 - 사건의 지평선\n01:01:40 NewJeans - Hype Boy");
    expect(formatComment(input({ tracks: [track({ startTime: 872 })], durationSeconds: null }))).toBe("14:32 윤하 - 사건의 지평선");
  });

  it("skips untitled tracks and handles missing artists", () => {
    const tracks = [
      track({ startTime: 100, title: null, artist: null }), // a candidate: no song name yet
      track({ startTime: 200, title: "Hype Boy", artist: null }),
      track({ startTime: 300, title: null, artist: "윤하" }),
    ];
    expect(formatComment(input({ tracks }))).toBe("00:03:20 Hype Boy");
    expect(formatComment(input({ tracks: [tracks[0], tracks[2]] }))).toBe("");
    expect(formatComment(input({ tracks: [] }))).toBe("");
  });

  it("appends a note in parentheses when present", () => {
    const tracks = [
      track({ startTime: 872, note: "감동 레전드 구간 😭" }),
      track({ startTime: 1690, title: "Hype Boy", artist: null, note: "Acoustic ver." }),
      track({ startTime: 2000, title: "Sparks", artist: "Coldplay", note: null }),
    ];
    expect(formatComment(input({ tracks }))).toBe(
      "00:14:32 윤하 - 사건의 지평선 (감동 레전드 구간 😭)\n00:28:10 Hype Boy (Acoustic ver.)\n00:33:20 Coldplay - Sparks",
    );
  });
});

describe("toCsv", () => {
  it("builds an Excel-friendly CSV", () => {
    const tracks = [
      track({ startTime: 1690, endTime: null, title: 'Hype Boy, "Acoustic"', artist: "NewJeans", confidence: null }),
      track({ startTime: 2400, endTime: null, title: null, artist: null }), // a candidate stays in the CSV
      track({ startTime: 872, endTime: 1094.9, title: "사건의 지평선\n(Live)", artist: "윤하", confidence: 0.93 }),
    ];
    expect(toCsv(input({ tracks }))).toBe(
      "\uFEFFstart,end,artist,title,confidence\r\n" +
        '00:14:32,00:18:14,윤하,"사건의 지평선\n(Live)",0.93\r\n' +
        '00:28:10,,NewJeans,"Hype Boy, ""Acoustic""",\r\n' +
        "00:40:00,,,,",
    );
  });
});

describe("exportFileName", () => {
  it("builds safe export file names", () => {
    expect(exportFileName("a/b:c", "txt")).toBe("a_b_c-tracklist.txt");
    expect(exportFileName('x\\y*z?"w<v>u|t\u0007s', "csv")).toBe("x_y_z__w_v_u_t_s-tracklist.csv");
    expect(exportFileName(null, "txt")).toBe("tracklist.txt");
    expect(exportFileName("a".repeat(150), "csv")).toBe(`${"a".repeat(100)}-tracklist.csv`);
    expect(exportFileName("😀".repeat(150), "txt")).toBe(`${"😀".repeat(100)}-tracklist.txt`); // never cuts a character in half
  });
});

describe("chapter export", () => {
  it("exports chapters alongside songs", () => {
    const tracks = [
      { ...track({ startTime: 60 }), kind: "song" as const },
      { ...track({ startTime: 0, title: "오프닝", artist: null, note: "시작" }), kind: "chapter" as const },
      { ...track({ startTime: 30, title: null }), kind: "song" as const },
      { ...track({ startTime: 60, title: "토크", artist: null }), kind: "chapter" as const },
    ];
    expect(formatComment(input({ tracks, durationSeconds: 100 }))).toBe(
      "00:00 🎙️ 오프닝 (시작)\n01:00 윤하 - 사건의 지평선\n01:00 🎙️ 토크",
    );
    expect(toCsv(input({ tracks: [tracks[1]], durationSeconds: 100 }))).toBe(
      "\uFEFFstart,end,artist,title,confidence\r\n00:00,,,오프닝,",
    );
  });
});
