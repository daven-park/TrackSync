import { render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import PricingPage, { metadata } from "./page";

afterEach(() => vi.unstubAllGlobals());

it("assembles the pricing sections in order beneath the hero without fetching", () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  render(<PricingPage />);

  const main = screen.getByRole("main");
  expect(main).toHaveClass("mx-auto", "flex", "w-full", "max-w-6xl", "flex-col", "gap-12", "p-4", "break-keep", "md:p-8");
  const heading = within(main).getByRole("heading", { level: 1, name: "라이브 노래방송을 위한 TrackSync 요금제" });
  expect(heading).toHaveClass("text-3xl", "font-bold", "tracking-tight", "text-on-surface", "md:text-5xl");
  expect(heading.querySelector("br")).toBeInTheDocument();
  expect(within(heading).getByText("TrackSync 요금제")).toHaveClass("text-secondary");
  expect(heading.parentElement).toBe(main.firstElementChild);
  expect(heading.parentElement).toHaveClass("flex", "flex-col", "items-center", "gap-3", "text-center");
  expect(within(main).getByText("요금제 & 멤버십")).toBeVisible();
  expect(within(main).getByText("지금은 모든 기능을 무료로 쓸 수 있어요. Creator Pro와 Studio는 출시를 준비하고 있어요.")).toBeVisible();
  const regions = within(main).getAllByRole("region");
  expect(regions.map((region) => region.getAttribute("aria-label"))).toEqual(["요금제", "기능 비교", "자주 묻는 질문", "문의하기"]);
  expect(Array.from(main.children).slice(1)).toEqual(regions);
  expect(metadata).toEqual({ title: "요금제 & 멤버십 · TrackSync" });
  expect(fetchMock).not.toHaveBeenCalled();
});
