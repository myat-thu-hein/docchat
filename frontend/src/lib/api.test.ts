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

  it("reports network failures with a friendly message", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    await expect(apiFetch("/x")).rejects.toMatchObject({ code: "network_error" });
  });
});
