import type { ComponentProps } from "react";
import Link from "next/link";
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/link", () => ({
  default: vi.fn(({ prefetch, ...props }: ComponentProps<"a"> & { prefetch?: boolean }) => (
    <a {...props} data-prefetch={String(prefetch)} />
  )),
}));
vi.mock("next/navigation", () => ({ usePathname: vi.fn() }));
vi.mock("./usage-card", () => ({ UsageCard: vi.fn(() => null) }));

import { usePathname } from "next/navigation";
import { Sidebar } from "./sidebar";
import { UsageCard } from "./usage-card";

describe("Sidebar", () => {
  beforeEach(() => {
    vi.mocked(usePathname).mockReturnValue("/");
  });

  it("disables prefetch for the pricing and monitor menus", () => {
    vi.mocked(Link).mockClear();
    render(<Sidebar />);

    for (const href of ["/pricing", "/monitor"]) {
      expect(vi.mocked(Link).mock.calls.some(([props]) => props.href === href && props.prefetch === false)).toBe(true);
    }
  });

  it("places the usage card last in the nav in a desktop-only bottom wrapper", () => {
    render(<Sidebar />);

    const nav = screen.getByRole("navigation", { name: "주 메뉴" });
    expect(nav.lastElementChild).toHaveClass("hidden", "md:block", "md:mt-auto");
    expect(UsageCard).toHaveBeenCalled();
  });

  it("lists four menus and marks pricing and monitor current", () => {
    for (const pathname of ["/pricing", "/pricing/team", "/monitor", "/monitor/live", "/login"]) {
      vi.mocked(usePathname).mockReturnValue(pathname);
      const { unmount } = render(<Sidebar />);
      const names = ["업로드 & 분석", "분석 결과", "요금제 & 멤버십", "실시간 스트림 모니터"];
      const hrefs = ["/", "/jobs", "/pricing", "/monitor"];
      const icons = ["lucide-audio-lines", "lucide-list-music", "lucide-credit-card", "lucide-radio"];
      const upload = screen.getByRole("link", { name: names[0] });
      expect(upload.parentElement).toHaveClass("overflow-x-auto", "md:overflow-visible");
      expect(upload.parentElement?.children).toHaveLength(4);
      names.forEach((name, index) => {
        const link = screen.getByRole("link", { name });
        expect(link).toHaveAttribute("href", hrefs[index]);
        expect(link).toHaveClass("shrink-0");
        expect(link).not.toHaveClass("flex-1");
        expect(link.className).toBe(upload.className);
        expect(link.querySelector('svg[aria-hidden="true"]')).toHaveClass(icons[index], "size-4", "shrink-0");
        if (index >= 2 && pathname.startsWith(hrefs[index])) expect(link).toHaveAttribute("aria-current", "page");
        else expect(link).not.toHaveAttribute("aria-current");
      });
      unmount();
    }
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

  it("links the result menu to the job history and marks it current there", () => {
    for (const pathname of ["/jobs", "/jobs/3", "/", "/login", "/jobs-other"]) {
      vi.mocked(usePathname).mockReturnValue(pathname);
      const { unmount } = render(<Sidebar />);

      const results = screen.getByRole("link", { name: "분석 결과" });
      expect(results).toHaveAttribute("href", "/jobs");
      expect(results).not.toHaveAttribute("aria-disabled");
      expect(results).not.toHaveAttribute("title");
      if (pathname === "/jobs" || pathname === "/jobs/3") {
        expect(results).toHaveAttribute("aria-current", "page");
      } else {
        expect(results).not.toHaveAttribute("aria-current");
      }
      expect(results.className).toBe(screen.getByRole("link", { name: "업로드 & 분석" }).className);
      unmount();
    }
  });

  it("puts icons on the menu items", () => {
    render(<Sidebar />);

    for (const name of ["업로드 & 분석", "분석 결과", "요금제 & 멤버십", "실시간 스트림 모니터"]) {
      const link = screen.getByRole("link", { name });
      const icon = link.querySelector('svg[aria-hidden="true"]');
      expect(icon).toHaveClass("size-4", "shrink-0");
      expect(link.firstElementChild).toBe(icon);
      expect(link).toHaveClass("inline-flex", "items-center", "justify-center", "gap-2", "md:justify-start");
    }
  });
});
