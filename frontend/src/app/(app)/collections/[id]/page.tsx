"use client";

import { FolderX, MoreHorizontal, Pencil, Trash2, UploadCloud } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useState } from "react";
import { toast } from "sonner";

import { AskBox } from "@/components/chat/ask-box";
import { ConversationList } from "@/components/chat/conversation-list";
import { CollectionFormDialog } from "@/components/collections/collection-form-dialog";
import { ConfirmDialog } from "@/components/confirm-dialog";
import { DocumentList } from "@/components/documents/document-list";
import { UploadDropzone, UploadQueue } from "@/components/documents/upload-dropzone";
import { EmptyState } from "@/components/empty-state";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Skeleton } from "@/components/ui/skeleton";
import { useCollection, useDeleteCollection, useUpdateCollection } from "@/hooks/use-collections";
import { useDocuments } from "@/hooks/use-documents";
import { useUploader } from "@/hooks/use-uploader";

export default function CollectionPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const router = useRouter();
  const { data: collection, isPending, error } = useCollection(id);
  const { data: documents } = useDocuments(id);
  const update = useUpdateCollection(id);
  const remove = useDeleteCollection();
  const { uploads, start, dismiss } = useUploader(id);
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [dragging, setDragging] = useState(false);

  const hasDocuments = (documents?.length ?? 0) > 0 || uploads.length > 0;
  const ready = documents?.some((d) => d.status === "ready") ?? false;

  if (error) {
    return (
      <div className="mx-auto w-full max-w-3xl p-6">
        <EmptyState
          icon={FolderX}
          title="This collection doesn't exist"
          description="It may have been deleted. Pick another one from the list."
          action={
            <Button asChild variant="outline">
              <Link href="/dashboard">See all collections</Link>
            </Button>
          }
        />
      </div>
    );
  }

  return (
    <div
      className="relative min-h-full"
      onDragOver={(e) => {
        if (e.dataTransfer.types.includes("Files")) {
          e.preventDefault();
          setDragging(true);
        }
      }}
      onDragLeave={(e) => {
        if (e.currentTarget === e.target || !e.currentTarget.contains(e.relatedTarget as Node))
          setDragging(false);
      }}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        if (e.dataTransfer.files.length) start(e.dataTransfer.files);
      }}
    >
      {dragging && (
        <div className="pointer-events-none absolute inset-3 z-20 flex flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-primary bg-background/90 text-lg font-medium">
          <UploadCloud className="size-10 text-primary" />
          Drop to add to {collection?.name ?? "this collection"}
        </div>
      )}

      <div className="mx-auto w-full max-w-3xl space-y-8 px-4 py-8 sm:px-8 sm:py-10">
        <header className="flex items-start justify-between gap-3">
          {isPending ? (
            <Skeleton className="h-9 w-64" />
          ) : (
            <div className="min-w-0">
              <h1 className="truncate text-3xl font-semibold tracking-tight">{collection.name}</h1>
              {collection.description && (
                <p className="mt-1 text-muted-foreground">{collection.description}</p>
              )}
            </div>
          )}
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" size="icon" aria-label="Collection options">
                <MoreHorizontal />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onSelect={() => setEditing(true)}>
                <Pencil /> Rename
              </DropdownMenuItem>
              <DropdownMenuItem variant="destructive" onSelect={() => setDeleting(true)}>
                <Trash2 /> Delete collection
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </header>

        {hasDocuments && <AskBox collectionId={id} ready={ready} />}

        <section aria-labelledby="documents-heading" className="space-y-3">
          <h2 id="documents-heading" className="text-lg font-semibold">
            Documents
          </h2>
          <UploadDropzone onFiles={start} large={!hasDocuments} />
          <UploadQueue uploads={uploads} onDismiss={dismiss} />
          <DocumentList collectionId={id} />
        </section>

        {hasDocuments && (
          <section id="chats" aria-labelledby="chats-heading" className="space-y-3">
            <h2 id="chats-heading" className="text-lg font-semibold">
              Chats
            </h2>
            <ConversationList collectionId={id} />
          </section>
        )}
      </div>

      {collection && (
        <>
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
              remove.mutate(id, {
                onSuccess: () => {
                  toast.success("Collection deleted");
                  router.push("/dashboard");
                },
                onError: (e) => toast.error(e.message),
              })
            }
          />
        </>
      )}
    </div>
  );
}
