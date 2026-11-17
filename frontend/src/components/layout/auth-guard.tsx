"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

import { Skeleton } from "@/components/ui/skeleton";
import { useMe } from "@/hooks/use-auth";

/**
 * Protects app pages. The auth cookies are httpOnly (JavaScript can't read them), so
 * we ask the API who we are; signed-out visitors are sent to /login and come back after.
 */
export function AuthGuard({ children }: { children: React.ReactNode }) {
  const { data: user, isPending, isError } = useMe();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!isPending && !isError && user === null) {
      router.replace(`/login?next=${encodeURIComponent(pathname)}`);
    }
  }, [user, isPending, isError, pathname, router]);

  if (isPending || !user) {
    return (
      <div className="mx-auto w-full max-w-6xl space-y-6 p-6" aria-label="Loading">
        <Skeleton className="h-8 w-48" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 3 }, (_, i) => (
            <Skeleton key={i} className="h-36" />
          ))}
        </div>
      </div>
    );
  }
  return <>{children}</>;
}
