// @vitest-environment node
import { describe, expect, it } from "vitest";
import {
  BUTTON_OUTLINE,
  BUTTON_OUTLINE_SM,
  BUTTON_PRIMARY,
  BUTTON_PRIMARY_LG,
  BUTTON_PRIMARY_SM,
  CARD,
  FOCUS,
  ICON,
  INPUT,
  LINK,
} from "./ui";

const classes = (value: string) => value.split(/\s+/);

describe("shared component classes (specs/075)", () => {
  it("has an icon size class", () => {
    expect(ICON).toBe("size-4 shrink-0");
  });

  it("has a large primary button that fills its card", () => {
    expect(classes(BUTTON_PRIMARY_LG)).toEqual(expect.arrayContaining([
      "h-12", "w-full", "px-6", "text-base", "bg-primary", "text-on-primary", "focus-visible:outline-secondary",
    ]));
    expect(classes(BUTTON_PRIMARY_LG)).not.toContain("h-10");
    expect(classes(BUTTON_PRIMARY_LG)).not.toContain("px-4");
  });

  it("gives every shared control class the focus outline and derives small buttons by size", () => {
    for (const control of [FOCUS, BUTTON_PRIMARY, BUTTON_OUTLINE, BUTTON_PRIMARY_SM, BUTTON_OUTLINE_SM, LINK, INPUT]) {
      expect(classes(control)).toContain("focus-visible:outline-secondary");
    }
    expect(classes(BUTTON_PRIMARY)).toEqual(expect.arrayContaining(["h-10", "px-4", "bg-primary", "text-on-primary"]));
    expect(classes(BUTTON_OUTLINE)).toEqual(expect.arrayContaining(["h-10", "px-4", "border-outline-variant"]));
    for (const small of [BUTTON_PRIMARY_SM, BUTTON_OUTLINE_SM]) {
      expect(classes(small)).toEqual(expect.arrayContaining(["h-9", "px-3", "text-sm"]));
      expect(classes(small)).not.toContain("h-10"); // one height per element: Tailwind's output order would pick a winner
      expect(classes(small)).not.toContain("px-4");
    }
    expect(classes(CARD)).toEqual(["rounded-xl", "border", "border-outline-variant", "bg-surface-container-lowest"]);
  });
});
