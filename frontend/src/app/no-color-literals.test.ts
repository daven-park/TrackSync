// @vitest-environment node
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = join(__dirname, "..");
const LITERAL = /#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b(?![\w-])|\b(?:rgba?|hsla?|oklch|oklab)\(/;

// Components, pages and helpers: not tests, and not the test helpers (their regexes mention hex on purpose).
function sourceFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const path = join(dir, entry.name);
    if (entry.isDirectory()) return entry.name === "test-utils" ? [] : sourceFiles(path);
    return /\.(ts|tsx)$/.test(entry.name) && !/\.test\./.test(entry.name) ? [path] : [];
  });
}

describe("color literals", () => {
  it("has no hex, rgb or hsl color literals in components and pages", () => {
    const files = sourceFiles(SRC);
    const offenders = files.filter((file) => LITERAL.test(readFileSync(file, "utf8"))).map((f) => relative(SRC, f));

    expect(files.length).toBeGreaterThan(20); // the scan really found the sources
    expect(offenders).toEqual([]);
  });
});
