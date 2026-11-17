import type { Metadata } from "next";
import { Suspense } from "react";

import { AuthForm } from "@/components/auth/auth-form";
import { RedirectIfSignedIn } from "@/components/auth/redirect-if-signed-in";

export const metadata: Metadata = { title: "Create account · DocChat" };

export default function RegisterPage() {
  return (
    <Suspense>
      <RedirectIfSignedIn />
      <AuthForm mode="register" />
    </Suspense>
  );
}
