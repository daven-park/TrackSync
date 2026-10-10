import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const push = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

import { SubmitPanel } from "./submit-panel";

const YOUTUBE_URL = "https://www.youtube.com/watch?v=abc";

describe("SubmitPanel", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    push.mockClear();
  });

  it("switches between link and file inputs", () => {
    render(<SubmitPanel />);

    expect(screen.getByRole("tab", { name: "YouTube 링크" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByLabelText("YouTube 링크")).toBeInTheDocument();
    expect(screen.queryByLabelText("파일을 여기에 끌어다 놓으세요")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "파일 업로드" }));

    expect(screen.getByRole("tab", { name: "파일 업로드" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByLabelText("파일을 여기에 끌어다 놓으세요")).toBeInTheDocument();
    expect(screen.queryByLabelText("YouTube 링크")).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: "YouTube 링크" }));

    expect(screen.getByLabelText("YouTube 링크")).toBeInTheDocument();
    expect(screen.queryByLabelText("파일을 여기에 끌어다 놓으세요")).not.toBeInTheDocument();
  });

  it("submits a YouTube link", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, status: 202 });
    vi.stubGlobal("fetch", fetchMock);
    render(<SubmitPanel />);

    fireEvent.change(screen.getByLabelText("YouTube 링크"), { target: { value: YOUTUBE_URL } });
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
    fireEvent.change(screen.getByLabelText("YouTube 링크"), { target: { value: "   " } });
    expect(submit).toBeDisabled();
    fireEvent.change(screen.getByLabelText("YouTube 링크"), { target: { value: YOUTUBE_URL } });
    expect(submit).toBeEnabled();
  });

  it("shows a busy button while the request is pending", async () => {
    vi.stubGlobal("fetch", vi.fn().mockReturnValue(new Promise(() => {}))); // never resolves
    render(<SubmitPanel />);

    fireEvent.change(screen.getByLabelText("YouTube 링크"), { target: { value: YOUTUBE_URL } });
    fireEvent.click(screen.getByRole("button", { name: "분석 시작" }));

    expect(await screen.findByRole("button", { name: "제출 중…" })).toBeDisabled();
  });
});
