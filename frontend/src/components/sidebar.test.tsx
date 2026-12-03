import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: vi.fn() }));

import { usePathname } from "next/navigation";
import { Sidebar } from "./sidebar";

describe("Sidebar", () => {
  beforeEach(() => {
    vi.mocked(usePathname).mockReturnValue("/");
  });

  it("shows the logo and marks the upload link as the current page on /", () => {
    render(<Sidebar />);

    expect(screen.getByAltText("TrackSync")).toHaveAttribute("src", "/logo.svg");
    const upload = screen.getByRole("link", { name: "업로드 & 분석" });
    expect(upload).toHaveAttribute("href", "/");
    expect(upload).toHaveAttribute("aria-current", "page");
  });

  it("renders the shared logo", () => {
    render(<Sidebar />);

    expect(screen.getByAltText("TrackSync")).toHaveClass("ring-outline");
  });

  it("fills the current menu item with the accent and keeps a focus outline", () => {
    render(<Sidebar />);

    const upload = screen.getByRole("link", { name: "업로드 & 분석" });
    expect(upload).toHaveClass(
      "aria-[current=page]:bg-primary-container",
      "aria-[current=page]:text-on-primary-container",
      "focus-visible:outline-secondary",
    );
    expect(upload).not.toHaveClass("aria-[current=page]:bg-primary");
    expect(screen.getByText("분석 결과")).toHaveClass(
      "aria-[current=page]:bg-primary-container",
      "aria-[current=page]:text-on-primary-container",
    );
    expect(screen.getByRole("navigation")).toHaveClass("md:bg-surface", "md:border-outline-variant");
  });

  it("does not mark the upload link as current on other paths", () => {
    vi.mocked(usePathname).mockReturnValue("/login");

    render(<Sidebar />);

    expect(screen.getByRole("link", { name: "업로드 & 분석" })).not.toHaveAttribute("aria-current");
  });

  it("marks the result menu as the current page on a result page", () => {
    vi.mocked(usePathname).mockReturnValue("/jobs/12");

    render(<Sidebar />);

    const results = screen.getByText("분석 결과");
    expect(results).toHaveAttribute("aria-current", "page");
    expect(results).not.toHaveAttribute("aria-disabled");
    expect(screen.queryByRole("link", { name: "분석 결과" })).not.toBeInTheDocument();
  });

  it("disables the result menu with a tooltip outside result pages", () => {
    render(<Sidebar />);

    const results = screen.getByText("분석 결과");
    expect(results).toHaveAttribute("aria-disabled", "true");
    expect(results).toHaveAttribute("title", "작업 목록에서 결과를 선택하세요");
    expect(results).not.toHaveAttribute("aria-current");
  });
});
