"use client";

import { RotateCw, UploadCloud, X } from "lucide-react";
import { useRef } from "react";

import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import type { Upload } from "@/hooks/use-uploader";
import { ACCEPTED_EXTENSIONS, MAX_UPLOAD_MB } from "@/lib/upload";
import { cn } from "@/lib/utils";

/** Click-to-browse area. Dragging files anywhere on the page also works (see the page). */
export function UploadDropzone({
  onFiles,
  large = false,
}: {
  onFiles: (files: FileList) => void;
  large?: boolean;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  return (
    <button
      type="button"
      onClick={() => inputRef.current?.click()}
      className={cn(
        "flex w-full items-center gap-4 rounded-xl border-2 border-dashed text-left transition-colors outline-none hover:border-primary hover:bg-accent/60 focus-visible:ring-[3px] focus-visible:ring-ring/50",
        large ? "flex-col justify-center px-6 py-12 text-center" : "px-4 py-3",
      )}
    >
      <UploadCloud className={cn("shrink-0 text-primary", large ? "size-10" : "size-6")} />
      <span>
        <span className="block font-medium">
          {large ? "Add your first documents" : "Add documents"}
        </span>
        <span className="block text-sm text-muted-foreground">
          Drop files here or click to choose. PDF, Word, text or Markdown, up to {MAX_UPLOAD_MB} MB
          each.
        </span>
      </span>
      <input
        ref={inputRef}
        type="file"
        multiple
        hidden
        accept={ACCEPTED_EXTENSIONS.join(",")}
        data-testid="file-input"
        onChange={(e) => {
          if (e.target.files) onFiles(e.target.files);
          e.target.value = "";
        }}
      />
    </button>
  );
}

export function UploadQueue({
  uploads,
  onRetry,
  onDismiss,
}: {
  uploads: Upload[];
  onRetry: (id: string) => void;
  onDismiss: (id: string) => void;
}) {
  if (uploads.length === 0) return null;
  return (
    <ul className="space-y-2" aria-label="Uploads in progress">
      {uploads.map((u) => (
        <li key={u.id} className="flex items-center gap-3 rounded-lg border px-4 py-3 text-sm">
          <div className="min-w-0 flex-1 space-y-1.5">
            <div className="flex justify-between gap-2">
              <span className="truncate font-medium">{u.name}</span>
              <span
                className={cn(
                  "shrink-0 text-xs",
                  u.error ? "text-destructive" : "text-muted-foreground",
                )}
              >
                {u.error
                  ? "Upload failed"
                  : u.progress < 100
                    ? `Uploading ${u.progress}%`
                    : "Uploaded, starting…"}
              </span>
            </div>
            {u.error ? (
              <p className="text-xs text-destructive">{u.error}</p>
            ) : (
              <Progress value={u.progress} aria-label={`Uploading ${u.name}`} />
            )}
          </div>
          {u.error && (
            <>
              <Button size="sm" variant="outline" onClick={() => onRetry(u.id)}>
                <RotateCw /> Retry
              </Button>
              <Button
                variant="ghost"
                size="icon"
                aria-label="Dismiss"
                onClick={() => onDismiss(u.id)}
              >
                <X />
              </Button>
            </>
          )}
        </li>
      ))}
    </ul>
  );
}
