"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useRef, useState } from "react";
import { toast } from "sonner";

import { uploadDocument, validateFile } from "@/lib/upload";

import { queryKeys } from "./query-keys";

export type Upload = { id: string; name: string; progress: number; error?: string };

/** Uploads files one by one with progress; finished files then show up in the document list. */
export function useUploader(collectionId: string) {
  const queryClient = useQueryClient();
  const [uploads, setUploads] = useState<Upload[]>([]);
  // Keep each File so a failed upload can be retried without choosing it again.
  const files = useRef(new Map<string, File>());

  const patch = (id: string, change: Partial<Upload>) =>
    setUploads((list) => list.map((u) => (u.id === id ? { ...u, ...change } : u)));

  const send = useCallback(
    (id: string, file: File) => {
      uploadDocument(collectionId, file, (progress) => patch(id, { progress }))
        .then(() => {
          files.current.delete(id);
          setUploads((list) => list.filter((u) => u.id !== id));
          queryClient.invalidateQueries({ queryKey: queryKeys.documents(collectionId) });
          queryClient.invalidateQueries({ queryKey: queryKeys.collections });
          queryClient.invalidateQueries({ queryKey: queryKeys.usage });
        })
        .catch((error: Error) => patch(id, { error: error.message }));
    },
    [collectionId, queryClient],
  );

  const start = useCallback(
    (picked: FileList | File[]) => {
      for (const file of Array.from(picked)) {
        const problem = validateFile(file);
        if (problem) {
          toast.error(problem);
          continue;
        }
        const id = crypto.randomUUID();
        files.current.set(id, file);
        setUploads((list) => [...list, { id, name: file.name, progress: 0 }]);
        send(id, file);
      }
    },
    [send],
  );

  const retry = (id: string) => {
    const file = files.current.get(id);
    if (!file) return;
    patch(id, { progress: 0, error: undefined });
    send(id, file);
  };

  const dismiss = (id: string) => {
    files.current.delete(id);
    setUploads((list) => list.filter((u) => u.id !== id));
  };

  return { uploads, start, retry, dismiss };
}
