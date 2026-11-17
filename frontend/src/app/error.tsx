"use client";

import { AlertTriangle } from "lucide-react";

import { EmptyState } from "@/components/empty-state";
import { Button } from "@/components/ui/button";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <main className="flex min-h-dvh items-center justify-center p-4">
      <EmptyState
        icon={AlertTriangle}
        title="Something went wrong"
        description="An unexpected error happened. Try again, and reload the page if it keeps happening."
        action={<Button onClick={reset}>Try again</Button>}
      />
    </main>
  );
}
