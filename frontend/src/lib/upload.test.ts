import { describe, expect, it } from "vitest";

import { validateFile } from "./upload";

const file = (name: string, size: number) => new File([new Uint8Array(size)], name);

describe("validateFile", () => {
  it("accepts supported files", () => {
    expect(validateFile(file("paper.PDF", 10))).toBeNull();
    expect(validateFile(file("notes.md", 10))).toBeNull();
  });

  it("rejects other types, empty and oversized files", () => {
    expect(validateFile(file("image.png", 10))).toMatch(/only PDF/);
    expect(validateFile(file("empty.txt", 0))).toMatch(/empty/);
    expect(validateFile(file("big.pdf", 21 * 1024 * 1024))).toMatch(/limit 20 MB/);
  });
});
