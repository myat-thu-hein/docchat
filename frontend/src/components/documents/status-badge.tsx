import { AlertCircle, CheckCircle2, Clock, Loader2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { DocumentStatus } from "@/lib/types";

export const STATUS: Record<
  DocumentStatus,
  {
    label: string;
    hint: string;
    variant: "secondary" | "success" | "destructive";
    icon: typeof Clock;
    spin?: boolean;
  }
> = {
  queued: { label: "Queued", hint: "Waiting to start", variant: "secondary", icon: Clock },
  parsing: {
    label: "Reading",
    hint: "Reading the pages",
    variant: "secondary",
    icon: Loader2,
    spin: true,
  },
  embedding: {
    label: "Indexing",
    hint: "Preparing it for search",
    variant: "secondary",
    icon: Loader2,
    spin: true,
  },
  ready: { label: "Ready", hint: "Ready to ask about", variant: "success", icon: CheckCircle2 },
  failed: {
    label: "Failed",
    hint: "Couldn't be processed",
    variant: "destructive",
    icon: AlertCircle,
  },
};

export function StatusBadge({ status }: { status: DocumentStatus }) {
  const { label, variant, icon: Icon, spin } = STATUS[status];
  return (
    <Badge variant={variant} data-status={status}>
      <Icon className={spin ? "animate-spin" : undefined} /> {label}
    </Badge>
  );
}
