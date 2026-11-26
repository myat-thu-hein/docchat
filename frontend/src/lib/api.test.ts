import { describe, expect, it, vi } from "vitest";

import { jsonResponse } from "@/test/render";

import { ApiError, apiFetch } from "./api";

describe("apiFetch", () => {
  it("calls the same-origin /api proxy with cookies and the CSRF header", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ id: 1 }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(apiFetch("/things/1")).resolves.toEqual({ id: 1 });
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("/api/things/1");
    expect(init).toMatchObject({ credentials: "include" });
    expect(init.headers["X-Requested-With"]).toBe("XMLHttpRequest");
  });

  it("turns the backend error shape into an ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          jsonResponse({ error: { code: "not_found", message: "Collection not found" } }, 404),
        ),
    );

    const error = await apiFetch("/collections/x").catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      status: 404,
      code: "not_found",
      message: "Collection not found",
    });
  });

  it("refreshes the session once on 401 and retries", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ error: { code: "not_authenticated" } }, 401))
      .mockResolvedValueOnce(jsonResponse({}, 200)) // /auth/refresh
      .mockResolvedValueOnce(jsonResponse(["ok"]));
    vi.stubGlobal("fetch", fetchMock);

    await expect(apiFetch("/collections")).resolves.toEqual(["ok"]);
    expect(fetchMock.mock.calls.map((c) => c[0])).toEqual([
      "/api/collections",
      "/api/auth/refresh",
      "/api/collections",
    ]);
  });

  it("gives up when the refresh fails", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        jsonResponse({ error: { code: "not_authenticated", message: "Sign in" } }, 401),
      )
      .mockResolvedValueOnce(jsonResponse({}, 401));
    vi.stubGlobal("fetch", fetchMock);

    await expect(apiFetch("/collections")).rejects.toMatchObject({ status: 401 });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("reports network failures with a friendly message (after waiting for a wake-up)", async () => {
    const { WAKE_RETRY } = await import("./api");
    const saved = { ...WAKE_RETRY };
    Object.assign(WAKE_RETRY, { delayMs: 1, maxWaitMs: 5 });
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    await expect(apiFetch("/x")).rejects.toMatchObject({ code: "network_error" });
    Object.assign(WAKE_RETRY, saved);
  });
});

describe("waiting for a sleeping server", () => {
  it("retries 502s until the server answers", async () => {
    const { WAKE_RETRY } = await import("./api");
    const saved = { ...WAKE_RETRY };
    WAKE_RETRY.delayMs = 1;
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response("Bad gateway", { status: 502 }))
      .mockRejectedValueOnce(new TypeError("Failed to fetch"))
      .mockResolvedValueOnce(jsonResponse(["ok"]));
    vi.stubGlobal("fetch", fetchMock);

    await expect(apiFetch("/collections")).resolves.toEqual(["ok"]);
    expect(fetchMock).toHaveBeenCalledTimes(3);
    Object.assign(WAKE_RETRY, saved);
  });

  it("gives up with a clear message after the wait limit", async () => {
    const { WAKE_RETRY } = await import("./api");
    const saved = { ...WAKE_RETRY };
    Object.assign(WAKE_RETRY, { delayMs: 1, maxWaitMs: 5 });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("Bad gateway", { status: 502 })));

    await expect(apiFetch("/collections")).rejects.toMatchObject({
      status: 502,
      message: expect.stringContaining("may still be starting up"),
    });
    Object.assign(WAKE_RETRY, saved);
  });

  it("never re-sends a question automatically", async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response("Bad gateway", { status: 502 }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(apiFetch("/conversations/c1/ask", { method: "POST" })).rejects.toMatchObject({
      status: 502,
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("hides the hosting proxy's own error text and retries it", async () => {
    const { WAKE_RETRY } = await import("./api");
    const saved = { ...WAKE_RETRY };
    Object.assign(WAKE_RETRY, { delayMs: 1, maxWaitMs: 5 });
    const vercelError = () =>
      new Response(
        JSON.stringify({
          error: { code: "500", message: "An error occurred with this application." },
        }),
        { status: 500, headers: { "x-vercel-error": "ROUTER_EXTERNAL_TARGET_ERROR" } },
      );
    const fetchMock = vi.fn().mockImplementation(() => Promise.resolve(vercelError()));
    vi.stubGlobal("fetch", fetchMock);

    await expect(apiFetch("/auth/demo", { method: "POST" })).rejects.toMatchObject({
      code: "server_unavailable",
      message: expect.stringContaining("may still be starting up"),
    });
    expect(fetchMock.mock.calls.length).toBeGreaterThan(1);
    Object.assign(WAKE_RETRY, saved);
  });
});
