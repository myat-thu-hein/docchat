import type { Metadata } from "next";
import { Suspense } from "react";

import { AuthForm } from "@/components/auth/auth-form";
import { RedirectIfSignedIn } from "@/components/auth/redirect-if-signed-in";

export const metadata: Metadata = { title: "Sign in · DocChat" };

export default function LoginPage() {
  return (
    <Suspense>
      <RedirectIfSignedIn />
      <AuthForm mode="login" />
    </Suspense>
  );
}
