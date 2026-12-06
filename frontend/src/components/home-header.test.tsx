import { render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { HomeHeader } from "./home-header";

const response = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

describe("HomeHeader", () => {
  afterEach(() => vi.unstubAllGlobals());

  it("shows my totals in a card", async () => {
    vi.stubGlobal("fetch", vi.fn((url: string) => Promise.resolve(url.endsWith("/health")
      ? response({ status: "ok" })
      : response({ videoCount: 7, songCount: 1234, activeCount: 2 }))));
    render(<HomeHeader>홈 내용</HomeHeader>);

    expect(screen.queryByRole("region", { name: "내 기록" })).not.toBeInTheDocument();
    const card = await screen.findByRole("region", { name: "내 기록" });
    expect(within(card).getByText("1,234")).toBeVisible();
    expect(within(card).getByText("7")).toBeVisible();
    expect(within(card).getByText("곡")).toBeVisible();
    expect(within(card).getByText("개")).toBeVisible();
    for (const label of ["지금까지 정리한 곡", "분석한 영상"]) {
      const text = within(card).getByText(label);
      expect(text).toBeVisible();
      expect(text.firstElementChild).toBe(text.querySelector('svg[aria-hidden="true"]'));
      expect(text.firstElementChild).toHaveClass("size-4", "shrink-0");
    }
    expect(card).toHaveClass("grid", "grid-cols-2", "divide-x", "divide-outline-variant", "p-4", "md:p-6", "lg:min-w-80");
    expect(card.parentElement).toHaveClass("lg:grid-cols-[minmax(0,1fr)_auto]");
  });

  it("hides the card and job count when stats are unavailable", async () => {
    vi.stubGlobal("fetch", vi.fn((url: string) => Promise.resolve(url.endsWith("/health")
      ? response({ status: "ok" })
      : response({ detail: "not authenticated" }, 401))));
    render(<HomeHeader>홈 내용</HomeHeader>);

    await screen.findByText("분석 서버 연결됨");
    expect(screen.queryByRole("region", { name: "내 기록" })).not.toBeInTheDocument();
    expect(screen.getByRole("status")).not.toHaveTextContent(/분석 중|진행 중인 작업 없음/);
  });

  it("shows the server as connected with the active job count", async () => {
    for (const activeCount of [2, 0]) {
      const fetchMock = vi.fn((url: string) => Promise.resolve(url.endsWith("/health")
        ? response({ status: "ok" })
        : response({ videoCount: 3, songCount: 4, activeCount })));
      vi.stubGlobal("fetch", fetchMock);
      const { unmount } = render(<HomeHeader><h1>홈 제목</h1></HomeHeader>);

      expect(await screen.findByText("분석 서버 연결됨")).toHaveClass("text-on-surface");
      const note = activeCount === 0 ? "· 진행 중인 작업 없음" : "· 분석 중 2개";
      expect(await within(screen.getByRole("status")).findByText(note)).toBeVisible();
      expect(screen.getByRole("heading", { name: "홈 제목" })).toBeVisible();
      expect(screen.getByRole("status").firstElementChild).toHaveClass("bg-tertiary");
      expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/health");
      expect(fetchMock).toHaveBeenCalledWith("http://localhost:8000/jobs/stats", { credentials: "include" });
      expect(fetchMock).toHaveBeenCalledTimes(2);
      unmount();
    }

    for (const stats of [
      () => response({}, 401),
      () => response(null),
      () => response({}),
      () => response({ videoCount: 3 }),
      () => response({ videoCount: 3, songCount: 4 }),
      () => response({ videoCount: 3, songCount: 4, activeCount: 2 }, 201),
      () => Promise.reject(new TypeError("Failed to fetch")),
    ]) {
      vi.stubGlobal("fetch", vi.fn((url: string) => url.endsWith("/health")
        ? Promise.resolve(response({ status: "ok" })) : Promise.resolve().then(stats)));
      const { unmount } = render(<HomeHeader>홈 내용</HomeHeader>);
      await screen.findByText("분석 서버 연결됨");
      expect(screen.getByRole("status")).not.toHaveTextContent(/분석 중|진행 중인 작업 없음/);
      unmount();
    }
  });

  it("shows checking, then a connection error", async () => {
    for (const health of [
      () => Promise.reject(new TypeError("Failed to fetch")),
      () => response({ status: "ok" }, 500),
      () => response({ status: "ok" }, 201),
      () => response({ status: "down" }),
      () => response(null),
    ]) {
      vi.stubGlobal("fetch", vi.fn((url: string) => url.endsWith("/health")
        ? Promise.resolve().then(health)
        : Promise.resolve(response({ videoCount: 3, songCount: 4, activeCount: 2 }))));
      const { unmount } = render(<HomeHeader>홈 내용</HomeHeader>);
      expect(screen.getByText("분석 서버 확인 중")).toHaveClass("text-on-surface");
      expect(screen.getByRole("status").firstElementChild).toHaveAttribute("aria-hidden", "true");
      expect(screen.getByRole("status").firstElementChild).toHaveClass("size-2", "rounded-full", "bg-outline");

      expect(await screen.findByText("분석 서버에 연결할 수 없어요")).toHaveClass("text-error");
      expect(screen.getByRole("status").firstElementChild).toHaveClass("bg-error");
      expect(screen.getByRole("status")).not.toHaveTextContent(/분석 중|진행 중인 작업 없음/);
      unmount();
    }
  });
});
