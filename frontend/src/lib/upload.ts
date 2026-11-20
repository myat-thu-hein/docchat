import { API_URL, ApiError } from "@/lib/api";
import type { DocumentItem } from "@/lib/types";

export const ACCEPTED_EXTENSIONS = [".pdf", ".docx", ".txt", ".md"];
export const MAX_UPLOAD_MB = 20;

/** Client-side check before uploading (the server checks again). */
export function validateFile(file: File): string | null {
  const ext = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
  if (!ACCEPTED_EXTENSIONS.includes(ext)) return `${file.name}: only PDF, DOCX, TXT and MD files.`;
  if (file.size === 0) return `${file.name} is empty.`;
  if (file.size > MAX_UPLOAD_MB * 1024 * 1024)
    return `${file.name} is ${(file.size / 1048576).toFixed(1)} MB (limit ${MAX_UPLOAD_MB} MB).`;
  return null;
}

/**
 * Upload with progress. fetch() can't report upload progress, XMLHttpRequest can.
 */
export function uploadDocument(
  collectionId: string,
  file: File,
  onProgress: (percent: number) => void,
): Promise<DocumentItem> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_URL}/collections/${collectionId}/documents`);
    xhr.withCredentials = true;
    xhr.setRequestHeader("X-Requested-With", "XMLHttpRequest");
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onload = () => {
      let body: unknown = null;
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        /* non-JSON error page */
      }
      if (xhr.status >= 200 && xhr.status < 300) return resolve(body as DocumentItem);
      const error = (body as { error?: { code?: string; message?: string } } | null)?.error;
      reject(
        new ApiError(
          xhr.status,
          error?.code ?? "upload_failed",
          error?.message ??
            (xhr.status === 413
              ? "File is too large."
              : [502, 503, 504].includes(xhr.status)
                ? "The server stopped responding during the upload. Wait a moment, then retry."
                : `Upload failed (${xhr.status})`),
        ),
      );
    };
    xhr.onerror = () => reject(new ApiError(0, "network_error", "Upload failed: network error."));
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}
