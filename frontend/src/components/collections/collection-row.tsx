"use client";

import { FolderOpen, MoreHorizontal, Pencil, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { Button } from "@/components/ui/button";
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

function documentsLabel(c: Collection): string {
  if (c.document_count === 0) return "No documents yet";
  const docs = `${c.document_count} document${c.document_count === 1 ? "" : "s"}`;
  const pending = c.document_count - c.ready_count;
  return pending > 0 ? `${docs}, ${pending} processing` : docs;
}

export function CollectionRow({ collection }: { collection: Collection }) {
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const update = useUpdateCollection(collection.id);
  const remove = useDeleteCollection();

  return (
    <li className="group relative flex items-center gap-4 px-4 py-4 hover:bg-surface sm:px-5">
      <FolderOpen className="size-5 shrink-0 text-primary" />
      <div className="min-w-0 flex-1">
        <Link
          href={`/collections/${collection.id}`}
          className="font-semibold outline-none after:absolute after:inset-0 focus-visible:underline"
        >
          {collection.name}
        </Link>
        <p className="truncate text-sm text-muted-foreground">
          {collection.description || documentsLabel(collection)}
        </p>
      </div>
      <div className="hidden text-right text-sm text-muted-foreground sm:block">
        {collection.description && <p>{documentsLabel(collection)}</p>}
        <p className="text-xs">Updated {timeAgo(collection.updated_at)}</p>
      </div>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            variant="ghost"
            size="icon"
            className="relative z-10"
            aria-label={`Options for ${collection.name}`}
          >
            <MoreHorizontal />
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
        description="The collection, its documents and its chats are deleted permanently."
        onConfirm={() =>
          remove.mutate(collection.id, {
            onSuccess: () => toast.success("Collection deleted"),
            onError: (e) => toast.error(e.message),
          })
        }
      />
    </li>
  );
}
