"use client";

import { ChevronDown, Loader2, MessageSquarePlus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useCreateConversation } from "@/hooks/use-conversations";

import { ScopeDialog } from "./scope-dialog";

export function NewChatButton({
  collectionId,
  disabled,
  className,
}: {
  collectionId: string;
  disabled?: boolean;
  className?: string;
}) {
  const create = useCreateConversation();
  const router = useRouter();
  const [choosing, setChoosing] = useState(false);

  const start = (document_ids: string[] | null) =>
    create.mutate(
      { collection_id: collectionId, document_ids },
      {
        onSuccess: (c) => router.push(`/chat/${c.id}`),
        onError: (e) => toast.error(e.message),
      },
    );

  return (
    <div className={className}>
      <div className="flex">
        <Button
          className="flex-1 rounded-r-none"
          disabled={disabled || create.isPending}
          onClick={() => start(null)}
        >
          {create.isPending ? <Loader2 className="animate-spin" /> : <MessageSquarePlus />}
          New chat
        </Button>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button
              className="rounded-l-none border-l border-primary-foreground/20 px-2"
              disabled={disabled || create.isPending}
              aria-label="New chat options"
            >
              <ChevronDown />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuItem onSelect={() => setChoosing(true)}>
              Chat with selected documents…
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
      <ScopeDialog
        open={choosing}
        onOpenChange={setChoosing}
        collectionId={collectionId}
        initial={null}
        confirmLabel="Start chat"
        onConfirm={start}
      />
    </div>
  );
}
