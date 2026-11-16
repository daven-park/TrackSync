// @vitest-environment node
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { darkTokens, lightTokens } from "@/test-utils/color-tokens";

const DESIGN = join(__dirname, "../../../docs/design");

// `name: '#rrggbb'` lines of a tokens file's `colors:` block.
function documentedColors(file: string): Map<string, string> {
  const text = readFileSync(join(DESIGN, file), "utf8");
  const block = text.slice(text.indexOf("colors:"), text.indexOf("typography:"));
  return new Map([...block.matchAll(/^\s+([a-z-]+):\s*'(#[0-9a-fA-F]{6})'/gm)].map((m) => [m[1], m[2].toLowerCase()]));
}

describe("docs/design token files", () => {
  it("list the globals.css values of every color token, and nothing else", () => {
    for (const [file, tokens] of [
      ["tokens-light.md", lightTokens()],
      ["tokens-dark.md", darkTokens()],
    ] as const) {
      const expected = new Map([...tokens].map(([name, hex]) => [name.replace("--color-", ""), hex]));

      expect(documentedColors(file), file).toEqual(expected);
    }
  });
});
