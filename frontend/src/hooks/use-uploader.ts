"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useCallback, useState } from "react";
import { toast } from "sonner";

import { uploadDocument, validateFile } from "@/lib/upload";

import { queryKeys } from "./query-keys";

export type Upload = { id: string; name: string; progress: number; error?: string };

/** Uploads files one by one with progress; finished files then show up in the document list. */
export function useUploader(collectionId: string) {
  const queryClient = useQueryClient();
  const [uploads, setUploads] = useState<Upload[]>([]);

  const patch = (id: string, change: Partial<Upload>) =>
    setUploads((list) => list.map((u) => (u.id === id ? { ...u, ...change } : u)));

  const start = useCallback(
    (files: FileList | File[]) => {
      for (const file of Array.from(files)) {
        const problem = validateFile(file);
        if (problem) {
          toast.error(problem);
          continue;
        }
        const id = crypto.randomUUID();
        setUploads((list) => [...list, { id, name: file.name, progress: 0 }]);
        uploadDocument(collectionId, file, (progress) => patch(id, { progress }))
          .then(() => {
            setUploads((list) => list.filter((u) => u.id !== id));
            queryClient.invalidateQueries({ queryKey: queryKeys.documents(collectionId) });
            queryClient.invalidateQueries({ queryKey: queryKeys.collections });
            queryClient.invalidateQueries({ queryKey: queryKeys.usage });
          })
          .catch((error: Error) => patch(id, { error: error.message }));
      }
    },
    [collectionId, queryClient],
  );

  const dismiss = (id: string) => setUploads((list) => list.filter((u) => u.id !== id));

  return { uploads, start, dismiss };
}
