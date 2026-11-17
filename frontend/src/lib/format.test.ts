import { describe, expect, it } from "vitest";

import { formatBytes, initials, linkCitations, timeAgo } from "./format";

describe("linkCitations", () => {
  it("turns citation markers into links", () => {
    expect(linkCitations("Fact [1]. Two [2][3]. Grouped [4, 5].")).toBe(
      "Fact [1](#cite-1). Two [2](#cite-2)[3](#cite-3). Grouped [4](#cite-4)[5](#cite-5).",
    );
  });

  it("understands 【n】-style citations from some models", () => {
    expect(linkCitations("EUR 750【1】 and【2†L3-L5】.")).toBe(
      "EUR 750[1](#cite-1) and[2](#cite-2).",
    );
  });

  it("leaves real markdown links and non-numeric brackets alone", () => {
    expect(linkCitations("See [docs](https://x.y) and [a]")).toBe(
      "See [docs](https://x.y) and [a]",
    );
  });
});

describe("formatting helpers", () => {
  it("formats sizes", () => {
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2 KB");
    expect(formatBytes(5 * 1048576)).toBe("5.0 MB");
  });

  it("formats relative times", () => {
    const now = Date.parse("2026-01-10T12:00:00Z");
    expect(timeAgo("2026-01-10T11:59:30Z", now)).toBe("just now");
    expect(timeAgo("2026-01-10T11:00:00Z", now)).toBe("1 hour ago");
    expect(timeAgo("2026-01-09T12:00:00Z", now)).toBe("yesterday");
  });

  it("builds initials from a name or email", () => {
    expect(initials("Ada Lovelace", "a@b.c")).toBe("AL");
    expect(initials(null, "grace.hopper@navy.mil")).toBe("GH");
  });
});
