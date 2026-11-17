"use client";

import { ChevronLeft, ChevronRight, Loader2, ZoomIn, ZoomOut } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Document, Page, pdfjs } from "react-pdf";
import "react-pdf/dist/Page/AnnotationLayer.css";
import "react-pdf/dist/Page/TextLayer.css";

import { Button } from "@/components/ui/button";
import { API_URL } from "@/lib/api";
import { makeTextRenderer } from "@/lib/highlight";

// Must be set in the same module that renders <Document> (see react-pdf docs).
pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url,
).toString();

export default function PdfViewer({
  documentId,
  page,
  onPageChange,
  highlight,
}: {
  documentId: string;
  page: number;
  onPageChange: (page: number) => void;
  highlight: string | null;
}) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(600);
  const [numPages, setNumPages] = useState<number | null>(null);
  const [zoom, setZoom] = useState(1);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const observer = new ResizeObserver(([entry]) =>
      setWidth(Math.max(240, entry.contentRect.width - 32)),
    );
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const file = useMemo(
    () => ({ url: `${API_URL}/documents/${documentId}/file`, withCredentials: true }),
    [documentId],
  );
  const renderText = useMemo(() => makeTextRenderer(highlight), [highlight]);

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between gap-2 border-b px-3 py-1.5 text-sm">
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="icon"
            aria-label="Previous page"
            disabled={page <= 1}
            onClick={() => onPageChange(page - 1)}
          >
            <ChevronLeft />
          </Button>
          <span className="tabular-nums" aria-live="polite">
            Page {page}
            {numPages ? ` of ${numPages}` : ""}
          </span>
          <Button
            variant="ghost"
            size="icon"
            aria-label="Next page"
            disabled={numPages !== null && page >= numPages}
            onClick={() => onPageChange(page + 1)}
          >
            <ChevronRight />
          </Button>
        </div>
        <div className="flex items-center gap-1">
          <Button
            variant="ghost"
            size="icon"
            aria-label="Zoom out"
            disabled={zoom <= 0.6}
            onClick={() => setZoom((z) => z - 0.2)}
          >
            <ZoomOut />
          </Button>
          <span className="w-10 text-center text-xs tabular-nums">{Math.round(zoom * 100)}%</span>
          <Button
            variant="ghost"
            size="icon"
            aria-label="Zoom in"
            disabled={zoom >= 2.4}
            onClick={() => setZoom((z) => z + 0.2)}
          >
            <ZoomIn />
          </Button>
        </div>
      </div>
      <div ref={containerRef} className="flex-1 overflow-auto bg-muted/40 p-4">
        <Document
          file={file}
          onLoadSuccess={({ numPages: n }) => setNumPages(n)}
          loading={
            <div className="flex h-64 items-center justify-center text-sm text-muted-foreground">
              <Loader2 className="mr-2 size-4 animate-spin" /> Loading PDF…
            </div>
          }
          error={
            <p className="p-6 text-center text-sm text-destructive">Couldn&apos;t load this PDF.</p>
          }
        >
          <Page
            pageNumber={page}
            width={width * zoom}
            customTextRenderer={renderText}
            onRenderTextLayerSuccess={() =>
              containerRef.current
                ?.querySelector("mark.citation-mark")
                ?.scrollIntoView({ block: "center", behavior: "smooth" })
            }
            className="mx-auto w-fit shadow-md"
          />
        </Document>
      </div>
    </div>
  );
}
