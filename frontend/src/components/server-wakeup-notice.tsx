"use client";

import { Loader2 } from "lucide-react";

import { useServerWaking, useWakeServer } from "@/hooks/use-server-wakeup";

/** Shows while the (free-hosted) server wakes up. `wake` also starts waking it on page load. */
export function ServerWakeupNotice({ wake = false }: { wake?: boolean }) {
  return wake ? <WakeAndNotice /> : <Notice />;
}

function WakeAndNotice() {
  useWakeServer();
  return <Notice />;
}

function Notice() {
  const waking = useServerWaking();
  if (!waking) return null;
  return (
    <p
      role="status"
      className="flex items-center justify-center gap-2 bg-surface px-4 py-2 text-center text-sm text-muted-foreground"
    >
      <Loader2 className="size-4 shrink-0 animate-spin" />
      Starting the server. This demo runs on free hosting that sleeps when idle, so this can take up
      to a minute. Your request continues automatically.
    </p>
  );
}
