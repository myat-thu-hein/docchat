"use client";

import { FileText, RotateCw, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/confirm-dialog";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useDeleteDocument, useDocuments, useRetryDocument } from "@/hooks/use-documents";
import { formatBytes, timeAgo } from "@/lib/format";
import type { DocumentItem } from "@/lib/types";

import { STATUS, StatusBadge } from "./status-badge";

function details(d: DocumentItem): string {
  const parts = [formatBytes(d.size_bytes)];
  if (d.page_count) parts.push(`${d.page_count} page${d.page_count === 1 ? "" : "s"}`);
  parts.push(`added ${timeAgo(d.created_at)}`);
  return parts.join(", ");
}

export function DocumentList({ collectionId }: { collectionId: string }) {
  const { data: documents, isPending } = useDocuments(collectionId);
  const remove = useDeleteDocument(collectionId);
  const retry = useRetryDocument(collectionId);
  const [pendingDelete, setPendingDelete] = useState<DocumentItem | null>(null);

  if (isPending) {
    return (
      <div className="space-y-2">
        <Skeleton className="h-16" />
        <Skeleton className="h-16" />
      </div>
    );
  }
  if (!documents?.length) return null;

  return (
    <>
      <ul className="divide-y rounded-xl border" aria-label="Documents">
        {documents.map((d) => (
          <li key={d.id} className="flex items-center gap-3 px-4 py-3">
            <FileText className="size-5 shrink-0 text-muted-foreground" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">{d.filename}</p>
              <p className="truncate text-xs text-muted-foreground">
                {d.status === "ready" ? details(d) : STATUS[d.status].hint}
              </p>
              {d.status === "failed" && d.error_message && (
                <p className="mt-1 text-xs text-destructive">{d.error_message}</p>
              )}
            </div>
            {d.status === "failed" ? (
              <Button
                size="sm"
                variant="outline"
                disabled={retry.isPending}
                onClick={() => retry.mutate(d.id, { onError: (e) => toast.error(e.message) })}
              >
                <RotateCw /> Retry
              </Button>
            ) : (
              <StatusBadge status={d.status} />
            )}
            <Button
              variant="ghost"
              size="icon"
              aria-label={`Delete ${d.filename}`}
              onClick={() => setPendingDelete(d)}
            >
              <Trash2 />
            </Button>
          </li>
        ))}
      </ul>
      <ConfirmDialog
        open={pendingDelete !== null}
        onOpenChange={(open) => !open && setPendingDelete(null)}
        title={`Delete "${pendingDelete?.filename}"?`}
        description="The file is removed from this collection. Earlier answers keep their text, but their citations to this file stop opening."
        onConfirm={() =>
          pendingDelete &&
          remove.mutate(pendingDelete.id, {
            onSuccess: () => toast.success("Document deleted"),
            onError: (e) => toast.error(e.message),
          })
        }
      />
    </>
  );
}
