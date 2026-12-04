import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { Track } from "@/lib/tracks";
import { ADD_TRACK_START_ID, TrackForm } from "./track-form";
import { BUTTON_OUTLINE_SM, BUTTON_PRIMARY, CARD, INPUT } from "./ui";

const SAVED: Track = {
  id: 7,
  startTime: 872,
  endTime: null,
  title: "사건의 지평선",
  artist: null,
  note: null,
  confidence: null,
  kind: "song", method: "manual",
};

function reply(body: unknown, status = 200) {
  return { ok: status >= 200 && status < 300, status, json: async () => body };
}

function stubFetch(response: unknown = reply(SAVED, 201)) {
  const fetchMock = vi.fn().mockResolvedValue(response);
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function fill(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

const submit = () => fireEvent.click(screen.getByRole("button", { name: "추가" }));

// What the form sent: the parsed JSON body of the first request.
const sent = (fetchMock: ReturnType<typeof stubFetch>) => JSON.parse(fetchMock.mock.calls[0][1].body);

describe("TrackForm", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("gives the start input a fixed id", () => {
    render(<TrackForm jobId={3} onAdded={vi.fn()} />);

    const start = screen.getByLabelText("시작 시각");
    expect(start).toHaveAttribute("id", "add-track-start");
    expect(ADD_TRACK_START_ID).toBe("add-track-start");
    expect(start).toHaveAttribute("id", ADD_TRACK_START_ID);

    fireEvent.click(screen.getByRole("button", { name: "챕터 추가" }));
    expect(screen.getByLabelText("시작 시각")).toBe(start);
    expect(screen.getByLabelText("시작 시각")).toHaveAttribute("id", ADD_TRACK_START_ID);
  });

  it("gives the add form inputs and buttons the shared classes and a focus outline", () => {
    render(<TrackForm jobId={3} onAdded={vi.fn()} />);

    for (const name of ["트랙 추가", "챕터 추가"]) {
      expect(screen.getByRole("button", { name })).toHaveClass(
        ...BUTTON_OUTLINE_SM.split(" "),
        "aria-pressed:bg-primary-container",
        "aria-pressed:text-on-primary-container",
      );
    }
    expect(screen.getByRole("form", { name: "트랙 추가" })).toHaveClass(...CARD.split(" "), "p-4");
    for (const label of ["시작 시각", "끝 시각", "곡명", "아티스트"]) {
      expect(screen.getByLabelText(label)).toHaveClass(...INPUT.split(" "));
    }
    expect(screen.getByText("곡명").closest("label")).toHaveClass("text-sm", "font-medium", "text-on-surface");
    expect(screen.getByRole("button", { name: "추가" })).toHaveClass(...BUTTON_PRIMARY.split(" "));
  });

  it("adds a track", async () => {
    const fetchMock = stubFetch();
    const onAdded = vi.fn();
    render(<TrackForm jobId={3} onAdded={onAdded} />);

    expect(screen.getByLabelText("시작 시각")).toHaveAttribute("placeholder", "00:14:32");
    fill("시작 시각", "14:32");
    fill("곡명", "  사건의 지평선 ");
    submit();

    await waitFor(() => expect(onAdded).toHaveBeenCalledWith(SAVED));
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0][0]).toBe("http://localhost:8000/jobs/3/tracks");
    expect(sent(fetchMock)).toEqual({ startTime: 872, title: "사건의 지평선" }); // no endTime or artist keys
    for (const label of ["시작 시각", "끝 시각", "곡명", "아티스트"]) expect(screen.getByLabelText(label)).toHaveValue("");
    expect(screen.getByLabelText("시작 시각")).toHaveFocus();
  });

  it("sends the optional fields when filled", async () => {
    const fetchMock = stubFetch();
    render(<TrackForm jobId={3} onAdded={vi.fn()} />);

    fill("시작 시각", "0:14:32");
    fill("끝 시각", "18:14");
    fill("곡명", "사건의 지평선");
    fill("아티스트", " 윤하 ");
    submit();

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(sent(fetchMock)).toEqual({ startTime: 872, endTime: 1094, title: "사건의 지평선", artist: "윤하" });
  });

  it("keeps the input and adds nothing when it cannot post", async () => {
    const onAdded = vi.fn();
    const fetchMock = stubFetch(reply({ detail: "boom" }, 500));
    render(<TrackForm jobId={3} onAdded={onAdded} />);

    // A failed request leaves what was typed.
    fill("시작 시각", "14:32");
    fill("곡명", "사건의 지평선");
    submit();
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(onAdded).not.toHaveBeenCalled();
    expect(screen.getByLabelText("곡명")).toHaveValue("사건의 지평선");

    // Times that are not times never leave the page.
    fill("시작 시각", "1:60");
    submit();
    fill("시작 시각", "14:32");
    fill("끝 시각", "abc");
    submit();
    await Promise.resolve();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("rejects malformed timestamps", async () => {
    const fetchMock = stubFetch();
    const onAdded = vi.fn();
    const message = "시각은 00:14:32 또는 14:32 형식으로 입력해 주세요";
    render(<TrackForm jobId={3} onAdded={onAdded} />);

    fill("곡명", "사건의 지평선");
    fill("시작 시각", "1:60");
    submit();
    expect(await screen.findByRole("alert")).toHaveTextContent(message);

    fill("시작 시각", "14:32");
    fill("끝 시각", "abc");
    submit();
    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(fetchMock).not.toHaveBeenCalled();

    // Fixing the input and trying again clears the message.
    fill("끝 시각", "");
    submit();
    await waitFor(() => expect(onAdded).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("shows server errors", async () => {
    const answer = (response: unknown) => {
      stubFetch(response);
      submit();
    };
    render(<TrackForm jobId={3} onAdded={vi.fn()} />);
    fill("시작 시각", "14:32");
    fill("곡명", "사건의 지평선");

    answer(reply({ detail: "endTime must be greater than startTime" }, 422));
    expect(await screen.findByRole("alert")).toHaveTextContent("끝 시각은 시작 시각보다 늦어야 해요");
    expect(screen.queryByText(/endTime/)).not.toBeInTheDocument(); // the server's English never reaches the screen

    answer(reply({ detail: [{ loc: ["body", "title"], msg: "too long" }] }, 422));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("입력값을 확인해 주세요"));

    answer(reply({ detail: "boom" }, 500));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("트랙을 저장하지 못했어요"));
    expect(screen.getByLabelText("곡명")).toHaveValue("사건의 지평선");
  });

  it("disables the button while saving", async () => {
    let finish: (value: unknown) => void = () => {};
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(new Promise((resolve) => (finish = resolve))));
    render(<TrackForm jobId={3} onAdded={vi.fn()} />);
    fill("시작 시각", "14:32");
    fill("곡명", "사건의 지평선");

    submit();
    expect(screen.getByRole("button", { name: "추가" })).toBeDisabled();

    finish(reply({ detail: "boom" }, 500));
    await waitFor(() => expect(screen.getByRole("button", { name: "추가" })).toBeEnabled());
  });
});

describe("chapter creation", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("adds a chapter without an artist", async () => {
    const chapter: Track = { ...SAVED, kind: "chapter", title: "오프닝" };
    const fetchMock = stubFetch(reply(chapter, 201));
    const onAdded = vi.fn();
    render(<TrackForm jobId={3} onAdded={onAdded} />);
    fill("아티스트", "지워질 아티스트");
    fireEvent.click(screen.getByRole("button", { name: "챕터 추가" }));
    expect(screen.getByRole("form", { name: "챕터 추가" })).toBeInTheDocument();
    expect(screen.queryByLabelText("아티스트")).not.toBeInTheDocument();
    fill("시작 시각", "0:00");
    fill("챕터 제목", " 오프닝 ");
    submit();
    await waitFor(() => expect(onAdded).toHaveBeenCalledWith(chapter));
    expect(sent(fetchMock)).toEqual({ startTime: 0, title: "오프닝", kind: "chapter" });
    expect(screen.getByLabelText("챕터 제목")).toHaveValue("");
    expect(screen.getByLabelText("시작 시각")).toHaveFocus();
    fireEvent.click(screen.getByRole("button", { name: "트랙 추가" }));
    expect(screen.getByLabelText("아티스트")).toHaveValue("");
    expect(screen.getByLabelText("곡명")).toBeInTheDocument();
  });

  it("keeps chapter input on failure and disables mode changes while saving", async () => {
    let finish: (value: unknown) => void = () => {};
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(new Promise((resolve) => (finish = resolve))));
    render(<TrackForm jobId={3} onAdded={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "챕터 추가" }));
    fill("시작 시각", "0:00");
    fill("챕터 제목", "토크");
    submit();
    expect(screen.getByRole("button", { name: "챕터 추가" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "트랙 추가" })).toBeDisabled();
    finish(reply({ detail: "chapter artist must be null" }, 422));
    expect(await screen.findByRole("alert")).toHaveTextContent("입력값을 확인해 주세요");
    expect(screen.getByLabelText("챕터 제목")).toHaveValue("토크");
    fireEvent.click(screen.getByRole("button", { name: "트랙 추가" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByLabelText("시작 시각")).toHaveValue("");
  });
});
