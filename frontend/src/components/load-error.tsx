"use client";

import { CloudOff, FolderX, RotateCw } from "lucide-react";
import Link from "next/link";

import { EmptyState } from "@/components/empty-state";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";

/**
 * "Not found" only when the server said 404. Anything else (502, timeouts, no network)
 * means the server couldn't be reached: say so and offer a retry instead.
 */
export function LoadError({
  error,
  what,
  onRetry,
}: {
  error: Error;
  what: "collection" | "chat";
  onRetry: () => void;
}) {
  if (error instanceof ApiError && error.status === 404) {
    return (
      <EmptyState
        icon={FolderX}
        title={`This ${what} doesn't exist`}
        description="It may have been deleted. Pick another one from the list."
        action={
          <Button asChild variant="outline">
            <Link href="/dashboard">See all collections</Link>
          </Button>
        }
      />
    );
  }
  return (
    <EmptyState
      icon={CloudOff}
      title="Can't reach the server right now"
      description="It may be starting up or restarting, which can take up to a minute on free hosting. Your data is safe."
      action={
        <Button onClick={onRetry}>
          <RotateCw /> Try again
        </Button>
      }
    />
  );
}
