"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { linkCitations } from "@/lib/format";
import type { Citation } from "@/lib/types";
import { cn } from "@/lib/utils";

export function preview(text: string, max = 220): string {
  return text.length > max ? `${text.slice(0, max).trimEnd()}…` : text;
}

/**
 * Renders the answer's Markdown in the reading serif. "[n]" markers become
 * highlighter-yellow buttons; hovering shows the passage, clicking opens the page.
 */
export function MarkdownAnswer({
  content,
  citations,
  onCite,
}: {
  content: string;
  citations: Citation[];
  onCite: (citation: Citation) => void;
}) {
  const byIndex = new Map(citations.map((c) => [c.index, c]));
  return (
    <div className="prose-chat font-serif text-[15.5px] leading-7">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          a: ({ href, children }) => {
            const match = href?.match(/^#cite-(\d+)$/);
            if (!match) {
              return (
                <a href={href} target="_blank" rel="noreferrer noopener" className="underline">
                  {children}
                </a>
              );
            }
            const citation = byIndex.get(Number(match[1]));
            const button = (
              <button
                type="button"
                disabled={!citation}
                onClick={() => citation && onCite(citation)}
                aria-label={
                  citation
                    ? `Source ${citation.index}: ${citation.filename}, page ${citation.page_number}`
                    : undefined
                }
                className={cn(
                  "mx-0.5 inline-flex h-5 min-w-5 -translate-y-px items-center justify-center rounded-sm px-1 align-middle font-sans text-[11px] font-bold transition-transform",
                  citation
                    ? "bg-highlight text-highlight-ink hover:-rotate-3 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                    : "bg-muted text-muted-foreground",
                )}
              >
                {match[1]}
              </button>
            );
            if (!citation) return button;
            return (
              <Tooltip>
                <TooltipTrigger asChild>{button}</TooltipTrigger>
                <TooltipContent className="font-sans">
                  <p className="text-xs font-semibold">
                    {citation.filename}, page {citation.page_number}
                  </p>
                  <p className="mt-1 font-serif text-sm leading-6 text-muted-foreground">
                    “{preview(citation.content)}”
                  </p>
                  <p className="mt-1 text-xs text-primary">Click to open the page</p>
                </TooltipContent>
              </Tooltip>
            );
          },
        }}
      >
        {linkCitations(content)}
      </ReactMarkdown>
    </div>
  );
}
