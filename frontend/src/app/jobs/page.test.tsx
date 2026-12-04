import { render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

import JobsPage from "./page";

afterEach(() => vi.unstubAllGlobals());

it("shows the full job history heading and list", () => {
  vi.stubGlobal("fetch", vi.fn().mockReturnValue(new Promise(() => {})));
  render(<JobsPage />);

  expect(screen.getByRole("heading", { level: 1, name: "전체 작업 기록" })).toBeVisible();
  expect(screen.getByRole("region", { name: "전체 작업" })).toBeVisible();
});
