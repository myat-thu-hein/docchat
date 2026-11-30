"use client";

import { useEffect, useSyncExternalStore } from "react";

import { API_URL } from "@/lib/api";
import { isServerWaking, setServerWaking, subscribeServerStatus } from "@/lib/server-status";

/** True while the API client is waiting for a sleeping server. */
export function useServerWaking(): boolean {
  return useSyncExternalStore(subscribeServerStatus, isServerWaking, () => false);
}

/**
 * Free hosting puts the API to sleep when nobody uses it; waking it takes up to a
 * minute. Public pages call this to start waking it right away, so it's ready by the
 * time someone clicks. Polls /health/live until it answers (or ~3 minutes pass).
 */
export function useWakeServer(): void {
  useEffect(() => {
    let cancelled = false;
    const slow = setTimeout(() => !cancelled && setServerWaking(true), 2500);

    (async () => {
      const started = Date.now();
      while (!cancelled && Date.now() - started < 180_000) {
        try {
          const response = await fetch(`${API_URL}/health/live`, { cache: "no-store" });
          if (response.ok) break;
        } catch {
          /* still asleep */
        }
        setServerWaking(true);
        await new Promise((resolve) => setTimeout(resolve, 3000));
      }
      clearTimeout(slow);
      if (!cancelled) setServerWaking(false);
    })();

    return () => {
      cancelled = true;
      clearTimeout(slow);
    };
  }, []);
}
