"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect } from "react";

import { useMe } from "@/hooks/use-auth";

/** On /login and /register: already signed in → go where you were heading. */
export function RedirectIfSignedIn() {
  const { data: user } = useMe();
  const router = useRouter();
  const next = useSearchParams().get("next");

  useEffect(() => {
    if (user) router.replace(next?.startsWith("/") && !next.startsWith("//") ? next : "/dashboard");
  }, [user, next, router]);
  return null;
}
