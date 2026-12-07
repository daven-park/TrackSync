import { render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import Page from "./page";

vi.mock("@/components/monitor-board", () => ({ MonitorBoard: () => <section aria-label="모니터 보드" /> }));

it("shows the stream monitor heading, explanation and board", () => {
  render(<Page />);
  expect(screen.getByRole("main")).toHaveClass("mx-auto", "flex", "w-full", "max-w-4xl", "flex-col", "gap-6", "p-4", "break-keep", "md:p-8");
  expect(screen.getByRole("heading", { level: 1, name: "실시간 스트림 모니터" })).toBeVisible();
  expect(screen.getByText("유튜브 라이브를 녹화하면서 노래 구간을 찾고, 방송이 끝나면 결과 화면으로 정리해요.")).toHaveClass("text-on-surface-variant");
  expect(screen.getByRole("region", { name: "모니터 보드" })).toBeVisible();
});
