"use client";

import { Loader2, Monitor, Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { useEffect, useState } from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { useMe, useUpdateProfile } from "@/hooks/use-auth";
import { useUsage } from "@/hooks/use-usage";
import { cn } from "@/lib/utils";

function UsageMeter({ label, used, limit }: { label: string; used: number; limit: number }) {
  const percent = Math.min(100, Math.round((used / Math.max(limit, 1)) * 100));
  return (
    <div className="space-y-2">
      <div className="flex justify-between text-sm">
        <span>{label}</span>
        <span className={cn("tabular-nums", used >= limit && "font-medium text-destructive")}>
          {used} / {limit}
        </span>
      </div>
      <Progress value={percent} aria-label={`${label}: ${used} of ${limit} used`} />
    </div>
  );
}

const THEMES = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
  { value: "system", label: "System", icon: Monitor },
] as const;

export default function SettingsPage() {
  const { data: user } = useMe();
  const { data: usage, isPending: usagePending } = useUsage();
  const updateProfile = useUpdateProfile();
  const { theme, setTheme } = useTheme();
  const [name, setName] = useState("");
  const [mounted, setMounted] = useState(false);

  useEffect(() => setMounted(true), []);
  useEffect(() => setName(user?.full_name ?? ""), [user?.full_name]);

  if (!user) return null;

  return (
    <main className="mx-auto w-full max-w-3xl space-y-6 p-4 sm:p-6">
      <h1 className="text-2xl font-bold tracking-tight">Settings</h1>

      <Card>
        <CardHeader>
          <CardTitle>Profile</CardTitle>
          <CardDescription>
            {user.is_demo ? "Demo account (deleted after 24 hours)" : user.email}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form
            className="flex flex-col gap-3 sm:flex-row sm:items-end"
            onSubmit={(e) => {
              e.preventDefault();
              if (!name.trim()) return;
              updateProfile.mutate(name.trim(), {
                onSuccess: () => toast.success("Profile saved"),
                onError: (err) => toast.error(err.message),
              });
            }}
          >
            <div className="flex-1 space-y-2">
              <Label htmlFor="name">Display name</Label>
              <Input
                id="name"
                value={name}
                maxLength={120}
                onChange={(e) => setName(e.target.value)}
              />
            </div>
            <Button
              type="submit"
              disabled={updateProfile.isPending || !name.trim() || name === user.full_name}
            >
              {updateProfile.isPending && <Loader2 className="animate-spin" />} Save
            </Button>
          </form>
          {!user.is_demo && (
            <div className="mt-4 flex flex-wrap gap-2 text-xs">
              <span className="text-muted-foreground">Sign-in methods:</span>
              {user.has_password && <Badge variant="secondary">Email & password</Badge>}
              {user.google_linked && <Badge variant="secondary">Google</Badge>}
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Today&apos;s usage</CardTitle>
          <CardDescription>
            Limits reset at midnight UTC
            {usage ? ` (${new Date(usage.resets_at).toLocaleString()} your time)` : ""}.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-5">
          {usagePending || !usage ? (
            <>
              <Skeleton className="h-8" />
              <Skeleton className="h-8" />
            </>
          ) : (
            <>
              <UsageMeter
                label="Questions"
                used={usage.questions_today}
                limit={usage.question_limit}
              />
              <UsageMeter label="Uploads" used={usage.uploads_today} limit={usage.upload_limit} />
            </>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Appearance</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          {THEMES.map(({ value, label, icon: Icon }) => (
            <Button
              key={value}
              variant={mounted && theme === value ? "default" : "outline"}
              onClick={() => setTheme(value)}
              aria-pressed={mounted && theme === value}
            >
              <Icon /> {label}
            </Button>
          ))}
        </CardContent>
      </Card>
    </main>
  );
}
