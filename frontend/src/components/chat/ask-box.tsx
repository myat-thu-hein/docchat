"use client";

import { ArrowUp, Loader2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { useCreateConversation } from "@/hooks/use-conversations";

/** Ask straight from the collection page: creates a chat and sends the question in one step. */
export function AskBox({ collectionId, ready }: { collectionId: string; ready: boolean }) {
  const [question, setQuestion] = useState("");
  const create = useCreateConversation();
  const router = useRouter();

  function submit(event: React.FormEvent) {
    event.preventDefault();
    const q = question.trim();
    if (!q || !ready) return;
    create.mutate(
      { collection_id: collectionId },
      {
        onSuccess: (c) => router.push(`/chat/${c.id}?q=${encodeURIComponent(q)}`),
        onError: (e) => toast.error(e.message),
      },
    );
  }

  return (
    <form
      onSubmit={submit}
      className="flex items-center gap-2 rounded-xl border-2 border-primary/30 bg-background p-2 pl-4 shadow-sm focus-within:border-primary"
    >
      <input
        value={question}
        onChange={(e) => setQuestion(e.target.value)}
        disabled={!ready}
        maxLength={2000}
        aria-label="Ask a question about this collection"
        placeholder={
          ready
            ? "Ask a question, or type “take notes”…"
            : "Add a document to start asking questions"
        }
        className="min-w-0 flex-1 bg-transparent py-2 text-base outline-none placeholder:text-muted-foreground disabled:cursor-not-allowed"
      />
      <Button type="submit" disabled={!ready || !question.trim() || create.isPending}>
        {create.isPending ? <Loader2 className="animate-spin" /> : <ArrowUp />}
        Ask
      </Button>
    </form>
  );
}
