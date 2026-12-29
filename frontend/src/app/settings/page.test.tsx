import { render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import Page from "./page";

vi.mock("@/components/settings-form", () => ({ SettingsForm: () => <section aria-label="YouTube 채널">채널 설정 폼</section> }));

it("shows the settings heading and YouTube channel region", () => {
  render(<Page />);
  expect(screen.getByRole("main")).toHaveClass("mx-auto", "flex", "w-full", "max-w-3xl", "flex-col", "gap-6", "p-4", "break-keep", "md:p-8");
  expect(screen.getByRole("heading", { level: 1, name: "설정" })).toBeVisible();
  expect(screen.getByRole("region", { name: "YouTube 채널" })).toHaveTextContent("채널 설정 폼");
});

vi.mock("@/components/theme-settings", () => ({ ThemeSettings: () => <section aria-label="화면 테마">테마 카드</section> }));

it("puts the theme card before the YouTube channel card", () => {
  render(<Page />);
  const theme = screen.getByRole("region", { name: "화면 테마" });
  const channel = screen.getByRole("region", { name: "YouTube 채널" });
  expect(theme.compareDocumentPosition(channel) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
});
