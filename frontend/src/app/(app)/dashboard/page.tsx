"use client";

import { FolderPlus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { CollectionFormDialog } from "@/components/collections/collection-form-dialog";
import { CollectionRow } from "@/components/collections/collection-row";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useMe } from "@/hooks/use-auth";
import { useCollections, useCreateCollection } from "@/hooks/use-collections";

const STEPS = [
  [
    "Create a collection",
    "A collection groups documents about one topic, like a course or a project.",
  ],
  ["Upload your files", "PDF, Word, text or Markdown. Each one is ready to search within seconds."],
  ["Ask questions", "Answers quote your files, and every citation opens the exact page."],
];

export default function DashboardPage() {
  const { data: user } = useMe();
  const { data: collections, isPending, error, refetch } = useCollections();
  const create = useCreateCollection();
  const router = useRouter();
  const [creating, setCreating] = useState(false);
  const firstName = user?.full_name?.split(" ")[0];

  return (
    <div className="mx-auto w-full max-w-4xl space-y-8 px-4 py-8 sm:px-8 sm:py-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold tracking-tight">
            {firstName && !user?.is_demo ? `Hi ${firstName}` : "Your collections"}
          </h1>
          <p className="mt-1 text-muted-foreground">
            Pick a collection to upload files or ask a question.
          </p>
        </div>
        {collections && collections.length > 0 && (
          <Button onClick={() => setCreating(true)}>
            <FolderPlus /> New collection
          </Button>
        )}
      </div>

      {isPending && (
        <div className="space-y-2">
          {Array.from({ length: 3 }, (_, i) => (
            <Skeleton key={i} className="h-16" />
          ))}
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-lg border border-destructive/40 p-4 text-sm"
        >
          <p className="text-destructive">{error.message}</p>
          <Button size="sm" variant="outline" onClick={() => refetch()}>
            Try again
          </Button>
        </div>
      )}

      {collections?.length === 0 && (
        <section
          aria-labelledby="start-heading"
          className="rounded-xl border bg-surface p-6 sm:p-8"
        >
          <h2 id="start-heading" className="text-xl font-semibold">
            Get started in three steps
          </h2>
          <ol className="mt-6 space-y-5">
            {STEPS.map(([title, text], i) => (
              <li key={title} className="flex gap-4">
                <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary font-semibold text-primary-foreground">
                  {i + 1}
                </span>
                <div>
                  <p className="font-medium">{title}</p>
                  <p className="text-sm text-muted-foreground">{text}</p>
                </div>
              </li>
            ))}
          </ol>
          <Button size="lg" className="mt-8" onClick={() => setCreating(true)}>
            <FolderPlus /> Create your first collection
          </Button>
        </section>
      )}

      {collections && collections.length > 0 && (
        <ul className="divide-y overflow-hidden rounded-xl border" aria-label="Collections">
          {collections.map((c) => (
            <CollectionRow key={c.id} collection={c} />
          ))}
        </ul>
      )}

      <CollectionFormDialog
        open={creating}
        onOpenChange={setCreating}
        onSubmit={async (values) => {
          const collection = await create.mutateAsync(values);
          router.push(`/collections/${collection.id}`);
        }}
      />
    </div>
  );
}
