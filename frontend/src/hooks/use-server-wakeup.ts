"use client";

import { useEffect, useState } from "react";

import { API_URL } from "@/lib/api";

/**
 * Free hosting puts the API to sleep when nobody uses it; the first request then
 * takes up to a minute. Ping it as soon as a public page opens (so it's awake by the
 * time someone clicks), and report "waking" if the ping is slow.
 */
export function useServerWakeup(slowAfterMs = 2500): "checking" | "waking" | "awake" | "down" {
  const [state, setState] = useState<"checking" | "waking" | "awake" | "down">("checking");

  useEffect(() => {
    let done = false;
    const slow = setTimeout(() => !done && setState("waking"), slowAfterMs);
    fetch(`${API_URL}/health`, { cache: "no-store" })
      .then((r) => setState(r.ok ? "awake" : "down"))
      .catch(() => setState("down"))
      .finally(() => {
        done = true;
        clearTimeout(slow);
      });
    return () => clearTimeout(slow);
  }, [slowAfterMs]);

  return state;
}
