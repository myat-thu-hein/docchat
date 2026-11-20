import Link from "next/link";

import { DemoButton } from "@/components/auth/demo-button";
import { HeroVisual } from "@/components/landing/hero-visual";
import { Logo } from "@/components/logo";
import { ServerWakeupNotice } from "@/components/server-wakeup-notice";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";

const STEPS = [
  [
    "Upload",
    "Add PDFs, Word files, text or Markdown to a collection. Each is ready to search within seconds.",
  ],
  [
    "Ask",
    "Ask in your own words, or ask for notes and summaries. Answers appear as they're written.",
  ],
  [
    "Check",
    "Every claim carries a highlighted citation. Click it to open the exact page with the passage marked.",
  ],
];

const DETAILS = [
  [
    "It says when it doesn't know",
    "If your documents don't contain the answer, you're told so instead of getting a guess.",
  ],
  [
    "Search that understands wording",
    "Finds passages by meaning and by exact terms, then ranks the best ones before answering.",
  ],
  ["Chat with one file or all of them", "Limit any chat to the documents you choose."],
  [
    "Your files stay private",
    "Files are only shown to you. Each demo is a separate sandbox, deleted after a day.",
  ],
];

export default function LandingPage() {
  return (
    <div className="flex min-h-dvh flex-col">
      <ServerWakeupNotice wake />
      <header className="mx-auto flex h-16 w-full max-w-6xl items-center gap-2 px-4 sm:px-6">
        <Logo />
        <div className="ml-auto flex items-center gap-1 sm:gap-2">
          <ThemeToggle />
          <Button variant="ghost" asChild>
            <Link href="/login">Sign in</Link>
          </Button>
          <Button variant="outline" asChild className="hidden sm:inline-flex">
            <Link href="/register">Create account</Link>
          </Button>
        </div>
      </header>

      <main className="flex-1">
        <section className="mx-auto grid max-w-6xl items-center gap-14 px-4 pt-10 pb-20 sm:px-6 lg:grid-cols-[1.05fr_1fr] lg:pt-20">
          <div>
            <h1 className="text-[2.6rem] leading-[1.05] font-semibold tracking-[-0.03em] text-balance sm:text-6xl">
              Ask your documents. See the page behind every answer.
            </h1>
            <p className="mt-6 max-w-xl text-lg text-pretty text-muted-foreground">
              Upload PDFs and notes, ask questions in plain language, and get answers that cite
              their sources. One click opens the page with the passage highlighted.
            </p>
            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <DemoButton size="lg" label="Try the demo" />
              <Button size="lg" variant="outline" asChild>
                <Link href="/register">Create a free account</Link>
              </Button>
            </div>
            <p className="mt-3 text-sm text-muted-foreground">
              No sign-up for the demo: you get a private sandbox with two sample documents.
            </p>
          </div>
          <HeroVisual />
        </section>

        <section className="border-t bg-surface">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
            <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">How it works</h2>
            <ol className="mt-10 grid gap-10 sm:grid-cols-3">
              {STEPS.map(([title, text], i) => (
                <li key={title}>
                  <span className="text-5xl font-semibold text-primary/25 tabular-nums">
                    {i + 1}
                  </span>
                  <h3 className="mt-2 text-lg font-semibold">{title}</h3>
                  <p className="mt-1 text-muted-foreground">{text}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section className="mx-auto grid max-w-6xl gap-x-12 gap-y-8 px-4 py-16 sm:grid-cols-2 sm:px-6">
          {DETAILS.map(([title, text]) => (
            <div key={title} className="border-l-2 border-highlight pl-4">
              <h3 className="font-semibold">{title}</h3>
              <p className="mt-1 text-muted-foreground">{text}</p>
            </div>
          ))}
        </section>
      </main>

      <footer className="border-t">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-2 px-4 py-6 text-sm text-muted-foreground sm:flex-row sm:px-6">
          <span>DocChat, a portfolio project</span>
          <span>Built with Next.js, FastAPI, PostgreSQL and pgvector</span>
        </div>
      </footer>
    </div>
  );
}
