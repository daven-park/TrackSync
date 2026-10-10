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

  it("does not mark the upload link as current on other paths", () => {
    vi.mocked(usePathname).mockReturnValue("/login");

    render(<Sidebar />);

    expect(screen.getByRole("link", { name: "업로드 & 분석" })).not.toHaveAttribute("aria-current");
  });
});
