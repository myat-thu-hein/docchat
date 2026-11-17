"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { toast } from "sonner";

import { api } from "@/lib/api";
import type { DocumentItem, PageText } from "@/lib/types";

import { queryKeys } from "./query-keys";

export const isProcessing = (d: DocumentItem) => d.status !== "ready" && d.status !== "failed";

/** Documents of a collection; polls every 2 s while any document is still processing. */
export function useDocuments(collectionId: string) {
  const queryClient = useQueryClient();
  return useQuery({
    queryKey: queryKeys.documents(collectionId),
    queryFn: async () => {
      const previous = queryClient.getQueryData<DocumentItem[]>(queryKeys.documents(collectionId));
      const docs = await api.get<DocumentItem[]>(`/collections/${collectionId}/documents`);
      // Tell the user when a file they were waiting for finishes (or fails).
      for (const doc of docs) {
        if (!previous) break; // first load: nothing changed yet
        const before = previous.find((d) => d.id === doc.id);
        // Announce files that were processing, or that are brand new (fast to process).
        if (before && !isProcessing(before)) continue;
        if (doc.status === "ready")
          toast.success(`${doc.filename} is ready. You can ask about it now.`);
        if (doc.status === "failed") toast.error(`${doc.filename} couldn't be processed.`);
      }
      // Keep the collection's ready count fresh as documents finish.
      queryClient.invalidateQueries({ queryKey: queryKeys.collection(collectionId), exact: true });
      return docs;
    },
    refetchInterval: (query) => (query.state.data?.some(isProcessing) ? 2000 : false),
    enabled: !!collectionId,
  });
}

export function useDeleteDocument(collectionId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.delete(`/documents/${id}`),
    onSuccess: (_, id) => {
      queryClient.setQueryData<DocumentItem[]>(queryKeys.documents(collectionId), (old) =>
        old?.filter((d) => d.id !== id),
      );
      queryClient.invalidateQueries({ queryKey: queryKeys.collections });
    },
  });
}

export function useRetryDocument(collectionId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.post<DocumentItem>(`/documents/${id}/retry`),
    onSuccess: (doc) =>
      queryClient.setQueryData<DocumentItem[]>(queryKeys.documents(collectionId), (old) =>
        old?.map((d) => (d.id === doc.id ? doc : d)),
      ),
  });
}

export function usePageText(documentId: string, page: number, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.pageText(documentId, page),
    queryFn: () => api.get<PageText>(`/documents/${documentId}/pages?page=${page}`),
    enabled,
    staleTime: Infinity,
  });
}
