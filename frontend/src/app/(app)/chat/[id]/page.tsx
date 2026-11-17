"use client";

import { Files, MessageSquareX } from "lucide-react";
import Link from "next/link";
import { Suspense, use, useState } from "react";
import { toast } from "sonner";

import { ChatPanel } from "@/components/chat/chat-panel";
import { ScopeDialog } from "@/components/chat/scope-dialog";
import { EmptyState } from "@/components/empty-state";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { DocumentViewer, type ViewerTarget } from "@/components/viewer/document-viewer";
import { useCollection } from "@/hooks/use-collections";
import { useConversation, useUpdateConversation } from "@/hooks/use-conversations";
import { useDocuments } from "@/hooks/use-documents";
import type { Citation } from "@/lib/types";
import { cn } from "@/lib/utils";

export default function ChatPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { data: conversation, error } = useConversation(id);
  const collectionId = conversation?.collection_id ?? "";
  const { data: collection } = useCollection(collectionId);
  const { data: documents } = useDocuments(collectionId);
  const update = useUpdateConversation();
  const [viewer, setViewer] = useState<ViewerTarget | null>(null);
  const [scopeOpen, setScopeOpen] = useState(false);
  // On small screens chat and viewer share the screen: show one at a time.
  const [mobileView, setMobileView] = useState<"chat" | "viewer">("chat");

  function openCitation(c: Citation) {
    const exists = documents?.some((d) => d.id === c.document_id) ?? true;
    if (!exists) return toast.error(`"${c.filename}" was deleted, so this source can't be opened.`);
    setViewer({
      documentId: c.document_id,
      filename: c.filename,
      page: c.page_number,
      citedPage: c.page_number,
      highlight: c.content,
      chunkId: c.chunk_id,
    });
    setMobileView("viewer");
  }

  if (error) {
    return (
      <div className="mx-auto w-full max-w-3xl p-6">
        <EmptyState
          icon={MessageSquareX}
          title="This chat doesn't exist"
          description="It may have been deleted. Start a new one from a collection."
          action={
            <Button asChild variant="outline">
              <Link href="/dashboard">See all collections</Link>
            </Button>
          }
        />
      </div>
    );
  }

  const ready = documents?.filter((d) => d.status === "ready") ?? [];
  const scoped = conversation?.document_ids;
  const scopeLabel =
    scoped == null
      ? ready.length === 1
        ? ready[0].filename
        : `all ${ready.length || ""} documents`.replace("  ", " ")
      : scoped.length === 1
        ? (documents?.find((d) => d.id === scoped[0])?.filename ?? "1 document")
        : `${scoped.length} documents`;

  return (
    <div className="flex h-full min-h-0">
      <section
        className={cn(
          "flex min-w-0 flex-1 flex-col",
          viewer && mobileView === "viewer" && "hidden lg:flex",
        )}
      >
        <div className="flex items-center gap-3 border-b px-4 py-2.5">
          <div className="min-w-0 flex-1">
            {conversation ? (
              <h1 className="truncate font-semibold">{conversation.title}</h1>
            ) : (
              <Skeleton className="h-5 w-48" />
            )}
            {collection && (
              <Link
                href={`/collections/${collection.id}`}
                className="block truncate text-xs text-muted-foreground hover:text-foreground"
              >
                in {collection.name}
              </Link>
            )}
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setScopeOpen(true)}
            disabled={!conversation}
            title="Choose which documents answers come from"
          >
            <Files />{" "}
            <span className="max-w-40 truncate">
              {scoped == null ? "All documents" : scopeLabel}
            </span>
          </Button>
          {viewer && (
            <Button
              variant="outline"
              size="sm"
              className="lg:hidden"
              onClick={() => setMobileView("viewer")}
            >
              Source
            </Button>
          )}
        </div>
        <div className="min-h-0 flex-1">
          <Suspense>
            <ChatPanel
              conversationId={id}
              onCite={openCitation}
              activeChunkId={viewer?.chunkId}
              scopeLabel={scopeLabel}
            />
          </Suspense>
        </div>
      </section>

      {viewer && (
        <aside
          className={cn(
            "min-w-0 flex-1 border-l lg:max-w-[50%]",
            mobileView === "chat" && "hidden lg:block",
          )}
        >
          <DocumentViewer
            key={viewer.documentId}
            target={viewer}
            onPageChange={(page) => setViewer((v) => (v ? { ...v, page } : v))}
            onBack={() => setMobileView("chat")}
            onClose={() => {
              setViewer(null);
              setMobileView("chat");
            }}
          />
        </aside>
      )}

      {conversation && (
        <ScopeDialog
          open={scopeOpen}
          onOpenChange={setScopeOpen}
          collectionId={collectionId}
          initial={conversation.document_ids}
          confirmLabel="Save"
          onConfirm={(document_ids) =>
            update.mutate(
              { id, document_ids },
              {
                onSuccess: () => toast.success("Answers will now come from your selection"),
                onError: (e) => toast.error(e.message),
              },
            )
          }
        />
      )}
    </div>
  );
}
