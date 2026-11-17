"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useRef, useState } from "react";

import { ApiError, apiRequest } from "@/lib/api";
import { readSSE } from "@/lib/sse";
import type { Citation, Conversation, Message } from "@/lib/types";

import { queryKeys } from "./query-keys";

export type StreamingAnswer = {
  /** "searching": looking through the documents; "writing": the model is answering. */
  phase: "searching" | "writing";
  content: string;
  sources: Citation[];
};

/**
 * Ask a question and stream the answer.
 *
 * The question appears instantly (optimistic update). Tokens accumulate in `streaming`
 * while they arrive; when the server sends `done`, the saved message replaces the draft.
 * If anything fails, the server removes the unanswered question (and refunds the daily
 * quota), so the UI removes it too and offers "Try again" with the same text.
 */
export function useChat(conversationId: string) {
  const queryClient = useQueryClient();
  const [streaming, setStreaming] = useState<StreamingAnswer | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [failedQuestion, setFailedQuestion] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  const messagesKey = queryKeys.messages(conversationId);

  const ask = useCallback(
    async (question: string) => {
      setError(null);
      setFailedQuestion(null);
      const optimistic: Message = {
        id: `temp-${Date.now()}`,
        role: "user",
        content: question,
        citations: [],
        created_at: new Date().toISOString(),
      };
      queryClient.setQueryData<Message[]>(messagesKey, (old) => [...(old ?? []), optimistic]);
      setStreaming({ phase: "searching", content: "", sources: [] });
      const controller = new AbortController();
      abortRef.current = controller;

      try {
        const response = await apiRequest(`/conversations/${conversationId}/ask`, {
          method: "POST",
          body: JSON.stringify({ question }),
          headers: { Accept: "text/event-stream" },
          signal: controller.signal,
        });
        for await (const { event, data } of readSSE(response)) {
          if (event === "sources") {
            const { citations } = data as { citations: Citation[] };
            setStreaming((s) => (s ? { ...s, phase: "writing", sources: citations } : s));
          } else if (event === "token") {
            const { text } = data as { text: string };
            setStreaming((s) => (s ? { ...s, content: s.content + text } : s));
          } else if (event === "done") {
            const { message, conversation } = data as {
              message: Message;
              conversation: Pick<Conversation, "id" | "title">;
            };
            queryClient.setQueryData<Message[]>(messagesKey, (old) => [...(old ?? []), message]);
            queryClient.setQueryData<Conversation>(queryKeys.conversation(conversationId), (old) =>
              old ? { ...old, title: conversation.title } : old,
            );
          } else if (event === "error") {
            const { code, message } = data as { code: string; message: string };
            throw new ApiError(500, code, message);
          }
        }
      } catch (err) {
        if (controller.signal.aborted) return;
        const apiError =
          err instanceof ApiError
            ? err
            : new ApiError(0, "stream_failed", "The connection dropped while answering.");
        setError(apiError);
        setFailedQuestion(question);
        queryClient.setQueryData<Message[]>(messagesKey, (old) =>
          old?.filter((m) => m.id !== optimistic.id),
        );
      } finally {
        setStreaming(null);
        abortRef.current = null;
        // Server state is the source of truth: real ids, new title, usage counts.
        queryClient.invalidateQueries({ queryKey: messagesKey });
        queryClient.invalidateQueries({ queryKey: ["conversations"] });
        queryClient.invalidateQueries({ queryKey: queryKeys.usage });
      }
    },
    [conversationId, messagesKey, queryClient],
  );

  const stop = useCallback(() => abortRef.current?.abort(), []);
  const retry = useCallback(() => failedQuestion && ask(failedQuestion), [ask, failedQuestion]);

  return { ask, stop, retry, streaming, isStreaming: streaming !== null, error, failedQuestion };
}
