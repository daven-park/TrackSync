// @vitest-environment node
import { describe, expect, it } from "vitest";
import { blockAfter, tokenValues } from "./color-tokens";

describe("color token test helpers", () => {
  it("reads the block after nested anchors and its hex tokens", () => {
    const css = "a { --color-x: #000000 } @media dark { :root { --color-y: #FFFFFF; --other: 1px } }";

    expect(tokenValues(blockAfter(css, "@media dark", ":root"))).toEqual(new Map([["--color-y", "#FFFFFF"]]));
  });

  it("names the missing anchor", () => {
    expect(() => blockAfter("a { }", "@theme")).toThrow('globals.css has no "@theme"');
  });
});
