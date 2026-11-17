import { describe, expect, it } from "vitest";

import { makeTextRenderer, splitAround } from "./highlight";

describe("makeTextRenderer", () => {
  const render = makeTextRenderer(
    "Every employee receives a monthly internet allowance of EUR 40.",
  );

  it("highlights PDF text pieces that belong to the cited passage", () => {
    expect(render({ str: "monthly internet  allowance" })).toBe(
      '<mark class="citation-mark">monthly internet  allowance</mark>',
    );
  });

  it("does not highlight unrelated or very short pieces, and escapes HTML", () => {
    expect(render({ str: "Parental leave" })).toBe("Parental leave");
    expect(render({ str: "of" })).toBe("of");
    expect(render({ str: "<script>" })).toBe("&lt;script&gt;");
  });

  it("highlights nothing without a passage", () => {
    expect(makeTextRenderer(null)({ str: "anything here" })).toBe("anything here");
  });
});

describe("splitAround", () => {
  it("splits page text around the passage", () => {
    expect(splitAround("aaa BBB ccc", "BBB")).toEqual(["aaa ", "BBB", " ccc"]);
  });

  it("returns null when the passage isn't on the page", () => {
    expect(splitAround("aaa", "zzz")).toBeNull();
  });
});
