import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const push = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("./recent-lives", () => ({ RecentLives: ({ onPick }: { onPick: (url: string) => void }) => <button type="button" onClick={() => onPick("https://youtu.be/picked")}>최근 라이브 흉내</button> }));

import { SubmitPanel } from "./submit-panel";
import { BUTTON_OUTLINE, BUTTON_OUTLINE_SM, BUTTON_PRIMARY_LG, INPUT, LINK } from "./ui";

const YOUTUBE_URL = "https://www.youtube.com/watch?v=abc";
const ACCEPTED = { ok: true, status: 202, json: async () => ({ jobId: 12, status: "queued" }) };

describe("SubmitPanel", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    push.mockClear();
  });

  it("analyses a picked recent live right away", async () => {
    const fetchMock = vi.fn().mockResolvedValue(ACCEPTED);
    vi.stubGlobal("fetch", fetchMock);
    render(<SubmitPanel />);
    const input = screen.getByLabelText("YouTube 다시보기 링크");
    fireEvent.change(input, { target: { value: YOUTUBE_URL } });

    const recent = screen.getByRole("button", { name: "최근 라이브 흉내" });
    expect(recent.nextElementSibling).toContainElement(screen.getByText("다른 플랫폼"));
    fireEvent.click(recent);

    expect(input).toHaveValue("https://youtu.be/picked");
    expect(fetchMock).toHaveBeenCalledExactlyOnceWith("http://localhost:8000/jobs/youtube", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: "https://youtu.be/picked" }),
    });
    await waitFor(() => expect(push).toHaveBeenCalledWith("/jobs/12"));
  });

  it("shows the coming-soon platforms and the singing detection note", () => {
    render(<SubmitPanel />);

    expect(screen.getByText("다른 플랫폼")).toBeVisible();
    const chip = screen.getByText("치지직·트위치 지원 예정");
    expect(chip).toBeVisible();
    expect(chip.tagName).toBe("SPAN");
    expect(chip).toHaveAttribute("aria-disabled", "true");
    expect(chip).not.toHaveAttribute("tabindex");
    expect(chip.querySelector('svg[aria-hidden="true"]')).toHaveClass("size-3.5", "shrink-0");

    for (const tab of ["YouTube 링크", "파일 업로드"]) {
      fireEvent.click(screen.getByRole("tab", { name: tab }));
      const note = screen.getByText("가창 구간 자동 감지 · 기본 적용");
      expect(note).toBeVisible();
      expect(screen.getByText("토크·BGM 구간을 나눠 노래 구간만 트랙 후보로 만들어요")).toBeVisible();
      const box = note.parentElement?.parentElement;
      expect(box?.querySelector('svg[aria-hidden="true"]')).toHaveClass("mt-0.5", "size-5", "shrink-0", "text-secondary");
      expect(box?.nextElementSibling).toBe(screen.getByRole("button", { name: "분석 시작" }));
    }
    expect(screen.queryByText("치지직·트위치 지원 예정")).not.toBeInTheDocument();
    expect(screen.queryByText("최대 500MB · 영상 또는 오디오 파일")).not.toBeInTheDocument();
  });

  it("puts icons on the tabs and buttons without changing their names", () => {
    render(<SubmitPanel />);

    for (const name of ["YouTube 링크", "파일 업로드"]) {
      const tab = screen.getByRole("tab", { name });
      expect(tab.querySelector('svg[aria-hidden="true"]')).toHaveClass("size-4", "shrink-0");
      expect(tab).toHaveClass("inline-flex", "items-center", "justify-center", "gap-2");
    }
    expect(screen.getByRole("button", { name: "붙여넣기" }).querySelector('svg[aria-hidden="true"]')).toHaveClass("size-4", "shrink-0");
    for (const name of ["YouTube 링크", "파일 업로드"]) {
      fireEvent.click(screen.getByRole("tab", { name }));
      expect(screen.getByRole("button", { name: "분석 시작" }).querySelector('svg[aria-hidden="true"]')).toHaveClass("size-5", "shrink-0");
    }
  });

  it("labels the link field and pastes the clipboard into it", async () => {
    const readText = vi.fn().mockResolvedValue("https://youtu.be/x");
    vi.stubGlobal("navigator", { ...navigator, clipboard: { readText } });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 500 }));
    render(<SubmitPanel />);

    const input = screen.getByLabelText("YouTube 다시보기 링크");
    expect(screen.getByRole("textbox", { name: /YouTube/ })).toBe(input);
    expect(input).toHaveClass(...INPUT.split(" "), "min-w-0", "flex-1");
    fireEvent.change(input, { target: { value: YOUTUBE_URL } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));
    await screen.findByRole("alert");

    const paste = screen.getByRole("button", { name: "붙여넣기" });
    expect(paste).toHaveAttribute("type", "button");
    expect(paste).toHaveClass(...BUTTON_OUTLINE.split(" "), "shrink-0");
    fireEvent.click(paste);

    await waitFor(() => expect(input).toHaveValue("https://youtu.be/x"));
    expect(readText).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "분석 시작" })).toBeEnabled();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("explains when the clipboard cannot be read", async () => {
    for (const clipboard of [
      { readText: vi.fn().mockRejectedValue(new DOMException("Permission denied", "NotAllowedError")) },
      undefined,
      {},
    ]) {
      vi.stubGlobal("navigator", { ...navigator, clipboard });
      const { unmount } = render(<SubmitPanel />);
      const input = screen.getByRole("textbox", { name: /YouTube/ });
      fireEvent.change(input, { target: { value: YOUTUBE_URL } });

      fireEvent.click(screen.getByRole("button", { name: "붙여넣기" }));

      expect(await screen.findByRole("alert")).toHaveTextContent("클립보드를 읽을 수 없어요. 직접 붙여넣어 주세요");
      expect(input).toHaveValue(YOUTUBE_URL);
      expect(screen.queryByRole("link", { name: "로그인하기" })).not.toBeInTheDocument();
      unmount();
    }
  });

  it("shows the file limits and a full-width start button", () => {
    render(<SubmitPanel />);

    expect(screen.getByRole("button", { name: "분석 시작" })).toHaveClass(...BUTTON_PRIMARY_LG.split(" "));
    fireEvent.click(screen.getByRole("tab", { name: "파일 업로드" }));

    const dropArea = screen.getByRole("group", { name: "파일을 여기에 끌어다 놓으세요" });
    expect(within(dropArea).getByText("영상·오디오 파일 · 500MB 이하")).toBeVisible();
    expect(screen.getByRole("button", { name: "분석 시작" })).toHaveClass(
      ...BUTTON_PRIMARY_LG.split(" "), "w-full", "h-12",
    );
  });

  it("switches between link and file inputs", () => {
    render(<SubmitPanel />);

    expect(screen.getByRole("tab", { name: "YouTube 링크" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByLabelText("YouTube 다시보기 링크")).toBeInTheDocument();
    expect(screen.queryByLabelText("파일을 여기에 끌어다 놓으세요")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "파일 업로드" }));

    expect(screen.getByRole("tab", { name: "파일 업로드" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByLabelText("파일을 여기에 끌어다 놓으세요")).toBeInTheDocument();
    expect(screen.queryByLabelText("YouTube 다시보기 링크")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "YouTube 링크" }));

    expect(screen.getByLabelText("YouTube 다시보기 링크")).toBeInTheDocument();
    expect(screen.queryByLabelText("파일을 여기에 끌어다 놓으세요")).not.toBeInTheDocument();
  });

  it("fills the selected tab with the accent and gives every control a focus outline", async () => {
    const fetchMock = vi.fn().mockResolvedValueOnce({ ok: false, status: 401 }).mockResolvedValueOnce({ ok: false, status: 422 });
    vi.stubGlobal("fetch", fetchMock);
    render(<SubmitPanel />);

    expect(screen.getByRole("tablist").parentElement).toHaveClass("rounded-xl", "border-outline-variant", "bg-surface-container-lowest");
    for (const name of ["YouTube 링크", "파일 업로드"]) {
      expect(screen.getByRole("tab", { name })).toHaveClass(
        "aria-selected:bg-primary-container",
        "aria-selected:text-on-primary-container",
        "focus-visible:outline-secondary",
      );
    }
    expect(screen.getByLabelText("YouTube 다시보기 링크")).toHaveClass(...INPUT.split(" "));
    expect(screen.getByRole("button", { name: "분석 시작" })).toHaveClass(...BUTTON_PRIMARY_LG.split(" "));

    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: YOUTUBE_URL } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));
    expect(await screen.findByRole("link", { name: "로그인하기" })).toHaveClass(...LINK.split(" "));
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));
    expect(await screen.findByRole("button", { name: "파일 업로드로 계속" })).toHaveClass(...BUTTON_OUTLINE_SM.split(" "));
    expect(screen.getByRole("alert")).toHaveClass("text-error");

    fireEvent.click(screen.getByRole("button", { name: "파일 업로드로 계속" }));
    expect(screen.getByRole("group")).toHaveClass("border-dashed", "border-outline", "bg-surface-container-low");
    expect(screen.getByLabelText("파일 선택").closest("label")).toHaveClass(
      ...BUTTON_OUTLINE_SM.split(" "),
      "has-[:focus-visible]:outline-2",
      "has-[:focus-visible]:outline-secondary",
    );
  });

  it("submits a YouTube link", async () => {
    const fetchMock = vi.fn().mockResolvedValue(ACCEPTED);
    vi.stubGlobal("fetch", fetchMock);
    render(<SubmitPanel />);

    fireEvent.click(screen.getByRole("tab", { name: "파일 업로드" }));
    const file = new File(["audio"], "clip.wav", { type: "audio/wav" });
    fireEvent.change(screen.getByLabelText("파일 선택"), { target: { files: [file] } });
    fireEvent.click(screen.getByRole("tab", { name: "YouTube 링크" }));
    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: YOUTUBE_URL } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));

    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/jobs/youtube", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: YOUTUBE_URL }),
        credentials: "include",
      }),
    );
  });

  it("disables submit for an empty link", () => {
    render(<SubmitPanel />);
    const submit = screen.getByRole("button", { name: "분석 시작" });

    expect(submit).toBeDisabled();
    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: "   " } });
    expect(submit).toBeDisabled();
    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: YOUTUBE_URL } });
    expect(submit).toBeEnabled();
  });

  it("shows a busy button while the request is pending", async () => {
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(new Promise(() => {}))); // never resolves
    render(<SubmitPanel />);

    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: YOUTUBE_URL } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));

    expect(await screen.findByRole("button", { name: "제출 중…" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "붙여넣기" })).toBeDisabled();
    expect(screen.getByRole("tab", { name: "파일 업로드" })).toBeDisabled();
  });

  it("navigates to the job page after submitting", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(ACCEPTED));
    render(<SubmitPanel />);

    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: YOUTUBE_URL } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));

    await waitFor(() => expect(push).toHaveBeenCalledWith("/jobs/12"));
  });

  it("does not navigate when the 202 body has the wrong shape", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ...ACCEPTED, json: async () => ({ status: "queued" }) });
    vi.stubGlobal("fetch", fetchMock);
    render(<SubmitPanel />);

    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: YOUTUBE_URL } });
    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));
    });

    expect(fetchMock).toHaveBeenCalled();
    expect(push).not.toHaveBeenCalled();
  });

  it("reports other statuses and clears the error when the link is edited", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 500 }));
    render(<SubmitPanel />);

    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: YOUTUBE_URL } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("요청을 처리하지 못했어요 (상태 코드 500)");
    expect(screen.getByRole("button", { name: "분석 시작" })).toBeEnabled();
    expect(push).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: `${YOUTUBE_URL}1` } });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("clears the error when the tab changes", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 500 }));
    render(<SubmitPanel />);
    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: YOUTUBE_URL } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));
    await screen.findByRole("alert");

    fireEvent.click(screen.getByRole("tab", { name: "파일 업로드" }));

    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("reports a 202 whose body has the wrong shape", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ...ACCEPTED, json: async () => ({ status: "queued" }) }));
    render(<SubmitPanel />);

    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: YOUTUBE_URL } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("요청을 처리하지 못했어요 (상태 코드 202)");
  });

  it("explains 413 and 422 responses", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce({ ok: false, status: 413 })
        .mockResolvedValueOnce({ ok: false, status: 422 }),
    );
    render(<SubmitPanel />);
    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: YOUTUBE_URL } });

    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("500MB를 넘는 영상은 아직 처리할 수 없어요");

    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));
    await waitFor(() =>
      expect(screen.getByRole("alert")).toHaveTextContent("영상 정보를 읽을 수 없어요. 링크를 확인해 주세요"),
    );
  });

  it("explains the verify-email gate", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: false, status: 403 });
    vi.stubGlobal("fetch", fetchMock);
    render(<SubmitPanel />);
    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: YOUTUBE_URL } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("이메일 인증을 마친 뒤 분석할 수 있어요");
    expect(screen.queryByRole("link", { name: "로그인하기" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "분석 시작" })).toBeEnabled();
    expect(push).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("tab", { name: "파일 업로드" }));
    fireEvent.change(screen.getByLabelText(/파일 선택/), {
      target: { files: [new File(["audio"], "clip.wav", { type: "audio/wav" })] },
    });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("이메일 인증을 마친 뒤 분석할 수 있어요");
    expect(screen.queryByRole("link", { name: "로그인하기" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "분석 시작" })).toBeEnabled();
    expect(push).not.toHaveBeenCalled();
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
      "http://localhost:8000/jobs/youtube", "http://localhost:8000/jobs/video",
    ]);
  });

  it("prompts sign-in on 401", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 401 }));
    render(<SubmitPanel />);

    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: YOUTUBE_URL } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("로그인이 필요해요");
    expect(screen.getByRole("link", { name: "로그인하기" })).toHaveAttribute("href", "/login");
  });

  it("recovers from a network error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    render(<SubmitPanel />);

    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: YOUTUBE_URL } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("서버에 연결할 수 없어요");
    expect(screen.getByRole("button", { name: "분석 시작" })).toBeEnabled();
  });

  it("uploads the chosen file", async () => {
    const fetchMock = vi.fn().mockResolvedValue(ACCEPTED);
    vi.stubGlobal("fetch", fetchMock);
    const file = new File(["audio"], "clip.wav", { type: "audio/wav" });
    render(<SubmitPanel />);

    fireEvent.click(screen.getByRole("tab", { name: "파일 업로드" }));
    fireEvent.change(screen.getByLabelText("파일 선택"), { target: { files: [file] } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://localhost:8000/jobs/video");
    expect(init).toMatchObject({ method: "POST", credentials: "include" });
    expect(init.body).toBeInstanceOf(FormData);
    expect(init.body.get("file")).toBe(file);
    expect(init.body.has("youtubeUrl")).toBe(false);
    await waitFor(() => expect(push).toHaveBeenCalledWith("/jobs/12"));
  });

  it("offers file-only submission after a failed YouTube link", async () => {
    const fetchMock = vi.fn().mockResolvedValueOnce({ ok: false, status: 422 }).mockResolvedValueOnce(ACCEPTED);
    vi.stubGlobal("fetch", fetchMock);
    render(<SubmitPanel />);

    fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: YOUTUBE_URL } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));
    fireEvent.click(await screen.findByRole("button", { name: "파일 업로드로 계속" }));

    expect(screen.queryByRole("textbox", { name: /YouTube/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "분석 시작" })).toBeDisabled();

    const file = new File(["audio"], "clip.wav", { type: "audio/wav" });
    fireEvent.change(screen.getByLabelText("파일 선택"), { target: { files: [file] } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/jobs/12"));

    const [url, init] = fetchMock.mock.calls[1];
    expect(url).toBe("http://localhost:8000/jobs/video");
    expect(init.body.get("file")).toBe(file);
    expect(Array.from(init.body.keys())).toEqual(["file"]);
  });

  it("disables submit without a file", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    render(<SubmitPanel />);

    fireEvent.click(screen.getByRole("tab", { name: "파일 업로드" }));
    expect(screen.getByRole("button", { name: "분석 시작" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("파일 선택"), { target: { files: [] } }); // dialog closed without a file
    expect(screen.getByRole("button", { name: "분석 시작" })).toBeDisabled();

    fireEvent.submit(screen.getByRole("tabpanel")); // e.g. Enter in a form field
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("selects a dropped file and shows its name and size", () => {
    const file = new File([new Uint8Array(2.5 * 1024 * 1024)], "show.mp4", { type: "video/mp4" });
    render(<SubmitPanel />);
    fireEvent.click(screen.getByRole("tab", { name: "파일 업로드" }));

    const dropArea = screen.getByLabelText("파일을 여기에 끌어다 놓으세요");
    expect(fireEvent.dragOver(dropArea)).toBe(false); // default prevented: the browser allows dropping here
    fireEvent.drop(dropArea, { dataTransfer: { files: [file] } });

    expect(screen.getByText("show.mp4 · 2.5MB")).toBeInTheDocument();
    expect(screen.queryByText("최대 500MB · 영상 또는 오디오 파일")).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "분석 시작" })).toBeEnabled();
  });

  it("ignores a drop without files", () => {
    const file = new File(["audio"], "clip.wav", { type: "audio/wav" });
    render(<SubmitPanel />);
    fireEvent.click(screen.getByRole("tab", { name: "파일 업로드" }));
    const dropArea = screen.getByLabelText("파일을 여기에 끌어다 놓으세요");
    fireEvent.drop(dropArea, { dataTransfer: { files: [file] } });

    fireEvent.drop(dropArea, { dataTransfer: { files: [] } }); // e.g. dragged-in text
    fireEvent.change(screen.getByLabelText("파일 선택"), { target: { files: null } });

    expect(screen.getByText("clip.wav · 0.0MB")).toBeInTheDocument();
  });

  it("rejects dropping multiple files", () => {
    const first = new File(["a"], "a.wav", { type: "audio/wav" });
    const second = new File(["b"], "b.wav", { type: "audio/wav" });
    render(<SubmitPanel />);
    fireEvent.click(screen.getByRole("tab", { name: "파일 업로드" }));

    fireEvent.drop(screen.getByLabelText("파일을 여기에 끌어다 놓으세요"), {
      dataTransfer: { files: [first, second] },
    });

    expect(screen.getByRole("alert")).toHaveTextContent("파일은 한 번에 하나만 올릴 수 있어요");
    expect(screen.queryByText(/a\.wav|b\.wav/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "분석 시작" })).toBeDisabled();
  });

  it("rejects files over 500MB without uploading", () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const withSize = (size: number) =>
      Object.defineProperty(new File(["x"], "big.mp4", { type: "video/mp4" }), "size", { value: size });
    const limit = 500 * 1024 * 1024;
    render(<SubmitPanel />);
    fireEvent.click(screen.getByRole("tab", { name: "파일 업로드" }));

    fireEvent.change(screen.getByLabelText("파일 선택"), { target: { files: [withSize(limit + 1)] } });

    expect(screen.getByRole("alert")).toHaveTextContent("500MB 이하 파일만 올릴 수 있어요");
    expect(screen.queryByText(/big\.mp4/)).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "분석 시작" })).toBeDisabled();
    expect(fetchMock).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("파일 선택"), { target: { files: [withSize(limit)] } });

    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByText("big.mp4 · 500.0MB")).toBeInTheDocument();
  });
});

it.each([
  { code: "audio_unavailable", title: "지난 공연" },
  "could not read the YouTube video",
  "YouTube video lookup timed out",
])("offers optional playback linking for %j", async (detail) => {
  const fetchMock = vi.fn()
    .mockResolvedValueOnce({ ok: false, status: 422, json: async () => ({ detail }) })
    .mockResolvedValueOnce(ACCEPTED);
  vi.stubGlobal("fetch", fetchMock);
  render(<SubmitPanel />);
  const url = "https://youtu.be/aqz-KE-bpKQ";
  fireEvent.change(screen.getByLabelText("YouTube 다시보기 링크"), { target: { value: url } });
  fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));
  if (typeof detail === "object") expect(await screen.findByRole("alert")).toHaveTextContent(detail.title);
  fireEvent.click(await screen.findByRole("button", { name: "파일 업로드로 계속" }));
  const link = screen.getByRole("checkbox", { name: /다시보기 연결/ });
  expect(link).not.toBeChecked();
  fireEvent.click(link);
  fireEvent.change(screen.getByLabelText("파일 선택"), { target: { files: [new File(["audio"], "show.wav")] } });
  fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));
  expect(fetchMock.mock.calls[1][1].body.get("youtubeUrl")).toBe(url);
  await waitFor(() => expect(push).toHaveBeenCalledWith("/jobs/12"));
  vi.unstubAllGlobals();
  push.mockClear();
});
