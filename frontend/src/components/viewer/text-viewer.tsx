"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useRef } from "react";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { usePageText } from "@/hooks/use-documents";
import { splitAround } from "@/lib/highlight";

/** Viewer for DOCX/TXT/MD: shows one "page" (section) of text with the passage marked. */
export function TextViewer({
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
  const { data, isPending, error } = usePageText(documentId, page, true);
  const markRef = useRef<HTMLElement>(null);
  const parts = data && highlight ? splitAround(data.text, highlight) : null;

  useEffect(() => {
    markRef.current?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [data, highlight]);

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-1 border-b px-3 py-1.5 text-sm">
        <Button
          variant="ghost"
          size="icon"
          aria-label="Previous section"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
        >
          <ChevronLeft />
        </Button>
        <span className="tabular-nums">
          Section {page}
          {data ? ` of ${data.page_count}` : ""}
        </span>
        <Button
          variant="ghost"
          size="icon"
          aria-label="Next section"
          disabled={!data || page >= data.page_count}
          onClick={() => onPageChange(page + 1)}
        >
          <ChevronRight />
        </Button>
      </div>
      <div className="flex-1 overflow-auto p-6">
        {isPending && <Skeleton className="h-64" />}
        {error && <p className="text-sm text-destructive">{error.message}</p>}
        {data && (
          <p className="text-sm leading-7 whitespace-pre-wrap">
            {parts ? (
              <>
                {parts[0]}
                <mark ref={markRef} className="citation-mark">
                  {parts[1]}
                </mark>
                {parts[2]}
              </>
            ) : (
              data.text
            )}
          </p>
        )}
      </div>
    </div>
  );
}
