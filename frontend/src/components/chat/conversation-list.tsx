"use client";

import { MessageSquare, MoreVertical, Pencil, Trash2 } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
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
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useConversations,
  useDeleteConversation,
  useUpdateConversation,
} from "@/hooks/use-conversations";
import { timeAgo } from "@/lib/format";
import type { Conversation } from "@/lib/types";
import { cn } from "@/lib/utils";

function ConversationRow({
  conversation,
  active,
}: {
  conversation: Conversation;
  active: boolean;
}) {
  const [renaming, setRenaming] = useState(false);
  const [title, setTitle] = useState(conversation.title);
  const [deleting, setDeleting] = useState(false);
  const update = useUpdateConversation();
  const remove = useDeleteConversation();
  const router = useRouter();

  function saveTitle() {
    setRenaming(false);
    const next = title.trim();
    if (!next || next === conversation.title) return setTitle(conversation.title);
    update.mutate({ id: conversation.id, title: next }, { onError: (e) => toast.error(e.message) });
  }

  return (
    <li
      className={cn(
        "group flex items-center gap-1 rounded-md pr-1 hover:bg-accent",
        active && "bg-accent",
      )}
    >
      {renaming ? (
        <Input
          autoFocus
          aria-label="Conversation title"
          className="m-1 h-8"
          value={title}
          maxLength={200}
          onChange={(e) => setTitle(e.target.value)}
          onBlur={saveTitle}
          onKeyDown={(e) => {
            if (e.key === "Enter") saveTitle();
            if (e.key === "Escape") {
              setTitle(conversation.title);
              setRenaming(false);
            }
          }}
        />
      ) : (
        <Link href={`/chat/${conversation.id}`} className="min-w-0 flex-1 px-3 py-2">
          <p className="truncate text-sm">{conversation.title}</p>
          <p className="text-xs text-muted-foreground">{timeAgo(conversation.updated_at)}</p>
        </Link>
      )}
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            variant="ghost"
            size="icon"
            className="size-8 shrink-0"
            aria-label={`Actions for ${conversation.title}`}
          >
            <MoreVertical />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem onSelect={() => setRenaming(true)}>
            <Pencil /> Rename
          </DropdownMenuItem>
          <DropdownMenuItem variant="destructive" onSelect={() => setDeleting(true)}>
            <Trash2 /> Delete
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <ConfirmDialog
        open={deleting}
        onOpenChange={setDeleting}
        title="Delete this conversation?"
        description="Its messages are permanently deleted."
        onConfirm={() =>
          remove.mutate(conversation, {
            onSuccess: () => {
              toast.success("Conversation deleted");
              if (active) router.push(`/collections/${conversation.collection_id}`);
            },
            onError: (e) => toast.error(e.message),
          })
        }
      />
    </li>
  );
}

export function ConversationList({
  collectionId,
  activeId,
}: {
  collectionId: string;
  activeId?: string;
}) {
  const { data: conversations, isPending } = useConversations(collectionId);
  if (isPending) {
    return (
      <div className="space-y-2">
        {Array.from({ length: 3 }, (_, i) => (
          <Skeleton key={i} className="h-12" />
        ))}
      </div>
    );
  }
  if (!conversations?.length) {
    return (
      <p className="flex items-center gap-2 py-2 text-sm text-muted-foreground">
        <MessageSquare className="size-4" /> No chats yet. Ask a question above to start one.
      </p>
    );
  }
  return (
    <ul className="space-y-1" aria-label="Conversations">
      {conversations.map((c) => (
        <ConversationRow key={c.id} conversation={c} active={c.id === activeId} />
      ))}
    </ul>
  );
}
