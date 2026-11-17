"use client";

import { FolderOpen, FolderPlus, MessageSquare, Plus, Settings } from "lucide-react";
import Link from "next/link";
import { useParams, usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { CollectionFormDialog } from "@/components/collections/collection-form-dialog";
import { Logo } from "@/components/logo";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useMe } from "@/hooks/use-auth";
import { useActiveCollectionId } from "@/hooks/use-active-collection";
import { useCollections, useCreateCollection } from "@/hooks/use-collections";
import { useConversations, useCreateConversation } from "@/hooks/use-conversations";
import { cn } from "@/lib/utils";

import { UserMenu } from "./user-menu";

const MAX_CHATS = 8;

function CollectionChats({
  collectionId,
  onNavigate,
}: {
  collectionId: string;
  onNavigate?: () => void;
}) {
  const { data: chats, isPending } = useConversations(collectionId);
  const params = useParams<{ id?: string }>();
  const pathname = usePathname();
  const router = useRouter();
  const create = useCreateConversation();

  return (
    <div className="mt-1 mb-2 ml-3 border-l pl-2">
      <button
        type="button"
        disabled={create.isPending}
        onClick={() =>
          create.mutate(
            { collection_id: collectionId },
            {
              onSuccess: (c) => {
                onNavigate?.();
                router.push(`/chat/${c.id}`);
              },
              onError: (e) => toast.error(e.message),
            },
          )
        }
        className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-sm text-primary hover:bg-accent disabled:opacity-60"
      >
        <Plus className="size-4" /> New chat
      </button>
      {isPending && <Skeleton className="mx-2 my-1 h-5" />}
      {chats?.slice(0, MAX_CHATS).map((chat) => {
        const active = pathname.startsWith("/chat/") && params.id === chat.id;
        return (
          <Link
            key={chat.id}
            href={`/chat/${chat.id}`}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex items-center gap-2 rounded-md px-2 py-1.5 text-sm text-muted-foreground hover:bg-accent hover:text-foreground",
              active && "bg-accent font-medium text-foreground",
            )}
          >
            <MessageSquare className="size-3.5 shrink-0" />
            <span className="truncate">{chat.title}</span>
          </Link>
        );
      })}
      {chats && chats.length > MAX_CHATS && (
        <Link
          href={`/collections/${collectionId}#chats`}
          onClick={onNavigate}
          className="block px-2 py-1 text-xs text-muted-foreground hover:text-foreground"
        >
          All {chats.length} chats
        </Link>
      )}
    </div>
  );
}

/** Left navigation: collections, the open collection's chats, settings and account. */
export function AppSidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { data: user } = useMe();
  const { data: collections, isPending } = useCollections();
  const activeId = useActiveCollectionId();
  const pathname = usePathname();
  const router = useRouter();
  const create = useCreateCollection();
  const [creating, setCreating] = useState(false);

  return (
    <div className="flex h-full flex-col gap-4 bg-surface p-3">
      <div className="flex items-center justify-between px-2 pt-1">
        <Logo href="/dashboard" />
      </div>

      <Button
        variant="outline"
        className="justify-start bg-background"
        onClick={() => setCreating(true)}
      >
        <FolderPlus /> New collection
      </Button>

      <nav aria-label="Collections" className="min-h-0 flex-1 overflow-y-auto">
        <Link
          href="/dashboard"
          onClick={onNavigate}
          className={cn(
            "mb-1 flex items-center gap-2 rounded-md px-2 py-1.5 text-sm font-medium text-muted-foreground hover:bg-accent hover:text-foreground",
            pathname === "/dashboard" && "bg-accent text-foreground",
          )}
        >
          All collections
        </Link>
        {isPending && (
          <div className="space-y-2 px-2 pt-2">
            <Skeleton className="h-6" />
            <Skeleton className="h-6" />
          </div>
        )}
        {collections?.map((c) => {
          const open = c.id === activeId;
          return (
            <div key={c.id}>
              <Link
                href={`/collections/${c.id}`}
                onClick={onNavigate}
                aria-current={pathname === `/collections/${c.id}` ? "page" : undefined}
                className={cn(
                  "flex items-center gap-2 rounded-md px-2 py-1.5 text-sm hover:bg-accent",
                  open && "font-semibold",
                  pathname === `/collections/${c.id}` && "bg-accent",
                )}
              >
                <FolderOpen
                  className={cn("size-4 shrink-0", open ? "text-primary" : "text-muted-foreground")}
                />
                <span className="min-w-0 flex-1 truncate">{c.name}</span>
                <span className="text-xs font-normal text-muted-foreground tabular-nums">
                  {c.document_count}
                </span>
              </Link>
              {open && <CollectionChats collectionId={c.id} onNavigate={onNavigate} />}
            </div>
          );
        })}
      </nav>

      <div className="space-y-1 border-t pt-3">
        <Link
          href="/settings"
          onClick={onNavigate}
          className={cn(
            "flex items-center gap-2 rounded-md px-2 py-1.5 text-sm text-muted-foreground hover:bg-accent hover:text-foreground",
            pathname === "/settings" && "bg-accent text-foreground",
          )}
        >
          <Settings className="size-4" /> Settings and usage
        </Link>
        <div className="flex items-center gap-2 px-1">
          {user && <UserMenu user={user} />}
          <div className="min-w-0 flex-1 text-sm">
            <p className="truncate font-medium">{user?.full_name ?? "Account"}</p>
            <p className="truncate text-xs text-muted-foreground">
              {user?.is_demo ? "Demo account" : user?.email}
            </p>
          </div>
          <ThemeToggle />
        </div>
      </div>

      <CollectionFormDialog
        open={creating}
        onOpenChange={setCreating}
        onSubmit={async (values) => {
          const collection = await create.mutateAsync(values);
          onNavigate?.();
          router.push(`/collections/${collection.id}`);
        }}
      />
    </div>
  );
}
