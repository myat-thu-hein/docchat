import Link from "next/link";

import { cn } from "@/lib/utils";

/** Wordmark: a page with one highlighted line, the product in a single glyph. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true" className={cn("size-7", className)}>
      <rect x="3" y="2" width="18" height="20" rx="3" className="fill-foreground" />
      <rect
        x="6.5"
        y="6.5"
        width="11"
        height="1.6"
        rx="0.8"
        className="fill-background opacity-60"
      />
      <rect x="5.5" y="10.2" width="13" height="3.4" rx="1" className="fill-highlight" />
      <rect x="6.5" y="11.1" width="9" height="1.6" rx="0.8" className="fill-highlight-ink" />
      <rect
        x="6.5"
        y="15.9"
        width="8"
        height="1.6"
        rx="0.8"
        className="fill-background opacity-60"
      />
    </svg>
  );
}

export function Logo({ href = "/", className }: { href?: string; className?: string }) {
  return (
    <Link
      href={href}
      className={cn("flex items-center gap-2 text-lg font-semibold tracking-tight", className)}
    >
      <LogoMark />
      DocChat
    </Link>
  );
}
