"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { Conversation, Message } from "@/lib/types";

import { queryKeys } from "./query-keys";

export function useConversations(collectionId: string) {
  return useQuery({
    queryKey: queryKeys.conversations(collectionId),
    queryFn: () => api.get<Conversation[]>(`/conversations?collection_id=${collectionId}`),
    enabled: !!collectionId,
  });
}

export function useConversation(id: string) {
  return useQuery({
    queryKey: queryKeys.conversation(id),
    queryFn: () => api.get<Conversation>(`/conversations/${id}`),
    enabled: !!id,
  });
}

export function useMessages(conversationId: string) {
  return useQuery({
    queryKey: queryKeys.messages(conversationId),
    queryFn: () => api.get<Message[]>(`/conversations/${conversationId}/messages`),
  });
}

export function useCreateConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { collection_id: string; document_ids?: string[] | null }) =>
      api.post<Conversation>("/conversations", input),
    onSuccess: (conversation) => {
      queryClient.setQueryData(queryKeys.conversation(conversation.id), conversation);
      queryClient.setQueryData(queryKeys.messages(conversation.id), []);
      queryClient.invalidateQueries({
        queryKey: queryKeys.conversations(conversation.collection_id),
      });
    },
  });
}

export function useUpdateConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      ...input
    }: {
      id: string;
      title?: string;
      document_ids?: string[] | null;
    }) => api.patch<Conversation>(`/conversations/${id}`, input),
    onSuccess: (conversation) => {
      queryClient.setQueryData(queryKeys.conversation(conversation.id), conversation);
      queryClient.invalidateQueries({
        queryKey: queryKeys.conversations(conversation.collection_id),
      });
    },
  });
}

export function useDeleteConversation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (conversation: Conversation) => api.delete(`/conversations/${conversation.id}`),
    onSuccess: (_, conversation) => {
      queryClient.setQueryData<Conversation[]>(
        queryKeys.conversations(conversation.collection_id),
        (old) => old?.filter((c) => c.id !== conversation.id),
      );
      queryClient.removeQueries({ queryKey: queryKeys.conversation(conversation.id) });
    },
  });
}
