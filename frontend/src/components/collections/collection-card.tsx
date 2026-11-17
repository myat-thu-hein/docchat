"use client";

import { FileText, Folder, MoreVertical, Pencil, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useDeleteCollection, useUpdateCollection } from "@/hooks/use-collections";
import { timeAgo } from "@/lib/format";
import type { Collection } from "@/lib/types";

import { CollectionFormDialog } from "./collection-form-dialog";

export function CollectionCard({ collection }: { collection: Collection }) {
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const update = useUpdateCollection(collection.id);
  const remove = useDeleteCollection();

  return (
    <>
      <Card className="group relative gap-3 transition-shadow hover:shadow-md">
        <CardHeader className="grid-cols-[1fr_auto]">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-muted">
              <Folder className="size-5 text-muted-foreground" />
            </div>
            <div className="min-w-0">
              <CardTitle className="truncate">
                <Link
                  href={`/collections/${collection.id}`}
                  className="after:absolute after:inset-0"
                >
                  {collection.name}
                </Link>
              </CardTitle>
              <CardDescription className="mt-1 flex items-center gap-1 text-xs">
                <FileText className="size-3" />
                {collection.document_count} document{collection.document_count === 1 ? "" : "s"} ·
                updated {timeAgo(collection.updated_at)}
              </CardDescription>
            </div>
          </div>
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                className="relative z-10"
                aria-label={`Actions for ${collection.name}`}
              >
                <MoreVertical />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onSelect={() => setEditing(true)}>
                <Pencil /> Rename
              </DropdownMenuItem>
              <DropdownMenuItem variant="destructive" onSelect={() => setDeleting(true)}>
                <Trash2 /> Delete
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </CardHeader>
        {collection.description && (
          <p className="line-clamp-2 px-6 text-sm text-muted-foreground">
            {collection.description}
          </p>
        )}
      </Card>
      <CollectionFormDialog
        open={editing}
        onOpenChange={setEditing}
        collection={collection}
        onSubmit={(values) => update.mutateAsync(values)}
      />
      <ConfirmDialog
        open={deleting}
        onOpenChange={setDeleting}
        title={`Delete "${collection.name}"?`}
        description="This permanently deletes the collection, its documents and its conversations."
        onConfirm={() =>
          remove.mutate(collection.id, {
            onSuccess: () => toast.success("Collection deleted"),
            onError: (e) => toast.error(e.message),
          })
        }
      />
    </>
  );
}
