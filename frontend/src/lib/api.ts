/**
 * Fetch wrapper for the DocChat API.
 *
 * - The browser calls the API on the same origin under `/api` (Next.js proxies it to the
 *   backend), so the httpOnly auth cookies are first-party and work in every browser.
 * - On a 401 it silently refreshes the session once (`/auth/refresh`) and retries.
 * - Errors in the backend shape `{ error: { code, message } }` become `ApiError`s, so UI
 *   code can show `error.message` in a toast and branch on `error.code`.
 */

import { setServerWaking } from "@/lib/server-status";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "/api";

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
    public readonly details?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

type ErrorBody = { error?: { code?: string; message?: string; details?: unknown } };

let refreshing: Promise<boolean> | null = null;

/** One refresh at a time, shared by every request that hit a 401 meanwhile. */
function refreshSession(): Promise<boolean> {
  refreshing ??= fetch(`${API_URL}/auth/refresh`, {
    method: "POST",
    credentials: "include",
    headers: { "X-Requested-With": "XMLHttpRequest" },
  })
    .then((r) => r.ok)
    .catch(() => false)
    .finally(() => {
      refreshing = null;
    });
  return refreshing;
}

const NOT_RESPONDING =
  "The server isn't responding. It may still be starting up; try again in a minute.";

export async function toApiError(response: Response): Promise<ApiError> {
  // An error made by the hosting proxy (not by our backend) uses the same JSON shape
  // but a generic text like "An error occurred with this application." Don't show that.
  if (isProxyError(response)) {
    return new ApiError(response.status, "server_unavailable", NOT_RESPONDING);
  }
  const body = (await response.json().catch(() => null)) as ErrorBody | null;
  return new ApiError(
    response.status,
    body?.error?.code ?? "http_error",
    body?.error?.message ?? `Request failed (${response.status})`,
    body?.error?.details,
  );
}

/** How long to keep retrying while a sleeping server (free hosting) wakes up. */
export const WAKE_RETRY = { delayMs: 3000, maxWaitMs: 150_000 };
// Responses a proxy gives while the backend is starting or briefly unavailable.
const WAKING_STATUSES = new Set([502, 503, 504]);

/**
 * True when the response came from the hosting proxy rather than our backend: a
 * gateway status, or Vercel's own error (marked with an `x-vercel-error` header, e.g.
 * when the backend took too long to answer while waking up).
 */
export function isProxyError(response: Response): boolean {
  return (
    WAKING_STATUSES.has(response.status) || (!response.ok && response.headers.has("x-vercel-error"))
  );
}

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * fetch(), but if the backend is asleep (proxy 502/503/504 or no connection), wait and
 * retry for up to ~2.5 minutes while the "starting the server" notice is shown. Asking a
 * question is never retried automatically: it isn't safe to send twice.
 */
async function fetchWhileWaking(
  url: string,
  init: RequestInit,
  retryable: boolean,
): Promise<Response> {
  const started = Date.now();
  try {
    while (true) {
      let response: Response | null = null;
      try {
        response = await fetch(url, init);
      } catch (error) {
        if (init.signal?.aborted) throw error;
      }
      const waking = response === null || isProxyError(response);
      if (!waking) return response!;
      if (!retryable || Date.now() - started >= WAKE_RETRY.maxWaitMs) {
        if (response) return response;
        throw new ApiError(0, "network_error", "Can't reach the server. Check your connection.");
      }
      setServerWaking(true);
      await sleep(WAKE_RETRY.delayMs);
    }
  } finally {
    setServerWaking(false);
  }
}

/** Low-level request: returns the raw Response (used for streaming), throws ApiError. */
export async function apiRequest(
  path: string,
  init: RequestInit = {},
  retry = true,
): Promise<Response> {
  const response = await fetchWhileWaking(
    `${API_URL}${path}`,
    {
      ...init,
      credentials: "include",
      headers: {
        Accept: "application/json",
        "X-Requested-With": "XMLHttpRequest",
        ...(init.body && !(init.body instanceof FormData)
          ? { "Content-Type": "application/json" }
          : {}),
        ...init.headers,
      },
    },
    !path.endsWith("/ask"),
  );

  if (response.status === 401 && retry && !path.startsWith("/auth/")) {
    if (await refreshSession()) return apiRequest(path, init, false);
  }
  if (!response.ok) throw await toApiError(response);
  return response;
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await apiRequest(path, init);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

export const api = {
  get: <T>(path: string) => apiFetch<T>(path),
  post: <T>(path: string, body?: unknown) =>
    apiFetch<T>(path, {
      method: "POST",
      body: body === undefined ? undefined : JSON.stringify(body),
    }),
  patch: <T>(path: string, body: unknown) =>
    apiFetch<T>(path, { method: "PATCH", body: JSON.stringify(body) }),
  delete: (path: string) => apiFetch<void>(path, { method: "DELETE" }),
};
