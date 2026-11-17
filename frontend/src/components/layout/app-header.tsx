"use client";

import { FlaskConical } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { Logo } from "@/components/logo";
import { ThemeToggle } from "@/components/theme-toggle";
import { useMe } from "@/hooks/use-auth";
import { cn } from "@/lib/utils";

import { UserMenu } from "./user-menu";

const NAV = [
  { href: "/dashboard", label: "Collections" },
  { href: "/settings", label: "Settings" },
];

export function AppHeader() {
  const { data: user } = useMe();
  const pathname = usePathname();
  return (
    <header className="z-40 shrink-0 border-b bg-background">
      {user?.is_demo && (
        <div className="flex items-center justify-center gap-2 bg-primary px-4 py-1.5 text-center text-xs text-primary-foreground">
          <FlaskConical className="size-3.5" />
          You&apos;re in a demo account. It&apos;s private to you and is deleted after 24 hours.
        </div>
      )}
      <div className="flex h-14 items-center gap-4 px-4 sm:px-6">
        <Logo href="/dashboard" />
        <nav className="hidden items-center gap-1 sm:flex">
          {NAV.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "rounded-md px-3 py-1.5 text-sm text-muted-foreground transition-colors hover:text-foreground",
                pathname.startsWith(item.href) && "bg-accent text-foreground",
              )}
            >
              {item.label}
            </Link>
          ))}
        </nav>
        <div className="ml-auto flex items-center gap-1">
          <ThemeToggle />
          {user && <UserMenu user={user} />}
        </div>
      </div>
    </header>
  );
}
