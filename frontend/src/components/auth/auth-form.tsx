"use client";

import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useLogin, useRegister } from "@/hooks/use-auth";
import { ApiError } from "@/lib/api";

import { DemoButton } from "./demo-button";
import { GoogleButton } from "./google-button";

const URL_ERRORS: Record<string, string> = {
  google_failed: "Google sign-in didn't work. Please try again.",
  google_not_configured: "Google sign-in isn't set up on this server.",
};

type FieldErrors = Partial<Record<"email" | "password" | "full_name", string>>;

function fieldErrors(error: unknown): FieldErrors {
  if (!(error instanceof ApiError) || error.code !== "validation_error") return {};
  const details = (error.details ?? []) as { field: string; message: string }[];
  return Object.fromEntries(details.map((d) => [d.field, d.message.replace(/^Value error, /, "")]));
}

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const params = useSearchParams();
  const login = useLogin();
  const register = useRegister();
  const mutation = mode === "login" ? login : register;
  const [form, setForm] = useState({ email: "", password: "", full_name: "" });
  const errors = fieldErrors(mutation.error);
  const generalError =
    mutation.error && Object.keys(errors).length === 0
      ? mutation.error.message
      : (URL_ERRORS[params.get("error") ?? ""] ?? null);

  function submit(event: React.FormEvent) {
    event.preventDefault();
    if (mode === "login") login.mutate({ email: form.email, password: form.password });
    else register.mutate({ ...form, full_name: form.full_name || undefined });
  }

  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setForm((f) => ({ ...f, [key]: e.target.value }));

  return (
    <Card className="w-full max-w-sm">
      <CardHeader className="text-center">
        <CardTitle className="text-xl">
          <h1>{mode === "login" ? "Welcome back" : "Create your account"}</h1>
        </CardTitle>
        <CardDescription>
          {mode === "login"
            ? "Sign in to chat with your documents."
            : "Upload documents and get answers with citations."}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <GoogleButton />
        <form onSubmit={submit} className="space-y-4" noValidate>
          {mode === "register" && (
            <div className="space-y-2">
              <Label htmlFor="full_name">Name (optional)</Label>
              <Input
                id="full_name"
                autoComplete="name"
                value={form.full_name}
                onChange={set("full_name")}
              />
            </div>
          )}
          <div className="space-y-2">
            <Label htmlFor="email">Email</Label>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              required
              value={form.email}
              onChange={set("email")}
              aria-invalid={!!errors.email}
            />
            {errors.email && <p className="text-xs text-destructive">{errors.email}</p>}
          </div>
          <div className="space-y-2">
            <Label htmlFor="password">Password</Label>
            <Input
              id="password"
              type="password"
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              required
              minLength={mode === "register" ? 8 : undefined}
              value={form.password}
              onChange={set("password")}
              aria-invalid={!!errors.password}
            />
            {mode === "register" && !errors.password && (
              <p className="text-xs text-muted-foreground">At least 8 characters.</p>
            )}
            {errors.password && <p className="text-xs text-destructive">{errors.password}</p>}
          </div>
          {generalError && (
            <p role="alert" className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">
              {generalError}
            </p>
          )}
          <Button type="submit" className="w-full" disabled={mutation.isPending}>
            {mutation.isPending && <Loader2 className="animate-spin" />}
            {mode === "login" ? "Sign in" : "Create account"}
          </Button>
        </form>
        <div className="relative text-center text-xs text-muted-foreground">
          <span className="relative z-10 bg-card px-2">or</span>
          <div className="absolute inset-x-0 top-1/2 border-t" />
        </div>
        <DemoButton variant="secondary" className="w-full" label="Try the demo (no sign-up)" />
        <p className="text-center text-sm text-muted-foreground">
          {mode === "login" ? (
            <>
              New here?{" "}
              <Link
                href="/register"
                className="font-medium text-foreground underline-offset-4 hover:underline"
              >
                Create an account
              </Link>
            </>
          ) : (
            <>
              Already have an account?{" "}
              <Link
                href="/login"
                className="font-medium text-foreground underline-offset-4 hover:underline"
              >
                Sign in
              </Link>
            </>
          )}
        </p>
      </CardContent>
    </Card>
  );
}
