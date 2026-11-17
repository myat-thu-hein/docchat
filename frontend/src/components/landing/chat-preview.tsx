import { FileText, MessageSquareQuote } from "lucide-react";

/** Static illustration of an answer with citations, for the landing page. */
export function ChatPreview() {
  return (
    <div className="relative mx-auto w-full max-w-xl" aria-hidden="true">
      <div className="absolute -inset-4 -z-10 rounded-3xl bg-gradient-to-br from-primary/15 via-transparent to-primary/5 blur-2xl" />
      <div className="overflow-hidden rounded-2xl border bg-card shadow-xl">
        <div className="flex items-center gap-1.5 border-b px-4 py-2.5">
          <span className="size-2.5 rounded-full bg-red-400" />
          <span className="size-2.5 rounded-full bg-yellow-400" />
          <span className="size-2.5 rounded-full bg-green-400" />
          <span className="ml-2 text-xs text-muted-foreground">Employee handbook · chat</span>
        </div>
        <div className="space-y-4 p-5 text-left text-sm">
          <div className="ml-auto w-fit max-w-[80%] rounded-2xl rounded-br-md bg-primary px-4 py-2 text-primary-foreground">
            How much is the home office stipend?
          </div>
          <div className="flex gap-3">
            <div className="flex size-7 shrink-0 items-center justify-center rounded-full bg-muted">
              <MessageSquareQuote className="size-4" />
            </div>
            <div className="space-y-3">
              <p className="leading-relaxed">
                New remote and hybrid employees get a one-time stipend of <strong>EUR 750</strong>{" "}
                (USD 800 in the US) for desks, chairs or monitors
                <Cite n={1} />. Receipts must be submitted within 60 days
                <Cite n={1} />. There&apos;s also a monthly internet allowance of EUR 40
                <Cite n={2} />.
              </p>
              <div className="flex flex-wrap gap-1.5">
                {[
                  [1, "p.3"],
                  [2, "p.3"],
                ].map(([n, page]) => (
                  <span
                    key={n}
                    className="flex items-center gap-1.5 rounded-md border px-2 py-1 text-xs text-muted-foreground"
                  >
                    <span className="font-semibold text-primary">[{n}]</span>
                    <FileText className="size-3" /> Handbook.pdf {page}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function Cite({ n }: { n: number }) {
  return (
    <span className="mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-md bg-primary/10 px-1 align-middle text-[11px] font-semibold text-primary">
      {n}
    </span>
  );
}
