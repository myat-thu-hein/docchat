"use client";

import { Loader2 } from "lucide-react";

import { useServerWakeup } from "@/hooks/use-server-wakeup";

export function ServerWakeupNotice() {
  const state = useServerWakeup();
  if (state !== "waking") return null;
  return (
    <p
      role="status"
      className="flex items-center justify-center gap-2 bg-surface px-4 py-2 text-center text-sm text-muted-foreground"
    >
      <Loader2 className="size-4 animate-spin" />
      Starting the server. This demo runs on free hosting that sleeps when idle, so the first load
      can take up to a minute.
    </p>
  );
}
