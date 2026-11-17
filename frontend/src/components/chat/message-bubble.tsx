"use client";

import { Check, Copy, FileText } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import type { Citation, Message } from "@/lib/types";
import { cn } from "@/lib/utils";

import { MarkdownAnswer } from "./markdown-answer";

export function SourceList({
  citations,
  onCite,
  activeChunkId,
}: {
  citations: Citation[];
  onCite: (c: Citation) => void;
  activeChunkId?: string;
}) {
  if (citations.length === 0) return null;
  return (
    <div className="mt-3 flex flex-wrap gap-1.5" aria-label="Sources">
      {citations.map((c) => (
        <button
          key={c.chunk_id}
          type="button"
          onClick={() => onCite(c)}
          aria-label={`Open source ${c.index}: ${c.filename}, page ${c.page_number}`}
          className={cn(
            "flex max-w-full items-center gap-1.5 rounded-md border bg-background py-1 pr-2 pl-1 text-xs text-muted-foreground transition-colors hover:border-foreground/40 hover:text-foreground",
            activeChunkId === c.chunk_id && "border-foreground/50 text-foreground",
          )}
        >
          <span className="rounded-sm bg-highlight px-1.5 font-bold text-highlight-ink">
            {c.index}
          </span>
          <FileText className="size-3 shrink-0" />
          <span className="truncate">{c.filename}</span>
          <span className="shrink-0">page {c.page_number}</span>
        </button>
      ))}
    </div>
  );
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Button
      variant="ghost"
      size="sm"
      className="h-7 px-2 text-xs text-muted-foreground"
      onClick={async () => {
        await navigator.clipboard.writeText(text);
        setCopied(true);
        setTimeout(() => setCopied(false), 1500);
      }}
    >
      {copied ? <Check /> : <Copy />} {copied ? "Copied" : "Copy"}
    </Button>
  );
}

export function MessageBubble({
  message,
  onCite,
  activeChunkId,
  streaming = false,
  status,
}: {
  message: Pick<Message, "role" | "content" | "citations">;
  onCite: (c: Citation) => void;
  activeChunkId?: string;
  streaming?: boolean;
  /** Shown while waiting for the first words of the answer. */
  status?: string;
}) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-primary px-4 py-2.5 whitespace-pre-wrap text-primary-foreground">
          {message.content}
        </div>
      </div>
    );
  }
  return (
    <div className="max-w-[46rem]" aria-live={streaming ? "polite" : undefined}>
      {message.content ? (
        <MarkdownAnswer content={message.content} citations={message.citations} onCite={onCite} />
      ) : (
        <div
          className="flex items-center gap-2 py-1 text-sm text-muted-foreground"
          aria-label="Working"
        >
          <span className="relative flex size-2">
            <span className="absolute inline-flex size-full animate-ping rounded-full bg-primary/60" />
            <span className="relative inline-flex size-2 rounded-full bg-primary" />
          </span>
          {status}
        </div>
      )}
      {!streaming && (
        <>
          <SourceList citations={message.citations} onCite={onCite} activeChunkId={activeChunkId} />
          <div className="mt-1 -ml-2">
            <CopyButton text={message.content} />
          </div>
        </>
      )}
    </div>
  );
}
