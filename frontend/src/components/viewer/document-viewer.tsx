"use client";

import { ArrowLeft, FileText, X } from "lucide-react";
import dynamic from "next/dynamic";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

import { TextViewer } from "./text-viewer";

// pdf.js needs browser APIs, so it's only loaded on the client.
const PdfViewer = dynamic(() => import("./pdf-viewer"), {
  ssr: false,
  loading: () => <Skeleton className="m-4 h-96" />,
});

export type ViewerTarget = {
  documentId: string;
  filename: string;
  page: number;
  /** The page the citation points to; the passage is only highlighted there. */
  citedPage: number;
  highlight: string | null;
  chunkId?: string;
};

export function DocumentViewer({
  target,
  onPageChange,
  onClose,
  onBack,
}: {
  target: ViewerTarget;
  onPageChange: (page: number) => void;
  onClose: () => void;
  /** Mobile: return to the chat without closing the document. */
  onBack?: () => void;
}) {
  const isPdf = target.filename.toLowerCase().endsWith(".pdf");
  const highlight = target.page === target.citedPage ? target.highlight : null;
  return (
    <div className="flex h-full flex-col bg-background" aria-label="Document viewer">
      <div className="flex items-center gap-2 border-b px-3 py-2">
        {onBack && (
          <Button variant="ghost" size="sm" className="lg:hidden" onClick={onBack}>
            <ArrowLeft /> Chat
          </Button>
        )}
        <FileText className="size-4 shrink-0 text-muted-foreground" />
        <p className="min-w-0 flex-1 truncate text-sm font-medium">{target.filename}</p>
        <Button variant="ghost" size="icon" aria-label="Close viewer" onClick={onClose}>
          <X />
        </Button>
      </div>
      <div className="min-h-0 flex-1">
        {isPdf ? (
          <PdfViewer
            documentId={target.documentId}
            page={target.page}
            onPageChange={onPageChange}
            highlight={highlight}
          />
        ) : (
          <TextViewer
            documentId={target.documentId}
            page={target.page}
            onPageChange={onPageChange}
            highlight={highlight}
          />
        )}
      </div>
    </div>
  );
}
