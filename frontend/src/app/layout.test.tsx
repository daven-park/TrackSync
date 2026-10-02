import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

// next/font/google is a Next.js build-time loader, not a real runtime
// function -- it doesn't work under Vitest/Vite, so it's mocked here.
vi.mock("next/font/google", () => ({
  Geist: () => ({ variable: "--font-geist-sans" }),
  Geist_Mono: () => ({ variable: "--font-geist-mono" }),
}));

import { Nav } from "./layout";

describe("Nav", () => {
  it("links to the catalog and login pages", () => {
    render(<Nav />);

    expect(screen.getByRole("link", { name: "Song Catalog" })).toHaveAttribute("href", "/");
    expect(screen.getByRole("link", { name: "계정" })).toHaveAttribute("href", "/login");
  });
});
