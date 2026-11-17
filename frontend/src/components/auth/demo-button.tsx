"use client";

import { Loader2, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { useDemoLogin } from "@/hooks/use-auth";
import { cn } from "@/lib/utils";

export function DemoButton({
  size = "default",
  variant = "default",
  className,
  label = "Try the demo",
}: {
  size?: "default" | "lg";
  variant?: "default" | "outline" | "secondary";
  className?: string;
  label?: string;
}) {
  const demo = useDemoLogin();
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    if (!demo.isPending) return setSlow(false);
    const timer = setTimeout(() => setSlow(true), 4000);
    return () => clearTimeout(timer);
  }, [demo.isPending]);

  return (
    <Button
      size={size}
      variant={variant}
      className={cn(className)}
      disabled={demo.isPending}
      onClick={() => demo.mutate(undefined, { onError: (error) => toast.error(error.message) })}
    >
      {demo.isPending ? <Loader2 className="animate-spin" /> : <Sparkles />}
      {demo.isPending ? (slow ? "Waking the server up…" : "Opening your demo…") : label}
    </Button>
  );
}
