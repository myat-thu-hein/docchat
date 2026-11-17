"use client";

import { AlertCircle, RotateCw } from "lucide-react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useChat } from "@/hooks/use-chat";
import { useMessages } from "@/hooks/use-conversations";
import type { Citation } from "@/lib/types";

import { ChatInput } from "./chat-input";
import { MessageBubble } from "./message-bubble";

const SUGGESTIONS = [
  "Take notes on these documents",
  "Summarize the key points",
  "What are the most important dates and numbers?",
];

export function ChatPanel({
  conversationId,
  onCite,
  activeChunkId,
  scopeLabel,
}: {
  conversationId: string;
  onCite: (citation: Citation) => void;
  activeChunkId?: string;
  /** e.g. "2 documents": used in the "Searching…" status. */
  scopeLabel: string;
}) {
  const { data: messages, isPending } = useMessages(conversationId);
  const { ask, stop, retry, streaming, isStreaming, error, failedQuestion } =
    useChat(conversationId);
  const bottomRef = useRef<HTMLDivElement>(null);
  const searchParams = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const autoSent = useRef(false);

  // A question typed on the collection page arrives as ?q=...: send it once.
  useEffect(() => {
    const q = searchParams.get("q");
    if (!q || autoSent.current || isPending) return;
    autoSent.current = true;
    router.replace(pathname);
    void ask(q);
  }, [searchParams, isPending, ask, router, pathname]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "end" });
  }, [messages?.length, streaming?.content, streaming?.phase]);

  const limitReached = error?.code === "limit_exceeded";
  const status =
    streaming?.phase === "writing"
      ? streaming.sources.length
        ? `Writing an answer from ${streaming.sources.length} passage${streaming.sources.length === 1 ? "" : "s"}…`
        : "Checking the documents…"
      : `Searching ${scopeLabel}…`;

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 overflow-y-auto">
        <div className="mx-auto w-full max-w-3xl space-y-8 px-4 py-8 sm:px-6">
          {isPending && (
            <div className="space-y-4">
              <Skeleton className="ml-auto h-10 w-2/3" />
              <Skeleton className="h-24 w-full" />
            </div>
          )}
          {messages?.length === 0 && !isStreaming && !error && (
            <div className="py-10">
              <h2 className="text-2xl font-semibold tracking-tight">What do you want to know?</h2>
              <p className="mt-1 text-muted-foreground">
                Ask about {scopeLabel}. Every answer cites its sources, and you can open each one.
              </p>
              <div className="mt-6 flex flex-wrap gap-2">
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => void ask(s)}
                    className="rounded-full border px-4 py-2 text-sm transition-colors hover:border-primary hover:bg-accent"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}
          {messages?.map((m) => (
            <MessageBubble key={m.id} message={m} onCite={onCite} activeChunkId={activeChunkId} />
          ))}
          {streaming && (
            <MessageBubble
              streaming
              status={status}
              message={{
                role: "assistant",
                content: streaming.content,
                citations: streaming.sources,
              }}
              onCite={onCite}
            />
          )}
          {error && !isStreaming && (
            <div
              role="alert"
              className="space-y-3 rounded-lg border border-destructive/40 bg-destructive/5 p-4"
            >
              <p className="flex items-start gap-2 text-sm text-destructive">
                <AlertCircle className="mt-0.5 size-4 shrink-0" />
                {error.message}
              </p>
              {failedQuestion && !limitReached && (
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <Button size="sm" onClick={() => void retry()}>
                    <RotateCw /> Try again
                  </Button>
                  <span className="truncate text-muted-foreground">“{failedQuestion}”</span>
                </div>
              )}
            </div>
          )}
          <div ref={bottomRef} />
        </div>
      </div>
      <div className="border-t bg-background p-3 sm:p-4">
        <div className="mx-auto max-w-3xl">
          <ChatInput
            onSend={(q) => void ask(q)}
            onStop={stop}
            isStreaming={isStreaming}
            disabled={limitReached}
            placeholder={
              limitReached
                ? "You've used today's questions. They reset at midnight UTC."
                : undefined
            }
          />
          <p className="mt-2 text-center text-xs text-muted-foreground">
            Answers come only from your documents and can still be wrong. Check the highlighted
            sources.
          </p>
        </div>
      </div>
    </div>
  );
}
