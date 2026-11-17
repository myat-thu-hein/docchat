"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { Collection } from "@/lib/types";

import { queryKeys } from "./query-keys";

export function useCollections() {
  return useQuery({
    queryKey: queryKeys.collections,
    queryFn: () => api.get<Collection[]>("/collections"),
  });
}

export function useCollection(id: string) {
  return useQuery({
    queryKey: queryKeys.collection(id),
    queryFn: () => api.get<Collection>(`/collections/${id}`),
    enabled: !!id,
  });
}

type CollectionInput = { name: string; description?: string | null };

export function useCreateCollection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CollectionInput) => api.post<Collection>("/collections", input),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.collections }),
  });
}

export function useUpdateCollection(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CollectionInput) => api.patch<Collection>(`/collections/${id}`, input),
    onSuccess: (collection) => {
      queryClient.setQueryData(queryKeys.collection(id), collection);
      queryClient.invalidateQueries({ queryKey: queryKeys.collections, exact: true });
    },
  });
}

export function useDeleteCollection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.delete(`/collections/${id}`),
    onSuccess: (_, id) => {
      queryClient.setQueryData<Collection[]>(queryKeys.collections, (old) =>
        old?.filter((c) => c.id !== id),
      );
      queryClient.removeQueries({ queryKey: queryKeys.collection(id) });
    },
  });
}
