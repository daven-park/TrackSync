// @vitest-environment node
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = join(__dirname, "..");

function tsxFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return tsxFiles(path);
    return entry.name.endsWith(".tsx") && !/\.test\./.test(entry.name) ? [path] : [];
  });
}

// Every quoted or template string of a source file: a class list is one of these.
function stringLiterals(source: string): string[] {
  return [...source.matchAll(/"([^"\n]*)"|`([^`]*)`/g)].map((m) => m[1] ?? m[2]);
}

// A primary button copy: the black-and-white fill and its text color in one class list (`bg-primary-container` is
// the accent fill and does not count). Variant prefixes (`hover:`, `aria-selected:`) still count.
function copiesPrimaryButton(classList: string): boolean {
  const has = (utility: string) => new RegExp(`(^|\\s)(\\S+:)?${utility}(?=\\s|$)`).test(classList);
  return has("bg-primary") && has("text-on-primary");
}

describe("component classes (specs/075)", () => {
  it("keeps the primary button classes in ui.ts only", () => {
    expect(copiesPrimaryButton("rounded-lg bg-primary px-4 font-semibold text-on-primary")).toBe(true);
    expect(copiesPrimaryButton("aria-selected:bg-primary aria-selected:text-on-primary")).toBe(true);
    expect(copiesPrimaryButton("bg-primary-container text-on-primary-container")).toBe(false);
    expect(copiesPrimaryButton("text-primary underline")).toBe(false);

    const files = tsxFiles(SRC);
    const offenders = files
      .filter((file) => stringLiterals(readFileSync(file, "utf8")).some(copiesPrimaryButton))
      .map((file) => relative(SRC, file));

    expect(files.length).toBeGreaterThan(15); // the scan really found the components and pages
    expect(offenders).toEqual([]);
  });
});
