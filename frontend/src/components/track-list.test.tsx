import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Track } from "@/lib/tracks";
import { TrackList } from "./track-list";
import { BUTTON_OUTLINE_SM, BUTTON_PRIMARY_SM, CARD, ICON, INPUT } from "./ui";

function track(overrides: Partial<Track> = {}): Track {
  return {
    id: 1,
    startTime: 872,
    endTime: 1094,
    title: "사건의 지평선",
    artist: "윤하",
    note: null,
    confidence: null,
    kind: "song", method: "manual",
    ...overrides,
  };
}

function reply(body: unknown, status = 200) {
  return { ok: status >= 200 && status < 300, status, json: async () => body };
}

// Holds the list the way JobView does: the new list replaces the old one.
function Harness({ initial, durationSeconds = 15158 }: { initial: Track[]; durationSeconds?: number | null }) {
  const [tracks, setTracks] = useState(initial);
  return <TrackList jobId={3} tracks={tracks} durationSeconds={durationSeconds} onChange={setTracks} />;
}

function stubFetch(response: unknown) {
  const fetchMock = vi.fn().mockResolvedValue(response);
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function fill(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

const edit = (title: string) => fireEvent.click(screen.getByRole("button", { name: `${title} 수정` }));
const askToDelete = (title: string) => fireEvent.click(screen.getByRole("button", { name: `${title} 삭제` }));
const confirmGroup = (title: string) => screen.getByRole("group", { name: `${title} 삭제 확인` });
const save = () => fireEvent.click(screen.getByRole("button", { name: "저장" }));
// A row is [text | buttons]; this is the text half.
const rowTexts = () => screen.getAllByRole("listitem").map((row) => row.firstElementChild?.firstElementChild?.textContent);
const body = (fetchMock: ReturnType<typeof stubFetch>) => JSON.parse(fetchMock.mock.calls[0][1].body);

const SONGS = [track({ id: 1, startTime: 872, endTime: 1094 }), track({ id: 2, startTime: 1690, endTime: null, title: "Hype Boy", artist: "NewJeans" })];

describe("TrackList", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("shows only matching tracks but saves the full list", async () => {
    const tracks = [...SONGS, track({ id: 3, startTime: 3940, title: "Sparks", artist: null })];
    const saved = { ...SONGS[1], title: "Hype Boy Live" };
    const fetchMock = stubFetch(reply(saved));
    const onChange = vi.fn();
    const { rerender } = render(<TrackList jobId={3} tracks={tracks} durationSeconds={null} onChange={onChange} query="hype" />);

    expect(screen.getAllByRole("listitem")).toHaveLength(1);
    expect(screen.getByText("Hype Boy")).toBeVisible();
    expect(screen.queryByText("사건의 지평선")).not.toBeInTheDocument();
    expect(screen.queryByText("Sparks")).not.toBeInTheDocument();
    expect(screen.getByText("00:28:10")).toBeVisible();
    edit("Hype Boy");
    fill("곡명", "Hype Boy Live");
    save();

    await waitFor(() => expect(onChange).toHaveBeenCalledWith([tracks[0], saved, tracks[2]]));
    expect(body(fetchMock)).toEqual({ title: "Hype Boy Live" });

    rerender(<TrackList jobId={3} tracks={[tracks[0], saved, tracks[2]]} durationSeconds={null} onChange={onChange} query="hype" />);
    stubFetch({ status: 204 });
    askToDelete("Hype Boy Live");
    fireEvent.click(within(confirmGroup("Hype Boy Live")).getByRole("button", { name: "삭제" }));
    await waitFor(() => expect(onChange).toHaveBeenLastCalledWith([tracks[0], tracks[2]]));
  });

  it("says when no track matches", () => {
    const props = { jobId: 3, tracks: SONGS, durationSeconds: 15158, onChange: vi.fn(), query: "없는곡" };
    const { rerender } = render(<TrackList {...props} />);

    expect(screen.getByText("검색과 맞는 트랙이 없어요")).toBeVisible();
    expect(screen.getByText("검색과 맞는 트랙이 없어요")).toHaveClass("rounded-xl", "border", "border-dashed", "border-outline-variant", "bg-surface-container-low", "p-4", "text-on-surface-variant");
    expect(screen.queryByRole("list")).not.toBeInTheDocument();

    rerender(<TrackList {...props} tracks={[]} />);
    expect(screen.queryByText("검색과 맞는 트랙이 없어요")).not.toBeInTheDocument();
    expect(screen.getByText("아직 트랙이 없어요. 곡이 시작한 시각과 곡명을 넣어 추가해 보세요.")).toBeVisible();
  });

  it("lets the play block take the free width", () => {
    const props = {
      jobId: 3,
      onChange: vi.fn(),
      tracks: [track({ title: null, artist: null, confidence: 0.874, method: "segment" })],
      durationSeconds: 15158,
    };
    const { rerender } = render(<TrackList {...props} onPlay={vi.fn()} />);

    expect(screen.getByRole("button", { name: "제목 없음 재생" })).toHaveClass("flex-1", "min-w-0");
    expect(screen.getByText("가창 감지")).toBeInTheDocument();

    rerender(<TrackList {...props} />);
    const info = screen.getByText("곡명 미확인").parentElement?.parentElement;
    expect(info).toHaveClass("flex-1", "min-w-0");
    expect(screen.queryByRole("button", { name: "제목 없음 재생" })).not.toBeInTheDocument();
  });

  it("uses icon buttons for edit and delete", () => {
    render(<TrackList jobId={3} onChange={vi.fn()} tracks={SONGS} durationSeconds={15158} />);

    for (const song of SONGS) {
      const editButton = screen.getByRole("button", { name: `${song.title} 수정` });
      const deleteButton = screen.getByRole("button", { name: `${song.title} 삭제` });
      expect(editButton.textContent?.trim()).toBe("");
      expect(deleteButton.textContent?.trim()).toBe("");
      expect(editButton.querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-pencil", ...ICON.split(" "));
      expect(deleteButton.querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-trash-2", ...ICON.split(" "));
    }

    edit("사건의 지평선");
    expect(screen.getByRole("form", { name: "사건의 지평선 편집" })).toBeInTheDocument();
    expect(screen.getByLabelText("시작 시각")).toHaveFocus();
    fireEvent.click(screen.getByRole("button", { name: "취소" }));
    expect(screen.getByRole("button", { name: "사건의 지평선 수정" })).toHaveFocus();

    askToDelete("사건의 지평선");
    const group = within(confirmGroup("사건의 지평선"));
    expect(group.getByRole("button", { name: "삭제" }).textContent?.trim()).toBe("삭제");
    expect(group.getByRole("button", { name: "취소" }).textContent?.trim()).toBe("취소");
    expect(group.getByRole("button", { name: "취소" })).toHaveFocus();
  });

  it("labels a detected singing candidate without a percentage", () => {
    render(<Harness initial={[
      track({ method: "segment", confidence: 0.134, title: null, artist: null }),
      track({ id: 2, method: "segment", confidence: null }),
      track({ id: 3, method: "manual", confidence: 0.134 }),
      track({ id: 4, method: "segment", kind: "chapter", confidence: 0.134 }),
    ]} />);

    const [candidate, confirmed, manual, chapter] = screen.getAllByRole("listitem").map((row) => within(row));
    const badge = candidate.getByText("가창 감지");
    expect(badge).toBeVisible();
    expect(badge).toHaveClass("rounded-md", "border", "border-outline-variant", "px-1.5", "py-0.5", "text-xs", "font-semibold", "text-tertiary");
    expect(badge).not.toHaveClass("tabular-nums");
    expect(badge.parentElement).toBe(candidate.getByText("00:14:32").parentElement);
    expect(confirmed.getByText("가창 감지")).toBeVisible();
    expect(manual.queryByText("가창 감지")).not.toBeInTheDocument();
    expect(chapter.queryByText("가창 감지")).not.toBeInTheDocument();
    expect(screen.queryAllByText(/가창 \d+%/)).toHaveLength(0);
  });

  it("calls an untitled track 곡명 미확인", () => {
    render(<Harness initial={[track({ title: null, artist: null })]} />);

    expect(screen.getByText("곡명 미확인")).toBeVisible();
    expect(screen.queryByText("곡명 입력 필요")).not.toBeInTheDocument();
  });

  it("draws each track as a card with a play tile and a time chip", () => {
    const props = { jobId: 3, onChange: vi.fn(), tracks: SONGS, durationSeconds: 15158, onPlay: vi.fn() };
    const { rerender } = render(<TrackList {...props} />);

    expect(screen.getByRole("list")).toHaveClass("flex", "flex-col", "gap-3");
    expect(screen.getByRole("list")).not.toHaveClass("divide-y", "border", "overflow-hidden");
    for (const song of SONGS) {
      const play = screen.getByRole("button", { name: `${song.title} 재생` });
      expect(play.closest("li")).toHaveClass(...CARD.split(" "), "p-4", "hover:bg-surface-container-low");
      expect(play).toHaveClass("flex", "items-start", "gap-3");
      const tile = play.firstElementChild;
      expect(tile?.tagName).toBe("SPAN");
      expect(tile).toHaveAttribute("aria-hidden", "true");
      expect(tile).toHaveClass("grid", "size-10", "shrink-0", "place-items-center", "rounded-lg", "bg-surface-container", "text-on-surface-variant");
      expect(tile?.querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-play", ...ICON.split(" "));
      expect(play.lastElementChild).toHaveClass("flex", "min-w-0", "flex-col", "gap-1");
    }
    const time = screen.getByText("00:14:32");
    expect(time).toHaveClass("rounded-md", "bg-surface-container", "px-2", "py-0.5", "font-mono", "text-sm", "tabular-nums", "text-secondary");
    expect(time.parentElement).toHaveClass("flex", "flex-wrap", "items-center", "gap-2");
    expect(screen.getByText("3:42")).toHaveClass("font-mono", "text-sm", "tabular-nums", "text-on-surface-variant");

    rerender(<TrackList {...props} nowPlayingTrackId={SONGS[0].id} playbackStatus="playing" />);
    const playing = screen.getByRole("button", { name: "사건의 지평선 일시정지" });
    expect(playing.closest("li")).toHaveClass("rounded-xl", "border", "border-secondary", "bg-primary-container/25", "p-4");
    for (const className of ["border-outline-variant", "bg-surface-container-lowest", "hover:bg-surface-container-low"]) {
      expect(playing.closest("li")).not.toHaveClass(className);
    }
    expect(playing.firstElementChild).toHaveClass("bg-primary-container", "text-on-primary-container");
    expect(playing.firstElementChild).not.toHaveClass("bg-surface-container", "text-on-surface-variant");
    expect(playing.firstElementChild).toHaveAttribute("data-state", "playing");
    expect(within(playing).getByTestId("equalizer").parentElement).toBe(playing.firstElementChild);
    expect(playing.firstElementChild?.querySelector('svg[aria-hidden="true"]')).toHaveClass("lucide-pause", ...ICON.split(" "));
    expect(within(playing).getByText("재생 중")).toHaveClass("text-sm", "font-semibold", "text-secondary");
    expect(screen.getByRole("button", { name: "Hype Boy 재생" }).closest("li")).toHaveClass(...CARD.split(" "));
  });

  it("has no play tile without a player", () => {
    render(<TrackList jobId={3} onChange={vi.fn()} tracks={SONGS} durationSeconds={15158} />);

    for (const row of screen.getAllByRole("listitem")) {
      expect(row).toHaveClass(...CARD.split(" "));
      expect(row.querySelector('span[aria-hidden="true"].size-10')).toBeNull();
      expect(within(row).queryByRole("button", { name: / 재생$/ })).not.toBeInTheDocument();
    }
  });

  it("renders tracks in time order", () => {
    const tracks = [
      track({ id: 1, startTime: 872, endTime: 1094, title: "사건의 지평선", artist: "윤하" }),
      track({ id: 2, startTime: 1690, endTime: null, title: "Hype Boy", artist: "NewJeans" }),
    ];
    const { rerender } = render(<TrackList jobId={3} onChange={vi.fn()} tracks={tracks} durationSeconds={15158} />);

    const rows = screen.getAllByRole("listitem").map((row) => within(row));
    expect(rows).toHaveLength(2);
    expect(rows[0].getByText("00:14:32")).toBeInTheDocument(); // an hour-long video: HH:MM:SS
    expect(rows[0].getByText("3:42")).toBeInTheDocument();
    expect(rows[0].getByText("사건의 지평선")).toBeInTheDocument();
    expect(rows[0].getByText("윤하")).toBeInTheDocument();
    expect(rows[1].getByText("00:28:10")).toBeInTheDocument();
    expect(rows[1].getByText("Hype Boy")).toBeInTheDocument();
    expect(rows[1].getByText("NewJeans")).toBeInTheDocument();
    // Only the row with an end time has a length.
    expect(rows[1].queryByText(/^\d+:\d{2}$/)).not.toBeInTheDocument();
    expect(rows[0].getByText("00:14:32")).toHaveClass("font-mono", "tabular-nums");

    // A video under an hour uses MM:SS, and a track with no name or artist still has a row.
    rerender(<TrackList jobId={3} onChange={vi.fn()} tracks={[track({ title: null, artist: null })]} durationSeconds={2700} />);
    const [row] = screen.getAllByRole("listitem").map((item) => within(item));
    expect(row.getByText("14:32")).toBeInTheDocument();
    expect(row.getByText("곡명 미확인")).toBeInTheDocument();
  });

  it("highlights untitled candidates", async () => {
    const named = track({ id: 1, startTime: 100, endTime: 160 });
    const first = track({ id: 2, startTime: 300, endTime: 360, title: null, artist: null, kind: "song", method: "segment", confidence: 0.9 });
    const second = track({ id: 3, startTime: 500, endTime: 570, title: null, artist: null, kind: "song", method: "segment" });
    const fetchMock = stubFetch(reply({ ...first, title: "Hype Boy" }));
    render(<Harness initial={[named, first, second]} />);

    const [namedRow, firstRow, secondRow] = screen.getAllByRole("listitem").map((row) => within(row));
    expect(namedRow.queryByText("곡명 미확인")).not.toBeInTheDocument();
    for (const row of [firstRow, secondRow]) {
      // A to-do, not a warning: the secondary token, never the error one, and Korean words stay whole.
      const badge = row.getByText("곡명 미확인");
      expect(badge).toHaveClass("break-keep", "text-secondary", "border-secondary");
      expect(badge).not.toHaveClass("text-error");
      expect(row.getByRole("button", { name: "제목 없음 수정" })).toBeInTheDocument();
    }
    expect(firstRow.getByText("00:05:00")).toBeInTheDocument(); // the row still shows its time and length
    expect(firstRow.getByText("1:00")).toBeInTheDocument();

    // Naming a candidate takes its badge away; the other one keeps it.
    fireEvent.click(firstRow.getByRole("button", { name: "제목 없음 수정" }));
    fill("곡명", "Hype Boy");
    save();
    await waitFor(() => expect(screen.getAllByText("곡명 미확인")).toHaveLength(1));
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(screen.getByText("Hype Boy")).toBeInTheDocument();
  });

  it("colors the timestamp and the playing row with the accent and styles the row buttons", () => {
    render(
      <TrackList
        jobId={3}
        onChange={vi.fn()}
        tracks={[...SONGS, track({ id: 3, startTime: 2000, title: null, artist: null })]}
        durationSeconds={15158}
        onPlay={vi.fn()}
        nowPlayingTrackId={SONGS[0].id}
        playbackStatus="playing"
      />,
    );

    const [playing, idle, untitled] = screen.getAllByRole("listitem");
    expect(playing.parentElement).toHaveClass("flex", "flex-col", "gap-3");
    expect(playing).toHaveClass("border-secondary", "bg-primary-container/25");
    expect(idle).toHaveClass(...CARD.split(" "));
    expect(idle).not.toHaveClass("bg-primary-container/25");
    expect(idle).toHaveClass("hover:bg-surface-container-low");
    expect(within(playing).getByText("재생 중")).toHaveClass("text-sm", "font-semibold", "text-secondary");
    expect(within(playing).getByText("00:14:32")).toHaveClass("text-secondary");
    expect(within(playing).getByText("00:14:32")).not.toHaveClass("text-primary");
    expect(within(playing).getByRole("button", { name: "사건의 지평선 일시정지" })).toHaveClass("focus-visible:outline-secondary");
    expect(within(playing).getByRole("button", { name: "사건의 지평선 수정" })).toHaveClass(...BUTTON_OUTLINE_SM.split(" "));
    const remove = within(playing).getByRole("button", { name: "사건의 지평선 삭제" });
    expect(remove).toHaveClass(...BUTTON_OUTLINE_SM.replace("text-on-surface", "text-error").split(" "));
    expect(remove).not.toHaveClass("text-on-surface");
    expect(within(untitled).getByText("곡명 미확인")).toHaveClass("rounded-full", "border-secondary", "text-xs");

    fireEvent.click(remove);
    const group = within(confirmGroup("사건의 지평선"));
    expect(group.getByRole("button", { name: "삭제" })).toHaveClass("text-error");
    expect(group.getByRole("button", { name: "취소" })).toHaveClass(...BUTTON_OUTLINE_SM.split(" "));
  });

  it("gives the edit form and the suggestion picker the shared classes and a focus outline", () => {
    render(
      <TrackList
        jobId={3}
        onChange={vi.fn()}
        tracks={[
          track({ id: 1 }),
          track({ id: 2, startTime: 2000, title: null, artist: null, suggestions: [{ id: "first", title: "별빛", artist: "가수 A" }] }),
        ]}
        durationSeconds={15158}
      />,
    );

    const [editable, candidate] = screen.getAllByRole("listitem").map((item) => within(item));
    edit("사건의 지평선");
    for (const label of ["시작 시각", "끝 시각", "곡명", "아티스트", "메모"]) {
      expect(screen.getByLabelText(label)).toHaveClass(...INPUT.split(" "));
    }
    expect(screen.getByLabelText("시작 시각")).toHaveClass("font-mono", "tabular-nums");
    expect(screen.getByLabelText("곡명")).not.toHaveClass("font-mono");
    expect(screen.getByRole("button", { name: "저장" })).toHaveClass(...BUTTON_PRIMARY_SM.split(" "));
    expect(screen.getByRole("button", { name: "취소" })).toHaveClass(...BUTTON_OUTLINE_SM.split(" "));
    expect(editable.queryByText("추천 곡 1개")).not.toBeInTheDocument();

    expect(candidate.getByText("추천 곡 1개")).toHaveClass("text-secondary", "focus-visible:outline-secondary");
    expect(candidate.getByRole("radio")).toHaveClass("accent-secondary", "focus-visible:outline-secondary");
    expect(candidate.getByRole("radio")).not.toHaveClass("accent-primary");
    expect(candidate.getByRole("button", { name: "선택한 곡 확정" })).toHaveClass(...BUTTON_PRIMARY_SM.split(" "));
  });

  it("keeps the monospace font on start times", () => {
    render(<TrackList jobId={3} onChange={vi.fn()} tracks={[track()]} durationSeconds={15158} />);
    expect(screen.getByText("00:14:32")).toHaveClass("font-mono", "tabular-nums");
  });

  it("shows a track's note", () => {
    render(
      <TrackList
        jobId={3}
        onChange={vi.fn()}
        tracks={[track({ note: "감동 레전드 구간 😭" }), track({ id: 2, note: null, title: "Hype Boy" })]}
        durationSeconds={15158}
      />,
    );

    expect(screen.getByText("감동 레전드 구간 😭")).toBeInTheDocument();
    expect(screen.getAllByRole("listitem")[1]).not.toHaveTextContent(/😭/);
  });

  it("shows an empty state", () => {
    render(<TrackList jobId={3} onChange={vi.fn()} tracks={[]} durationSeconds={null} />);

    expect(screen.getByText("아직 트랙이 없어요. 곡이 시작한 시각과 곡명을 넣어 추가해 보세요.")).toBeInTheDocument();
    expect(screen.queryByRole("list")).not.toBeInTheDocument();
  });

  it("saves only edited fields", async () => {
    const saved = { ...SONGS[0], title: "새 곡명" };
    const fetchMock = stubFetch(reply(saved));
    render(<Harness initial={SONGS} />);

    edit("사건의 지평선");
    expect(screen.getByRole("form", { name: "사건의 지평선 편집" })).toBeInTheDocument();
    expect(screen.getByLabelText("시작 시각")).toHaveValue("00:14:32");
    expect(screen.getByLabelText("끝 시각")).toHaveValue("00:18:14");
    expect(screen.getByLabelText("곡명")).toHaveValue("사건의 지평선");
    expect(screen.getByLabelText("아티스트")).toHaveValue("윤하");

    fill("곡명", " 새 곡명 ");
    save();

    await waitFor(() => expect(screen.queryByRole("form")).not.toBeInTheDocument());
    expect(fetchMock.mock.calls[0][0]).toBe("http://localhost:8000/jobs/3/tracks/1");
    expect(fetchMock.mock.calls[0][1].method).toBe("PATCH");
    expect(body(fetchMock)).toEqual({ title: "새 곡명" }); // nothing else is sent
    expect(rowTexts()).toEqual(["00:14:323:42새 곡명윤하", "00:28:10Hype BoyNewJeans"]);
  });

  it("loads a track's note into the edit form", () => {
    const withNote = [
      track({ id: 1, note: "감동 레전드 구간 😭" }),
      track({ id: 2, note: null, title: "Hype Boy", artist: "NewJeans" }),
    ];
    render(<Harness initial={withNote} />);

    edit("사건의 지평선");
    expect(screen.getByLabelText("메모")).toHaveValue("감동 레전드 구간 😭");
    fireEvent.click(screen.getByRole("button", { name: "취소" })); // leave edit mode without saving

    edit("Hype Boy");
    expect(screen.getByLabelText("메모")).toHaveValue("");
  });

  it("saves only a changed note", async () => {
    const saved = { ...SONGS[0], note: "감동 레전드 구간 😭" };
    const fetchMock = stubFetch(reply(saved));
    render(<Harness initial={SONGS} />);

    edit("사건의 지평선");
    fill("메모", "감동 레전드 구간 😭");
    save();

    await waitFor(() => expect(screen.queryByRole("form")).not.toBeInTheDocument());
    expect(body(fetchMock)).toEqual({ note: "감동 레전드 구간 😭" }); // nothing else is sent
    expect(screen.getByText("감동 레전드 구간 😭")).toBeInTheDocument();
  });

  it("clears a note", async () => {
    const withNote = [{ ...SONGS[0], note: "감동 레전드 구간 😭" }, SONGS[1]];
    const saved = { ...withNote[0], note: null };
    const fetchMock = stubFetch(reply(saved));
    render(<Harness initial={withNote} />);

    edit("사건의 지평선");
    fill("메모", "  ");
    save();

    await waitFor(() => expect(screen.queryByRole("form")).not.toBeInTheDocument());
    expect(body(fetchMock)).toEqual({ note: null });
    expect(screen.queryByText("감동 레전드 구간 😭")).not.toBeInTheDocument();
  });

  it("moves an edited track to its place in time", async () => {
    const saved = { ...SONGS[0], startTime: 2000, endTime: 2222 };
    const fetchMock = stubFetch(reply(saved));
    render(<Harness initial={SONGS} />);

    edit("사건의 지평선");
    fill("시작 시각", "33:20");
    fill("끝 시각", "37:02");
    save();

    await waitFor(() => expect(rowTexts()[0]).toContain("Hype Boy"));
    expect(body(fetchMock)).toEqual({ startTime: 2000, endTime: 2222 });
    expect(rowTexts()[1]).toBe("00:33:203:42사건의 지평선윤하");
  });

  it("sends null when clearing optional fields", async () => {
    const saved = { ...SONGS[0], endTime: null, artist: null };
    const fetchMock = stubFetch(reply(saved));
    render(<Harness initial={SONGS} />);

    edit("사건의 지평선");
    fill("끝 시각", "");
    fill("아티스트", "  ");
    save();

    await waitFor(() => expect(rowTexts()[0]).toBe("00:14:32사건의 지평선"));
    expect(body(fetchMock)).toEqual({ endTime: null, artist: null });
  });

  it("sends a set value for an optional field that was empty", async () => {
    const fetchMock = stubFetch(reply({ ...SONGS[1], endTime: 1900, artist: "뉴진스" }));
    render(<Harness initial={SONGS} />);

    edit("Hype Boy");
    expect(screen.getByLabelText("끝 시각")).toHaveValue("");
    fill("끝 시각", "31:40");
    fill("아티스트", "뉴진스");
    save();

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(body(fetchMock)).toEqual({ endTime: 1900, artist: "뉴진스" });
  });

  it("names a candidate track", async () => {
    const candidate = track({ id: 4, endTime: null, title: null, artist: null });
    const fetchMock = stubFetch(reply({ ...candidate, title: "Hype Boy" }));
    render(<Harness initial={[candidate]} />);

    edit("제목 없음");
    expect(screen.getByLabelText("곡명")).toHaveValue("");
    expect(screen.getByLabelText("아티스트")).toHaveValue("");
    fill("곡명", "Hype Boy");
    save();

    await waitFor(() => expect(rowTexts()[0]).toBe("00:14:32Hype Boy"));
    expect(body(fetchMock)).toEqual({ title: "Hype Boy" });
  });

  it("stays in edit mode when it cannot save", async () => {
    const fetchMock = stubFetch(reply({ detail: "boom" }, 500));
    render(<Harness initial={SONGS} />);

    edit("사건의 지평선");
    fill("곡명", "새 곡명");
    save();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(screen.getByRole("form", { name: "사건의 지평선 편집" })).toBeInTheDocument();
    expect(screen.getByLabelText("곡명")).toHaveValue("새 곡명");

    // Times that are not times are not sent at all.
    fill("시작 시각", "1:60");
    save();
    fill("시작 시각", "00:14:32");
    fill("끝 시각", "abc");
    save();
    await Promise.resolve();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("form")).toBeInTheDocument();
  });

  it("rejects malformed timestamps while editing", async () => {
    const fetchMock = stubFetch(reply({ ...SONGS[0], title: "새 곡명" }));
    const message = "시각은 00:14:32 또는 14:32 형식으로 입력해 주세요";
    render(<Harness initial={SONGS} />);

    edit("사건의 지평선");
    fill("시작 시각", "1:60");
    save();
    expect(await screen.findByRole("alert")).toHaveTextContent(message);

    fill("시작 시각", "00:14:32");
    fill("끝 시각", "abc");
    save();
    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(fetchMock).not.toHaveBeenCalled();

    // Fixing it and saving again clears the message.
    fill("끝 시각", "00:18:14");
    fill("곡명", "새 곡명");
    save();
    await waitFor(() => expect(screen.queryByRole("form")).not.toBeInTheDocument());
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("shows server errors while editing", async () => {
    render(<Harness initial={SONGS} />);
    edit("사건의 지평선");
    fill("곡명", "새 곡명");

    stubFetch(reply({ detail: "endTime must be greater than startTime" }, 422));
    save();
    expect(await screen.findByRole("alert")).toHaveTextContent("끝 시각은 시작 시각보다 늦어야 해요");
    expect(screen.queryByText(/endTime/)).not.toBeInTheDocument(); // the server's English never reaches the screen

    stubFetch(reply({ detail: [{ loc: ["body", "title"], msg: "too long" }] }, 422));
    save();
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("입력값을 확인해 주세요"));

    let finish: (value: unknown) => void = () => {};
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(new Promise((resolve) => (finish = resolve))));
    save();
    expect(screen.getByRole("button", { name: "저장" })).toBeDisabled();
    finish(reply({ detail: "boom" }, 500));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("트랙을 저장하지 못했어요"));
    expect(screen.getByRole("button", { name: "저장" })).toBeEnabled();
    expect(screen.getByLabelText("곡명")).toHaveValue("새 곡명");
  });

  it("cancels an edit", async () => {
    const fetchMock = stubFetch(reply({}));
    render(<Harness initial={SONGS} />);

    edit("사건의 지평선");
    fill("곡명", "새 곡명");
    fill("시작 시각", "abc");
    save(); // leaves a message behind
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "취소" }));

    expect(screen.queryByRole("form")).not.toBeInTheDocument();
    expect(rowTexts()[0]).toBe("00:14:323:42사건의 지평선윤하");
    expect(fetchMock).not.toHaveBeenCalled();

    // Opening it again starts from the saved values, with no old message.
    edit("사건의 지평선");
    expect(screen.getByLabelText("곡명")).toHaveValue("사건의 지평선");
    expect(screen.getByLabelText("시작 시각")).toHaveValue("00:14:32");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("moves focus into the edit form and back", async () => {
    stubFetch(reply({ ...SONGS[0], title: "새 곡명" }));
    render(<Harness initial={SONGS} />);
    const editButton = () => screen.getByRole("button", { name: /사건의 지평선 수정|새 곡명 수정/ });

    expect(document.body).toHaveFocus(); // nothing is pulled into focus just by showing the list
    edit("사건의 지평선");
    expect(screen.getByLabelText("시작 시각")).toHaveFocus();

    fireEvent.click(screen.getByRole("button", { name: "취소" }));
    expect(editButton()).toHaveFocus();

    edit("사건의 지평선");
    fireEvent.keyDown(screen.getByLabelText("곡명"), { key: "Escape" });
    expect(screen.queryByRole("form")).not.toBeInTheDocument();
    expect(editButton()).toHaveFocus();

    edit("사건의 지평선");
    fill("곡명", "새 곡명");
    save();
    await waitFor(() => expect(screen.queryByRole("form")).not.toBeInTheDocument());
    expect(editButton()).toHaveFocus();

    // Another key does not close it.
    edit("새 곡명");
    fireEvent.keyDown(screen.getByLabelText("곡명"), { key: "a" });
    expect(screen.getByRole("form")).toBeInTheDocument();
  });

  it("deletes a track after confirmation", async () => {
    const fetchMock = stubFetch({ ok: true, status: 204 });
    render(<Harness initial={SONGS} />);

    askToDelete("사건의 지평선");
    expect(fetchMock).not.toHaveBeenCalled(); // asking is not deleting
    const group = within(confirmGroup("사건의 지평선"));
    expect(group.getByText("삭제할까요?")).toBeInTheDocument();
    fireEvent.click(group.getByRole("button", { name: "삭제" }));

    await waitFor(() => expect(rowTexts()).toEqual(["00:28:10Hype BoyNewJeans"]));
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/jobs/3/tracks/1", { method: "DELETE", credentials: "include" });
    expect(screen.getByRole("region", { name: "트랙 목록" })).toHaveFocus(); // the row that had focus is gone
  });

  it("keeps the track when deletion fails", async () => {
    const fetchMock = stubFetch({ ok: false, status: 500 });
    render(<Harness initial={SONGS} />);

    askToDelete("사건의 지평선");
    fireEvent.click(within(confirmGroup("사건의 지평선")).getByRole("button", { name: "삭제" }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(rowTexts()).toHaveLength(2);
    expect(confirmGroup("사건의 지평선")).toBeInTheDocument();
  });

  it("keeps the track when deletion is cancelled", () => {
    const fetchMock = stubFetch({ ok: true, status: 204 });
    render(<Harness initial={SONGS} />);

    askToDelete("사건의 지평선");
    fireEvent.click(within(confirmGroup("사건의 지평선")).getByRole("button", { name: "취소" }));

    expect(screen.queryByRole("group")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "사건의 지평선 삭제" })).toBeInTheDocument();
    expect(rowTexts()).toHaveLength(2);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("shows an error when deletion fails", async () => {
    let finish: (value: unknown) => void = () => {};
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(new Promise((resolve) => (finish = resolve))));
    render(<Harness initial={SONGS} />);

    askToDelete("사건의 지평선");
    const group = within(confirmGroup("사건의 지평선"));
    fireEvent.click(group.getByRole("button", { name: "삭제" }));
    // No second request while one is out. aria-disabled, not disabled, so the button keeps focus.
    expect(group.getByRole("button", { name: "삭제" })).toHaveAttribute("aria-disabled", "true");
    expect(group.getByRole("button", { name: "취소" })).toHaveAttribute("aria-disabled", "true");
    fireEvent.click(group.getByRole("button", { name: "삭제" }));
    fireEvent.click(group.getByRole("button", { name: "취소" }));
    expect(confirmGroup("사건의 지평선")).toBeInTheDocument();

    finish({ ok: false, status: 500 });
    expect(await screen.findByRole("alert")).toHaveTextContent("트랙을 삭제하지 못했어요");
    expect(group.getByRole("button", { name: "삭제" })).toHaveAttribute("aria-disabled", "false");

    // Cancelling drops the message; the next ask starts clean.
    fireEvent.click(group.getByRole("button", { name: "취소" }));
    askToDelete("사건의 지평선");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("moves focus into the delete confirmation and back", async () => {
    stubFetch({ ok: false, status: 500 });
    render(<Harness initial={SONGS} />);

    askToDelete("사건의 지평선");
    const group = () => within(confirmGroup("사건의 지평선")); // a new element each time it opens
    expect(group().getByRole("button", { name: "취소" })).toHaveFocus(); // not the destructive button

    fireEvent.click(group().getByRole("button", { name: "취소" }));
    expect(screen.getByRole("button", { name: "사건의 지평선 삭제" })).toHaveFocus();

    askToDelete("사건의 지평선");
    fireEvent.keyDown(group().getByRole("button", { name: "삭제" }), { key: "Escape" });
    expect(screen.queryByRole("group")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "사건의 지평선 삭제" })).toHaveFocus();

    // Another key does not close it; a failed delete leaves focus on the button that was pressed.
    askToDelete("사건의 지평선");
    fireEvent.keyDown(group().getByRole("button", { name: "삭제" }), { key: "a" });
    const confirmButton = group().getByRole("button", { name: "삭제" });
    confirmButton.focus();
    fireEvent.click(confirmButton);
    await screen.findByRole("alert");
    expect(confirmButton).toHaveFocus();
  });

  it("plays a track when its row is clicked, but not through the edit/delete buttons", () => {
    const onPlay = vi.fn();
    render(<TrackList jobId={3} onChange={vi.fn()} tracks={SONGS} durationSeconds={15158} onPlay={onPlay} />);

    fireEvent.click(screen.getByRole("button", { name: "사건의 지평선 재생" }));
    expect(onPlay).toHaveBeenCalledWith(SONGS[0]);

    onPlay.mockClear();
    askToDelete("사건의 지평선");
    const group = within(confirmGroup("사건의 지평선"));
    fireEvent.click(group.getByRole("button", { name: "취소" }));
    expect(onPlay).not.toHaveBeenCalled();

    onPlay.mockClear();
    fireEvent.click(screen.getByRole("button", { name: "사건의 지평선 수정" }));
    expect(onPlay).not.toHaveBeenCalled();
  });

  it("plays a track row with the keyboard", () => {
    const onPlay = vi.fn();
    render(<TrackList jobId={3} onChange={vi.fn()} tracks={SONGS} durationSeconds={15158} onPlay={onPlay} />);
    const row = screen.getByRole("button", { name: "사건의 지평선 재생" });

    fireEvent.keyDown(row, { key: "Enter" });
    expect(onPlay).toHaveBeenCalledWith(SONGS[0]);

    onPlay.mockClear();
    fireEvent.keyDown(row, { key: " " });
    expect(onPlay).toHaveBeenCalledWith(SONGS[0]);

    onPlay.mockClear();
    fireEvent.keyDown(row, { key: "a" });
    expect(onPlay).not.toHaveBeenCalled();
  });

  it("does nothing when there is no player", () => {
    render(<TrackList jobId={3} onChange={vi.fn()} tracks={SONGS} durationSeconds={15158} />);
    expect(screen.queryByRole("button", { name: "사건의 지평선 재생" })).not.toBeInTheDocument();
  });

  it("marks the now-playing track", () => {
    render(
      <TrackList
        jobId={3}
        onChange={vi.fn()}
        tracks={SONGS}
        durationSeconds={15158}
        onPlay={vi.fn()}
        nowPlayingTrackId={SONGS[0].id}
        playbackStatus="playing"
      />,
    );
    expect(screen.getAllByText("재생 중")).toHaveLength(1);
    expect(screen.getByRole("button", { name: "사건의 지평선 일시정지" })).toHaveTextContent("재생 중");
    expect(screen.getByRole("button", { name: "Hype Boy 재생" })).not.toHaveTextContent("재생 중");
  });

  it.each([
    ["playing", "playing", "일시정지", "재생 중"],
    ["buffering", "buffering", "일시정지", "재생 중"],
    ["paused", "paused", "이어서 재생", "일시정지됨"],
    ["ended", "idle", "재생", null],
    ["cued", "idle", "재생", null],
    ["unstarted", "idle", "재생", null],
    ["loading", "idle", "재생", null],
  ] as const)("names and badges the row for %s", (status, state, action, badge) => {
    render(
      <TrackList jobId={3} tracks={SONGS} durationSeconds={null} onChange={vi.fn()}
        onPlay={vi.fn()} nowPlayingTrackId={SONGS[0].id} playbackStatus={status} />,
    );
    const current = screen.getByRole("button", { name: `사건의 지평선 ${action}` });
    expect(current).toHaveClass("group");
    expect(current.firstElementChild).toHaveAttribute("data-state", state);
    if (badge) expect(within(current).getByText(badge)).toBeVisible();
    else expect(within(current).queryByText(/재생 중|일시정지됨/)).toBeNull();

    const other = screen.getByRole("button", { name: "Hype Boy 재생" });
    expect(other.firstElementChild).toHaveAttribute("data-state", "idle");
    expect(within(other).queryByText(/재생 중|일시정지됨/)).toBeNull();
  });

  it("toggles with Enter and Space like a click", () => {
    const onPlay = vi.fn();
    const props = { jobId: 3, tracks: SONGS, durationSeconds: null, onChange: vi.fn(), onPlay, nowPlayingTrackId: SONGS[0].id };
    const { rerender } = render(<TrackList {...props} playbackStatus="playing" />);
    const pause = screen.getByRole("button", { name: "사건의 지평선 일시정지" });
    expect(fireEvent.keyDown(pause, { key: "Enter" })).toBe(false);
    rerender(<TrackList {...props} playbackStatus="paused" />);
    const resume = screen.getByRole("button", { name: "사건의 지평선 이어서 재생" });
    expect(fireEvent.keyDown(resume, { key: " " })).toBe(false);
    fireEvent.click(resume);
    expect(onPlay.mock.calls).toEqual([[SONGS[0]], [SONGS[0]], [SONGS[0]]]);
  });
});

describe("chapter rows", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("renders and edits a chapter without an artist", async () => {
    const chapter = track({ kind: "chapter", title: "토크", artist: null, note: "쉬는 시간" });
    const changed = { ...chapter, title: "마무리", note: "끝" };
    const fetchMock = stubFetch(reply(changed));
    render(<Harness initial={[chapter]} />);
    expect(screen.getByText("🎙️ 토크")).toBeInTheDocument();
    edit("토크");
    expect(screen.queryByLabelText("아티스트")).not.toBeInTheDocument();
    expect(screen.getByLabelText("챕터 제목")).toHaveValue("토크");
    fill("챕터 제목", "마무리");
    fill("메모", "끝");
    save();
    await screen.findByText("🎙️ 마무리");
    expect(body(fetchMock)).toEqual({ title: "마무리", note: "끝" });
  });

  it("deletes a chapter", async () => {
    const fetchMock = stubFetch({ status: 204 });
    render(<Harness initial={[track({ kind: "chapter", title: "토크", artist: null })]} />);
    expect(screen.getByText("🎙️ 토크")).toBeInTheDocument();
    askToDelete("토크");
    fireEvent.click(within(confirmGroup("토크")).getByRole("button", { name: "삭제" }));
    await waitFor(() => expect(screen.queryByText("🎙️ 토크")).not.toBeInTheDocument());
    expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/jobs/3/tracks/1", { method: "DELETE", credentials: "include" });
  });
});

describe("track song suggestions", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("shows the closest suggestion in place of 곡명 미확인", () => {
    const tops = [
      { id: "a", title: "별빛", artist: "가수 A", score: 0.91, lowConfidence: false },
      { id: "b", title: "새벽", artist: "가수 B", score: 0.72, lowConfidence: true },
      { id: "c", title: "바다", artist: "가수 C" },
    ];
    render(<Harness initial={[
      ...tops.map((top, index) => track({ id: index + 1, title: null, artist: null, method: "segment", suggestions: [top] })),
      track({ id: 4, title: null, artist: null, method: "segment", suggestions: [] }),
    ]} />);

    const rows = screen.getAllByRole("listitem").map((row) => within(row));
    for (const [index, top] of tops.entries()) {
      expect(rows[index].getByText("추천")).toHaveClass("rounded-full", "border-secondary", "text-xs", "text-secondary");
      expect(rows[index].getAllByText(top.title)[0]).toBeVisible();
      expect(rows[index].queryByText("곡명 미확인")).not.toBeInTheDocument();
    }
    const confident = rows[0].getByText(/^가수 A/, { selector: "p" });
    expect(confident).toBeVisible();
    expect(confident).toHaveTextContent(/^가수 A$/);
    expect(confident).toHaveClass("text-sm");
    expect(confident.parentElement).not.toHaveClass("opacity-60");
    const confidentScore = confident.nextElementSibling;
    expect(confidentScore).toHaveTextContent(/^점수 0\.91$/);
    expect(confidentScore).toHaveClass("text-xs");
    expect(confidentScore?.querySelector("span")).toHaveClass("whitespace-nowrap");
    const lowConfidence = rows[1].getByText(/^가수 B/, { selector: "p" });
    expect(lowConfidence).toBeVisible();
    expect(lowConfidence).toHaveTextContent(/^가수 B$/);
    expect(lowConfidence).toHaveClass("text-sm");
    expect(lowConfidence.parentElement).toHaveClass("opacity-60");
    const lowScore = lowConfidence.nextElementSibling;
    expect(lowScore).toHaveTextContent("점수 0.72 · 확신 낮음");
    expect(lowScore).toHaveClass("text-xs");
    expect(lowScore?.querySelectorAll("span")).toHaveLength(2);
    for (const span of lowScore?.querySelectorAll("span") ?? []) {
      expect(span).toHaveClass("whitespace-nowrap");
    }
    expect(rows[2].getAllByText("가수 C")[0]).toBeVisible();
    expect(rows[2].queryByText(/점수/)).not.toBeInTheDocument();
    expect(rows[2].queryByText(/점수/, { selector: "span" })).not.toBeInTheDocument();
    expect(rows[3].getByText("곡명 미확인")).toBeVisible();
    expect(rows[3].queryByText("추천")).not.toBeInTheDocument();
  });

  it("shows suggestion score and low confidence", () => {
    const suggestions = [
      { id: "first", title: "첫 곡", artist: "가수 A", score: 0.7234 },
      { id: "second", title: "낮은 곡", artist: "가수 B", score: 0.41, lowConfidence: true },
      { id: "third", title: "이전 곡", artist: "가수 C" },
      { id: "fourth", title: "NULL 곡", artist: "가수 D", score: null },
      { id: "fifth", title: "영점 곡", artist: "가수 E", score: 0, lowConfidence: false },
    ];
    render(<Harness initial={[track({ title: null, artist: null, method: "segment", suggestions })]} />);
    fireEvent.click(screen.getByText("추천 곡 5개"));
    const picker = within(screen.getByRole("group", { name: "추천 곡 선택" }));
    expect(picker.getByText("점수 0.72")).toBeVisible();
    expect(picker.getByText("점수 0.41 · 확신 낮음")).toBeVisible();
    expect(picker.getByText("점수 0.00")).toBeVisible();
    expect(picker.getByText("점수 0.72")).toHaveClass("block", "text-xs", "text-on-surface-variant");
    expect(picker.getByText("낮은 곡").parentElement).toHaveClass("opacity-60");
    expect(picker.getByText("첫 곡").parentElement).not.toHaveClass("opacity-60");
    for (const title of ["이전 곡", "NULL 곡"]) {
      expect(picker.getByText(title).parentElement).not.toHaveTextContent("점수");
    }
    const choices = picker.getAllByRole("radio");
    expect(choices).toHaveLength(5);
    for (const [index, choice] of choices.entries()) {
      expect(choice).toHaveAttribute("name", "suggestion");
      expect(choice.closest("label")).toHaveTextContent(suggestions[index].title);
    }
    expect(screen.getByRole("group", { name: "추천 곡 선택" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "선택한 곡 확정" })).toBeDisabled();
  });

  it("keeps the selected song on failure and replaces the row after confirmation", async () => {
    const first = { id: "first", title: "별빛", artist: "가수 A" };
    const second = { id: "second", title: "푸른 밤", artist: "가수 B" };
    const saved = track({ title: second.title, artist: second.artist, method: "segment" });
    let finish: (value: ReturnType<typeof reply>) => void = vi.fn();
    const pending = new Promise<ReturnType<typeof reply>>((resolve) => { finish = resolve; });
    const fetchMock = vi.fn().mockReturnValueOnce(pending).mockResolvedValueOnce(reply(saved));
    vi.stubGlobal("fetch", fetchMock);
    render(<Harness initial={[
      track({ title: null, artist: null, method: "segment", suggestions: [first, second] }),
      track({ id: 2, title: null, artist: null, method: "segment", suggestions: [] }),
    ]} />);

    const [candidate, empty] = screen.getAllByRole("listitem").map((item) => within(item));
    expect(empty.queryByText("추천 곡 0개")).not.toBeInTheDocument();
    fireEvent.click(candidate.getByText("추천 곡 2개"));
    const confirm = candidate.getByRole("button", { name: "선택한 곡 확정" });
    expect(confirm).toBeDisabled();
    const choice = candidate.getByRole("radio", { name: /푸른 밤.*가수 B/ });
    fireEvent.click(choice);
    expect(confirm).toBeEnabled();
    fireEvent.click(confirm);
    expect(confirm).toBeDisabled();
    expect(choice).toBeDisabled();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8000/jobs/3/tracks/1/confirm-suggestion",
      expect.objectContaining({ method: "POST", body: JSON.stringify({ suggestionId: second.id }) }),
    );

    finish(reply({ detail: "gone" }, 409));
    expect(await candidate.findByRole("alert")).toHaveTextContent("추천 곡을 확정하지 못했어요");
    expect(choice).toBeChecked();
    fireEvent.click(confirm);
    await waitFor(() => expect(candidate.queryByText("추천 곡 2개")).not.toBeInTheDocument());
    expect(candidate.getByText("푸른 밤")).toBeVisible();
    expect(candidate.getByText("가수 B")).toBeVisible();
  });
});

it("contains scrolling at both ends of the track list", () => {
  render(<Harness initial={[track()]} />);
  expect(screen.getByRole("list")).toHaveClass("overflow-y-auto", "overscroll-y-contain", "max-h-[65dvh]");
});
