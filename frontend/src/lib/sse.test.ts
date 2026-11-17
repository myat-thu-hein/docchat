import { describe, expect, it } from "vitest";

import { parseBlock, readSSE } from "./sse";

function streamOf(...chunks: string[]): Response {
  const encoder = new TextEncoder();
  const body = new ReadableStream({
    start(controller) {
      chunks.forEach((c) => controller.enqueue(encoder.encode(c)));
      controller.close();
    },
  });
  return new Response(body);
}

describe("readSSE", () => {
  it("parses events even when they are split across network chunks", async () => {
    const response = streamOf(
      'event: sources\ndata: {"citations": []}\n\nevent: tok',
      'en\ndata: {"text": "Hel',
      'lo"}\n\nevent: done\ndata: {"ok": true}\n\n',
    );

    const events = [];
    for await (const e of readSSE(response)) events.push(e);

    expect(events).toEqual([
      { event: "sources", data: { citations: [] } },
      { event: "token", data: { text: "Hello" } },
      { event: "done", data: { ok: true } },
    ]);
  });

  it("handles CRLF line endings", async () => {
    const events = [];
    for await (const e of readSSE(streamOf('event: token\r\ndata: {"text":"x"}\r\n\r\n')))
      events.push(e);
    expect(events).toEqual([{ event: "token", data: { text: "x" } }]);
  });
});

describe("parseBlock", () => {
  it("ignores comments and blocks without data", () => {
    expect(parseBlock(": keep-alive")).toBeNull();
    expect(parseBlock("data: plain text")).toEqual({ event: "message", data: "plain text" });
  });
});
